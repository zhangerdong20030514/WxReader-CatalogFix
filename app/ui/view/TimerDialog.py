"""Schedule editor. Changes stay in the dialog until explicitly saved."""
from datetime import datetime, timedelta
from qt_compat import (
    Qt, QTime, QRectF, QIcon, QPainter, QPen, QPixmap, QColor,
    QApplication, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QListWidget, QMessageBox, QProgressBar, QPushButton, QScrollArea,
    QSizePolicy, QSpinBox, QTabWidget, QTimeEdit, QVBoxLayout, QWidget,
)

from helper.ReadingPlan import Plan, HISTORIES, MODES, WEEK
from helper.DesktopPlan import startup_tooltip


def clock_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor("#161c22"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawEllipse(QRectF(6, 6, 52, 52))
    p.drawLine(32, 18, 32, 33)
    p.drawLine(32, 33, 43, 39)
    p.end()
    return QIcon(pm)


CSS = """
QDialog#plan {background:#f6f8fb;}
QWidget {color:#202d41; font-size:13px;}
QLabel {background:transparent;}
QLabel#title {font-size:19px; font-weight:700;}
QLabel#heading {font-size:14px; font-weight:600; color:#142e54;}
QLabel#muted {color:#57697e; font-size:12px;}
QLabel#link {color:#165ba7; font-size:12px;}
QFrame#summary {border:1px solid #dbe6f4; border-radius:10px; background:#edf5ff;}
QProgressBar {background:#d2e2f6; border:none; border-radius:3px;}
QProgressBar::chunk {background:#276bd6; border-radius:3px; margin:0;}
QTabWidget::pane {background:white; border:1px solid #dee5ef; border-radius:7px;}
QTabBar::tab {padding:7px 15px; color:#62718a; border-bottom:2px solid transparent;}
QTabBar::tab:selected {color:#175fc2; font-weight:600; border-bottom-color:#2369d3;}
QTabBar::tab:hover {background:#e6effe;}
QScrollArea,QWidget#body {background:white; border:none;}
QCheckBox {spacing:7px; min-height:23px;}
QCheckBox:disabled, QSpinBox:disabled, QTimeEdit:disabled {color:#98a5b6;}
QSpinBox,QTimeEdit,QComboBox {min-height:27px; border:1px solid #ced9e8;
    border-radius:5px; padding:1px 6px; background:white; selection-background-color:#1b61ce;}
QSpinBox:focus,QTimeEdit:focus,QComboBox:focus {border-color:#3779cc;}
QComboBox::drop-down {width:24px; border:none;}
QComboBox::down-arrow, QSpinBox::down-arrow, QTimeEdit::down-arrow {
    image:url(:/icon/timer_down);width:12px;height:10px;}
QSpinBox::up-arrow,QTimeEdit::up-arrow {image:url(:/icon/timer_up);width:12px;height:10px;}
QSpinBox::up-button,QSpinBox::down-button,QTimeEdit::up-button,QTimeEdit::down-button {
    width:18px; border:none; background:#edf3fb; margin:1px;}
QSpinBox::up-button:hover,QSpinBox::down-button:hover,QTimeEdit::up-button:hover,QTimeEdit::down-button:hover {
    background:#d4e4ff;}
QComboBox QAbstractItemView {background:white; selection-background-color:#dfeeff;selection-color:#1a4178;}
QPushButton {color:#234263; font-size:13px; min-height:31px; min-width:55px;
             padding:0 12px; background:white; border:1px solid #ced9e8; border-radius:6px;}
QPushButton:hover {background:#f2f7ff; border-color:#79a6e2;}
QPushButton:disabled {color:#94a1b3; background:#f9fafb;}
QPushButton#primary {background:#1d62cd; border-color:#1d62cd; color:white; min-width:74px;}
QPushButton#primary:hover {background:#164fa7;}
QPushButton#stop {color:#ae3c31; border-color:#f0cbc6;}
QPushButton#plain {background:transparent; border:none; padding:0 5px; color:#315d91;}
QListWidget {border:none; background:white; outline:none;}
QListWidget::item {padding:5px 3px; border-bottom:1px solid #edf1f5;}
QListWidget::item:selected {background:#e8f2ff; color:#19477f;}
"""


def label(text, role=""):
    obj = QLabel(text)
    obj.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        obj.setObjectName(role)
    return obj


def button(name, func, role=""):
    obj = QPushButton(name)
    obj.setAutoDefault(False)
    obj.clicked.connect(func)
    if role:
        obj.setObjectName(role)
    return obj


def row(*items):
    layout = QHBoxLayout()
    layout.setSpacing(10)
    for w in items:
        if w is None:
            layout.addStretch()
        else:
            layout.addWidget(w)
    return layout


def number(limit, suffix=""):
    spin = QSpinBox()
    spin.setRange(1, limit)
    spin.setSuffix(suffix)
    spin.setMinimumWidth(90)
    return spin


def clock():
    edit = QTimeEdit()
    edit.setDisplayFormat("HH:mm")
    edit.setMinimumWidth(92)
    return edit


class TimerDialog(QDialog):
    def __init__(self, controller):
        super().__init__(controller.win)
        self.c = controller
        self.setObjectName("plan")
        self.setWindowTitle("定时阅读")
        self.setWindowIcon(clock_icon())
        self.setStyleSheet(CSS)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(12)
        self.enable = QCheckBox("启用定时阅读")
        self.boot = QCheckBox("允许系统定时启动")
        self.boot.setToolTip(startup_tooltip())
        outer.addLayout(row(label("定时阅读", "title"), None, self.enable, self.boot))
        summary = QFrame()
        summary.setObjectName("summary")
        col = QVBoxLayout(summary)
        col.setContentsMargins(15, 11, 15, 11)
        col.setSpacing(7)
        self.today = label("", "heading")
        self.week = label("", "heading")
        self.next = label("", "link")
        self.note = label("本地估算 · 以微信读书为准", "muted")
        self.bar = QProgressBar()
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 18000)
        col.addLayout(row(self.today, None, self.week))
        col.addWidget(self.bar)
        col.addLayout(row(self.next, None, self.note))
        outer.addWidget(summary)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        general = self.page("阅读计划")
        self.mode = QComboBox()
        self.mode.addItems(MODES)
        self.mode.setMinimumWidth(160)
        self.total = label("", "link")
        general.addLayout(row(label("计划方案"), self.mode, None, self.total))
        self.books = QComboBox()
        self.books.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.books.setMinimumWidth(178)
        self.books.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.pick = button("使用当前书", self.use_current)
        self.pick.setToolTip("先在主窗口打开一本书，再使用这个按钮")
        self.pick.setEnabled(bool(self.c.book()))
        line = row(label("阅读书籍"), self.books, self.pick)
        line.setStretch(1, 1)
        general.addLayout(line)
        self.simple = QWidget()
        self.at = clock()
        self.duration_label = label("每天时长")
        self.minutes = number(1440, " 分钟")
        h = row(label("开始时间"), self.at, None, self.duration_label, self.minutes)
        h.setContentsMargins(0, 0, 0, 0)
        self.simple.setLayout(h)
        general.addWidget(self.simple)
        self.preset_hint = label("周一至周六每天55分钟，周日10分钟。周六结束时计划累计5小时30分钟。", "muted")
        self.preset_hint.setWordWrap(True)
        general.addWidget(self.preset_hint)
        self.custom = QWidget()
        rows = QGridLayout(self.custom)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setVerticalSpacing(5)
        self.days = []
        for i, text in enumerate(("阅读日", "开始时间", "阅读时长", "预计结束")):
            rows.addWidget(label(text, "muted"), 0, i)
        for i, name in enumerate(WEEK):
            check, at, mins, end = QCheckBox(name), clock(), number(1440, " 分钟"), label("", "muted")
            self.days.append((check, at, mins, end))
            for n, item in enumerate(self.days[-1]):
                rows.addWidget(item, i + 1, n)
            check.toggled.connect(self.update_fields)
            at.timeChanged.connect(self.update_fields)
            mins.valueChanged.connect(self.update_fields)
        general.addWidget(self.custom)
        self.makeup = QCheckBox("当日错过开始时间后，允许补读")
        general.addWidget(self.makeup)
        self.detail = label("", "muted")
        self.detail.setWordWrap(True)
        general.addWidget(self.detail)
        self.rearm = QCheckBox("恢复今天已停止的计划，继续读完剩余时间")
        general.addWidget(self.rearm)
        general.addStretch()
        behaviour = self.page("启动与结束")
        self.tray = QCheckBox("定时启动后隐藏到系统托盘")
        self.close_after = QCheckBox("计划结束后自动退出定时启动的程序")
        behaviour.addWidget(self.tray)
        behaviour.addWidget(self.close_after)
        note = label("手动打开的窗口会保留。请保持电脑唤醒并登录桌面。移动或删除目录前请先关闭定时启动并保存。", "muted")
        note.setWordWrap(True)
        behaviour.addWidget(note)
        self.loop = QComboBox()
        self.loop.addItems(["提醒并停止本次阅读", "提醒并从开篇重新阅读"])
        behaviour.addLayout(row(label("读完整本书"), self.loop, None))
        self.speed = number(100)
        self.step = number(10)
        behaviour.addLayout(row(label("阅读速度"), self.speed, None, label("加减速步幅"), self.step))
        note = label("1为最慢。计划按本机时间执行，周一零点开始新一周。登录、加载、断网、暂停和休眠期间不计时。连续10分钟没有正文进度会结束本次计划。", "muted")
        note.setWordWrap(True)
        behaviour.addWidget(note)
        behaviour.addStretch()
        history = QWidget()
        log = QVBoxLayout(history)
        log.setContentsMargins(15, 12, 15, 8)
        self.seven = label("", "heading")
        self.seven.setAlignment(Qt.AlignmentFlag.AlignCenter)
        log.addWidget(self.seven)
        log.addWidget(label("最近记录 · 仅统计定时阅读，试读与手动阅读不计入", "muted"))
        self.history = QListWidget()
        log.addWidget(self.history)
        self.last_events = None
        self.tabs.addTab(history, "本地记录")
        self.reset = button("恢复默认", lambda: self.load(Plan()), "plain")
        self.test = button("试读 1 分钟", self.preview)
        self.test.setToolTip("立即试读所选书籍，不保存设置、不注册计划任务、不计入统计")
        self.stop = button("结束本次", self.stop_now, "stop")
        self.submit = button("保存计划", self.save, "primary")
        outer.addLayout(row(self.reset, self.test, self.stop, None, button("取消", self.reject), self.submit))
        self.enable.toggled.connect(self.toggle)
        self.boot.toggled.connect(self.update_fields)
        self.mode.currentIndexChanged.connect(self.update_fields)
        self.minutes.valueChanged.connect(self.update_fields)
        self.at.timeChanged.connect(self.update_fields)
        self.makeup.toggled.connect(self.update_fields)
        self.load(self.c.saved_plan or self.c.plan)
        available = self.screen().availableGeometry()
        self.resize(min(606, available.width()-30), min(730 if self.mode.currentIndex() == 2 else 551,
                                                      available.height()-48))
        self.setMinimumSize(528, min(485, available.height()-40))

    def page(self, title):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.tabs.addTab(scroll, title)
        body = QWidget()
        body.setObjectName("body")
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(17, 16, 17, 16)
        layout.setSpacing(12)
        return layout

    def toggle(self, enabled):
        if not enabled:
            self.boot.setChecked(False)
        self.boot.setEnabled(enabled)
        self.update_fields()

    def use_current(self):
        current = self.c.book()
        if not current:
            QMessageBox.information(self, "选择书籍", "请先从书架打开需要阅读的书籍。")
            return
        name = self.c.browser.web.title().split(" - 微信读书")[0].strip()[:60] or "当前书籍"
        self.add_book(current, name)

    def add_book(self, link, name):
        idx = self.books.findData(link)
        if idx == -1:
            self.books.addItem(name or "已选书籍", link)
            idx = self.books.count() - 1
        self.books.setCurrentIndex(idx)

    def load(self, plan):
        self.filling = True
        self.enable.setChecked(plan.enabled)
        self.boot.setChecked(plan.startup)
        self.boot.setEnabled(plan.enabled)
        self.mode.setCurrentIndex(plan.mode)
        self.books.clear()
        self.add_book(HISTORIES, "二十四史")
        if plan.book:
            self.add_book(plan.book, plan.title)
        elif self.c.book():
            self.use_current()
        self.at.setTime(QTime.fromString(plan.at, "HH:mm"))
        self.minutes.setValue(plan.minutes)
        for controls, item in zip(self.days, plan.days):
            controls[0].setChecked(item[0])
            controls[1].setTime(QTime.fromString(item[1], "HH:mm"))
            controls[2].setValue(item[2])
        self.makeup.setChecked(plan.catch_up)
        self.tray.setChecked(plan.tray)
        self.close_after.setChecked(plan.quit_after)
        self.loop.setCurrentIndex(int(plan.loop))
        self.speed.setValue(plan.speed)
        self.step.setValue(plan.step)
        self.rearm.setChecked(False)
        self.filling = False
        self.update_fields()

    def collect(self):
        return Plan(enabled=self.enable.isChecked(), startup=self.boot.isChecked(),
                    tray=self.tray.isChecked(), quit_after=self.close_after.isChecked(),
                    catch_up=self.makeup.isChecked(), mode=self.mode.currentIndex(),
                    at=self.at.time().toString("HH:mm"), minutes=self.minutes.value(),
                    days=[[e.isChecked(), a.time().toString("HH:mm"), m.value()] for e, a, m, _ in self.days],
                    book=self.books.currentData(), title=self.books.currentText(),
                    speed=self.speed.value(), step=self.step.value(), loop=bool(self.loop.currentIndex()),
                    since=(self.c.saved_plan or self.c.plan).since)

    def update_fields(self, *_):
        if getattr(self, "filling", True):
            return
        p = self.collect()
        self.simple.setVisible(p.mode != 2)
        self.custom.setVisible(p.mode == 2)
        if p.mode == 2 and self.isVisible():
            height = min(730, self.screen().availableGeometry().height()-48)
            if self.height() < height:
                self.resize(self.width(), height)
                self.move(self.x(), min(self.y(), self.screen().availableGeometry().bottom()-height-34))
        self.preset_hint.setVisible(p.mode == 0)
        self.minutes.setVisible(p.mode == 1)
        self.duration_label.setVisible(p.mode == 1)
        total = p.week_minutes()
        self.total.setText(f"计划合计 {total // 60} 小时 {total % 60} 分钟")
        self.total.setStyleSheet("color:#aa5d08;" if total < 300 else "")
        warnings = []
        if total < 300:
            warnings.append("每周计划不足5小时。")
        if any(p.slot(i)[1] < 5 for i in range(7)):
            warnings.append("部分日期少于5分钟。")
        for box, at, length, end in self.days:
            at.setEnabled(box.isChecked())
            length.setEnabled(box.isChecked())
            t = at.time()
            end.setText(("午夜截止" if t.hour()*60+t.minute()+length.value() > 1440 else
                         t.addSecs(length.value()*60).toString("HH:mm")) if box.isChecked() else "休息")
        if any(int(a[:2])*60+int(a[-2:])+m > 1440 for a, m in (p.slot(i) for i in range(7))):
            warnings.append("跨日计划会在午夜停止。")
        if p.mode == 0 and p.catch_up:
            warnings.append("自启用日起，漏读时长分摊到周六，每天最多90分钟。")
        if not p.startup:
            warnings.append("仅在程序运行时执行。")
        self.detail.setText("".join(warnings) or "按本机时间执行，周一零点重新累计。")
        self.update_progress()

    def update_progress(self):
        if getattr(self, "filling", True):
            return
        journal = self.c.journal
        p = self.collect()
        now = datetime.now()
        day = now.date()
        total = int(journal.weekly(day))
        target = p.target(day, journal)
        self.today.setText(f"今日  {int(journal.seconds(day) // 60)} / {target} 分钟")
        self.week.setText(f"本周  {total//60} / 300 分钟")
        self.bar.setValue(min(total, 18000))
        if self.c.error:
            status = self.c.error
        elif self.c.active:
            status = self.c.ui.ui_timer_button.text()
        else:
            status = "下次运行  " + p.next_time(now, journal)
        self.next.setText(status)
        self.rearm.setVisible(p.enabled and journal.blocked(day) and journal.seconds(day) < target * 60)
        self.stop.setVisible(self.c.active)
        self.test.setVisible(not self.c.active)
        monday = day - timedelta(days=day.weekday())
        self.seven.setText("     ".join(name+" "+str(int(journal.seconds(monday + timedelta(days=i))//60))
                                      for i, name in enumerate(WEEK)) + " 分钟")
        events = journal.data["events"]
        if self.last_events != events:
            self.last_events = events[:]
            self.history.clear()
            self.history.addItems(list(reversed(events)) or ["启用计划后，开始、暂停和完成时间会显示在这里。"])

    def stop_now(self):
        self.c.stop_today()
        self.reject()

    def preview(self):
        p = self.collect()
        if self.c.error:
            QMessageBox.warning(self, "无法试读", self.c.error)
            return
        self.accept()
        self.c.start(datetime.now(), trial_plan=p)

    def save(self):
        p = self.collect()
        if self.c.active and QMessageBox.question(self, "正在阅读", "保存后会结束本次阅读，并按新计划重新判断。继续保存吗？") != QMessageBox.StandardButton.Yes:
            return
        self.submit.setEnabled(False)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        error = None
        try:
            self.c.apply(p, self.rearm.isVisible() and self.rearm.isChecked())
        except (OSError, ValueError) as exc:
            error = str(exc)
        finally:
            QApplication.restoreOverrideCursor()
            self.submit.setEnabled(True)
        if error:
            QMessageBox.warning(self, "未能保存计划", error)
        else:
            self.accept()
