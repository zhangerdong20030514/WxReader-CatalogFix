"""Coordinate one portable instance, the Qt reader and the local wall-clock plan."""
import hashlib
import json
import os
import time
from datetime import datetime
from pathlib import Path

from qt_compat import QObject, QTimer, QUrl, Qt, QLocalServer, QLocalSocket, QApplication, exec_qt

from conf.Config import Config
from helper.Cmm import Cmm
from helper.Preferences import gPreferences, UserKey
from helper.ReadingPlan import Plan, Journal, Progress, SITE, book_key, clean_book
from helper.DesktopPlan import save_plan
from ui.view.WebReader import WORLD


def endpoint(folder):
    return "WxReader_Timer_" + hashlib.sha256(os.path.normcase(str(folder)).encode("utf8")).hexdigest()[:24]


def request_window(folder):
    # A user double-click can raise the existing tray window. A system launch never does.
    socket = QLocalSocket()
    socket.connectToServer(endpoint(folder))
    if not socket.waitForConnected(800):
        return False
    socket.disconnectFromServer()
    return True


MESSAGES = {
    "login": "等待扫码登录", "blocked": "章节需要权限", "loading": "等待正文加载",
    "offline": "已断网，等待恢复", "interaction": "正在操作页面，暂停计时",
    "error": "加载失败，稍后重试", "reading": "正在阅读", "paused": "已手动暂停",
    "wrong": "请回到计划书籍", "stalled": "未检测到正文滚动", "loop": "正在定位开篇",
}


class TimerController(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.win = window
        self.ui = window.view
        self.browser = self.ui.ui_cef
        self.folder = Path(Cmm.appStorageAt())
        self.path = self.folder / "timer.json"
        self.origin = Config.CheckOrigin or SITE
        self.error = ""
        try:
            self.plan = Plan.load(self.path, self.origin)
            self.journal = Journal(self.folder / "timer-history.json")
        except (ValueError, TypeError, OSError) as exc:
            self.plan = Plan()
            self.error = "无法读取定时设置或记录，请检查本地资料目录。"
            self.journal = Journal(self.folder / "timer-recovered.json")
        self.closed = self.active = self.paused = self.quitting = False
        self.session_day = None
        self.trial = False
        self.trial_seconds = 0
        self.saved_plan = None
        self.dialog = None
        self.state = ""
        self.goal = 0
        self.progress = Progress()
        self.pending = None
        self.opening = 0
        self.last_loop = 0
        self.last_flush = self.last_motion = self.last_retry = self.last_tick = time.monotonic()
        self.last_info = ""
        self.last_alert = ""
        self.started_from_task = Config.ScheduledLaunch
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.wake_existing)
        self.server.listen(endpoint(self.folder))
        menu = self.ui.ui_tray_menu
        before = menu.actions()[0]
        self.menu_actions = []
        for label, fn in (("打开阅读器", self.restore), ("定时设置与记录", self.settings),
                          ("暂停本次阅读", lambda: self.pause(not self.paused)),
                          ("结束今天的计划", self.stop_today)):
            action = menu.addAction(label)
            action.triggered.connect(fn)
            menu.insertAction(before, action)
            self.menu_actions.append(action)
        menu.insertSeparator(before)
        self.ui.ui_tray.messageClicked.connect(self.restore)
        self.clock = QTimer(self)
        self.clock.setInterval(1000)
        self.clock.timeout.connect(self.tick)
        self.clock.start()
        self.refresh()
        QTimer.singleShot(0, self.tick)

    def wake_existing(self):
        while self.server.hasPendingConnections():
            self.server.nextPendingConnection().deleteLater()
        self.restore()

    def restore(self):
        if self.closed:
            return
        self.win.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
        if self.win.isMinimized() or not self.win.isVisible():
            self.win.showNormal()
        self.win.raise_()
        self.win.activateWindow()
        if self.dialog:
            self.dialog.raise_()
            self.dialog.activateWindow()

    def notify(self, text):
        if not Config.CheckOrigin and self.last_alert != text:
            self.ui.ui_tray.showMessage("微读 · 定时阅读", text)
        self.last_alert = text

    def book(self):
        return clean_book(self.browser.url(), self.origin)

    def selected(self):
        last = clean_book(self.journal.data.get("last"), self.origin)
        return last if last and book_key(last) == book_key(self.plan.book) else self.plan.book

    def flush(self):
        try:
            self.journal.save()
            self.last_flush = time.monotonic()
        except OSError:
            self.error = "无法写入阅读记录，请检查本地资料目录的可写权限。"
            self.notify(self.error)
            if self.active:
                self.finish("记录无法保存，计划已停止", "failed", save=False)

    def refresh(self):
        if self.closed:
            return
        now = datetime.now()
        today = now.date()
        if self.active:
            elapsed = int(self.trial_seconds if self.trial else self.journal.seconds(today))
            remaining = max(0, int(self.goal - elapsed))
            title = MESSAGES.get(self.state, "准备阅读")
            text = "{} · 剩余 {:02}:{:02}".format(title, remaining // 60, remaining % 60)
        elif self.error:
            text = self.error
        elif self.plan.enabled:
            text = "下次 " + self.plan.next_time(now, self.journal)
        else:
            text = "定时"
        self.ui.ui_timer_button.setText(text)
        tip = ("微读 · 定时阅读\n" + text + "\n本周自动阅读估算 " +
               str(int(self.journal.weekly(today) // 60)) + " 分钟")
        if self.last_info != tip:
            self.ui.ui_tray.setToolTip(tip)
            self.ui.ui_timer_button.setToolTip(tip + "\n点击查看计划和本地记录")
            self.last_info = tip
        self.menu_actions[2].setEnabled(self.active)
        self.menu_actions[2].setText("继续本次阅读" if self.paused else "暂停本次阅读")
        self.menu_actions[3].setEnabled(self.active)
        if self.dialog:
            self.dialog.update_progress()

    def settings(self):
        if self.closed or self.quitting:
            return
        if self.dialog:
            self.restore()
            return
        from ui.view.TimerDialog import TimerDialog
        self.dialog = TimerDialog(self)
        try:
            exec_qt(self.dialog)
        finally:
            self.dialog.deleteLater()
            self.dialog = None
        if self.quitting:
            self.try_quit()
        elif not self.closed:
            QTimer.singleShot(0, self.tick)

    def apply(self, new, reset_today=False):
        today = datetime.now().date()
        old = self.saved_plan or self.plan
        new.since = (old.since if old.enabled and new.enabled and
                     old.mode == new.mode else "") or (today.isoformat() if new.enabled else "")
        save_plan(self.path, old, new)
        if self.active:
            self.finish("已修改计划", "", allow_quit=False)
        self.plan = new
        if reset_today:
            self.journal.event(datetime.now(), "已重新安排今天的剩余目标", "")
        self.journal.event(datetime.now(), "已保存阅读计划" if new.enabled else "已关闭定时阅读")
        self.flush()
        self.refresh()

    def start(self, now, trial_plan=None):
        if self.active or self.closed or self.quitting or self.error:
            return
        self.trial = trial_plan is not None
        if self.trial:
            self.saved_plan, self.plan = self.plan, trial_plan
            self.trial_seconds = 0
        self.active, self.paused = True, False
        self.session_day = now.date()
        self.last_alert = self.state = ""
        self.last_motion = self.last_retry = time.monotonic()
        self.last_loop = self.opening = 0
        self.pending = None
        self.progress.reset()
        self.goal = (60 if self.trial else
                     self.plan.target(self.session_day, self.journal) * 60)
        self.journal.event(now, "开始试读 1 分钟" if self.trial else
                           "开始计划，今日目标 %d 分钟" % (self.goal // 60), None if self.trial else "running")
        self.flush()
        if not self.active:
            return
        self.browser.timer_speed = self.plan.speed
        self.browser.timer_allowed = False
        if self.browser.is_ready and self.browser.isReading():
            self.browser.executeFunction("resetChapterTurn")
        self.win.refreshSpeed()
        if gPreferences.get(UserKey.Reader.Scrollable):
            gPreferences.set(UserKey.Reader.Scrollable, False)
        self.ui.ui_act_auto.setChecked(True)
        target = self.selected()
        current = self.book()
        if book_key(current) != book_key(target):
            if current and not self.started_from_task and self.win.isActiveWindow() and not self.trial:
                self.notify("定时已到。当前正在阅读另一本书，请切回计划书籍。")
            else:
                self.browser.web.setUrl(QUrl(target))
        self.transition("loading")
        self.refresh()

    def pause(self, flag):
        if not self.active:
            return
        self.paused = flag
        self.ui.ui_act_auto.setChecked(not flag)
        self.browser.timer_allowed = False
        if not flag and self.browser.is_ready and self.browser.isReading():
            self.browser.executeFunction("resetChapterTurn")
        self.pending = None
        self.progress.reset()
        self.last_motion = time.monotonic()
        self.transition("paused" if flag else "loading")
        self.refresh()

    def speed_step(self, direction):
        self.browser.timer_speed = min(100, max(1, self.browser.timer_speed + direction * self.plan.step))
        self.win.refreshSpeed()

    def transition(self, state):
        if not self.active or self.state == state:
            return
        self.state = state
        if state in ("login", "blocked", "offline", "error", "paused", "wrong", "stalled"):
            self.journal.event(datetime.now(), MESSAGES[state])
            if state in ("login", "blocked", "wrong", "offline"):
                self.notify(MESSAGES[state] + "，已暂停计时。")
        elif state == "reading":
            self.last_alert = ""
        self.win.refreshStatusTip(MESSAGES.get(state, ""))

    def hold(self, reason):
        self.browser.timer_allowed = False
        self.progress.reset()
        self.transition(reason)

    def stop_today(self):
        if self.active:
            self.finish("手动结束本次阅读", "stopped")

    def finish(self, text, state="done", allow_quit=True, save=True):
        if not self.active:
            return
        close = self.started_from_task and self.plan.quit_after and allow_quit and not self.trial
        stamp = datetime.now()
        if self.session_day != stamp.date():
            stamp = datetime.combine(self.session_day, datetime.max.time())
        self.journal.event(stamp, text, None if self.trial else state)
        if self.trial:
            self.plan, self.saved_plan = self.saved_plan, None
        self.active = self.paused = self.trial = False
        self.pending = None
        self.progress.reset()
        self.browser.timer_allowed = self.browser.timer_speed = None
        self.ui.ui_act_auto.setChecked(False)
        if self.browser.on_weread():
            self.browser.web.page().runJavaScript(
                "window.wxReaderScheduled=false;window.resetChapterTurn?.()", WORLD)
        self.win.refreshSpeed()
        self.win.refreshStatusTip(text)
        if save:
            self.flush()
        self.refresh()
        if close:
            self.quitting = True
            QTimer.singleShot(0, self.try_quit)
        elif self.started_from_task:
            self.started_from_task = False

    def try_quit(self):
        if not self.closed and self.quitting and not self.dialog and not QApplication.activeModalWidget():
            self.win.onToolbarQuit()

    def close(self):
        if self.closed:
            return
        self.clock.stop()
        self.server.close()
        if self.active:
            self.finish("手动退出，今天不再启动", "stopped", allow_quit=False)
        self.closed = True
        self.flush()

    def end_of_book(self):
        if not self.active or self.opening or self.paused:
            return
        now = time.monotonic()
        if not self.plan.loop or (self.last_loop and now - self.last_loop < 60):
            self.notify("全书已读完。请在下次计划前选择书籍或章节。")
            self.finish("全书已读完", "complete_book")
            return
        self.hold("loop")
        self.last_loop = now
        self.opening = 1
        self.pending = None
        self.journal.event(datetime.now(), "全书已读完，尝试从开篇继续")
        self.notify("全书已读完，正在定位开篇。")

    def run_js(self, code, callback):
        if self.pending is not None:
            return
        token = object()
        self.pending = token
        def done(value):
            if self.closed or self.pending is not token:
                return
            self.pending = None
            callback(value)
        self.browser.web.page().runJavaScript(code, WORLD, done)

    def reopen(self):
        if time.monotonic() - self.last_loop > 25:
            self.notify("未找到可用开篇，已停止本次计划。")
            self.finish("无法定位开篇", "failed")
            return
        def result(value):
            if value == "chosen":
                self.opening = 0
                self.progress.reset()
                self.transition("loading")
                self.journal.event(datetime.now(), "已选择开篇")
            else:
                self.opening += 1
        self.run_js("window.openFirstChapter?.(%s)" % ("true" if self.opening in (1, 7) else "false"), result)

    def sample(self, data):
        if not self.active or self.paused or self.opening:
            return
        if not data or not self.browser.is_ready:
            self.hold("loading")
            return
        sample = json.loads(data)
        state = sample["state"]
        if state != "ready":
            self.hold(state)
            return
        link = self.book()
        if not link or book_key(link) != book_key(self.plan.book):
            self.hold("wrong")
            return
        now = datetime.now()
        if now.date() != self.session_day:
            return
        mono = time.monotonic()
        if self.journal.data.get("last") != link:
            self.journal.data["last"] = link
            self.journal.dirty = True
        delta = self.progress.sample(now, mono, sample["page"], sample["y"], self.browser.timer_allowed)
        self.browser.timer_allowed = True
        if delta:
            self.last_motion = mono
            if self.trial:
                self.trial_seconds += delta
            else:
                self.journal.add(now.date(), min(delta, self.goal - self.journal.seconds(now.date())))
        self.transition("reading" if mono - self.last_motion < 12 else "stalled")
        elapsed = self.trial_seconds if self.trial else self.journal.seconds(self.session_day)
        # Completion and the minute counter must use the same boundary. In
        # particular, 59.999 seconds is still the first unfinished minute.
        if elapsed >= self.goal:
            self.finish("试读完成" if self.trial else "今天的阅读目标已完成")
        self.refresh()

    def tick(self):
        if self.closed:
            return
        if self.quitting:
            self.try_quit()
            return
        now, mono = datetime.now(), time.monotonic()
        if mono - self.last_tick > 4:
            self.progress.reset()
            self.pending = None
            self.last_motion = mono
        self.last_tick = mono
        if self.journal.dirty and mono - self.last_flush > 12:
            self.flush()
        if self.active and now.date() != self.session_day:
            self.finish("跨日结束，已保存当天记录", "stopped")
            return
        if not self.active and not self.dialog and not self.error:
            if self.plan.due(now, self.journal):
                self.start(now)
            elif self.started_from_task:
                self.quitting = True
                self.try_quit()
                return
        self.refresh()
        if not self.active:
            return
        if self.paused:
            self.last_motion = mono
            return
        if mono - self.last_motion >= 600:
            self.notify("连续10分钟没有正文进度，已停止本次计划。")
            self.finish("长时间无正文进度", "failed")
            return
        if self.opening:
            self.reopen()
            return
        if self.browser.load_failed or self.state == "error":
            self.hold("error")
            if mono - self.last_retry >= 30:
                self.last_retry = mono
                self.transition("loading")
                self.browser.web.setUrl(QUrl(self.selected()))
            return
        if not self.browser.is_ready:
            self.hold("loading")
        elif not self.book():
            self.hold("login")
        elif book_key(self.book()) != book_key(self.plan.book):
            self.hold("wrong")
        else:
            self.run_js("window.timerState?.(true)", self.sample)
