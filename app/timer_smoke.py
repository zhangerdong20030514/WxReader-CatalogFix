"""Isolated end-to-end check of the actual Windows scheduled-launch UI, with no OS task."""
from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
import time

from qt_compat import QTimer
from conf.Config import Config
from desktop_smoke import serve_fixture, HTML
from helper.ReadingPlan import Plan, Journal
from ui.view.WebReader import WORLD

PATH = "/web/reader/0123456789abcdef"
FIRST = """<!doctype html><meta charset="utf-8">
<style>body{margin:0}main{height:calc(100vh + 470px)}</style>
<a class="readerTopBar_link">登录</a>
<main class="readerChapterContent">离线正文</main>
<button class="readerFooter_button" id="next">下一页</button>
<script>
sessionStorage.clear();
document.querySelector('#next').onclick=()=>{sessionStorage.clicks=Number(sessionStorage.clicks||0)+1;};
document.addEventListener("keydown", e=>{
    if (e.keyCode!==39) return;
    sessionStorage.keys=Number(sessionStorage.keys||0)+1;
    const main=document.querySelector('main');
    if (main.dataset.part==='2') {
        sessionStorage.secondY=scrollY;
        location.search="?end";
        return;
    }
    sessionStorage.firstY=scrollY;
    main.classList.add('readerChapterContentLoading');
    setTimeout(()=>{
        main.dataset.part='2';
        main.classList.remove('readerChapterContentLoading');
        main.style.height='calc(100vh + 325px)';
        document.querySelector('#next').textContent='下一章';
        scrollTo(0,0);
    },600);
});
</script>"""
LAST = HTML.replace("<!-- held resource -->", """<main class="readerChapterContent" style="height:calc(100vh + 240px)">末章</main>
<div class="readerFooter_ending">完</div>""").replace(
    "panel.style.display='none';", "panel.style.display='none';location.search='?opening';")
OPENING = """<!doctype html><meta charset="utf-8">
<main class="readerChapterContent" style="height:60000px">离线开篇</main>"""
result = {}


class Probe:
    def __init__(self, window):
        self.win = window
        self.c = window.planner
        self.view = self.c.browser
        self.start = time.monotonic()
        self.step = 0
        self.sample_at = 0
        self.timer = QTimer(window)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.run)
        self.timer.start()

    def js(self, code):
        self.view.web.page().runJavaScript(code, WORLD)

    def run(self):
        if self.c.closed:
            return
        elapsed = time.monotonic() - self.start
        if elapsed >= self.sample_at:
            self.sample_at = elapsed + 1.7
            self.view.web.page().runJavaScript(
                "JSON.stringify([innerHeight,scrollY,document.documentElement?.scrollHeight,document.visibilityState])",
                WORLD, lambda data: result.setdefault("frames", []).append([round(elapsed, 1),data]))
        result.update(state=self.c.state, stage=self.step, elapsed=round(elapsed, 2),
                      visible=self.win.isVisible(), minimized=self.win.isMinimized(),
                      size=[self.view.web.width(), self.view.web.height()],
                      ready=self.view.is_ready, url=self.view.url().split("/")[-1],
                      progress=self.c.journal.seconds(datetime.now().date()))
        # Slow CI displays can take several seconds to render the first page.
        # The watchdog is independent of the valid scrolling time checked below.
        if elapsed > 115:
            result["timeout"] = True
            self.win.onToolbarQuit()
            return
        if self.step == 0 and self.c.state == "login" and elapsed > 2.4:
            result["login_held"] = not self.view.scrollable() and result["progress"] == 50
            self.js("document.querySelector('a').remove();document.querySelector('main').classList.add('readerChapterContentLoading')")
            self.step = 1
        elif self.step == 1 and self.c.state == "loading" and elapsed > 4:
            result["loading_held"] = not self.view.scrollable() and result["progress"] == 50
            self.js("document.querySelector('main').classList.remove('readerChapterContentLoading')")
            self.step = 2
        elif self.step == 2 and self.c.state == "reading":
            result["hidden"] = not self.win.isVisible() or self.win.isMinimized()
            self.c.ui.ui_act_auto.trigger()
            self.pause_at = elapsed
            self.step = 3
        elif self.step == 3 and elapsed > self.pause_at + 1.4:
            result["pause_held"] = self.c.paused and not self.view.scrollable() and result["progress"] == 50
            self.c.ui.ui_act_auto.trigger()
            self.step = 4
        elif self.step == 4 and self.view.url().endswith("?end"):
            result["next_chapter"] = True
            self.step = 5
        elif self.step == 5 and self.view.url().endswith("?opening") and self.view.is_ready:
            result["reopened"] = True
            self.step = 6
            self.view.web.page().runJavaScript(
                "JSON.stringify({first:+sessionStorage.firstY,second:+sessionStorage.secondY,"
                "keys:+sessionStorage.keys,clicks:Number(sessionStorage.clicks||0)})",
                WORLD, self.verify_turns)

    def verify_turns(self, data):
        if not data:
            return
        turns = json.loads(data)
        result["turns"] = turns
        result["next_page"] = (turns["keys"] == 2 and turns["clicks"] == 0
                               and (turns["first"] or 0) >= 469 and (turns["second"] or 0) >= 324)


def smoke():
    from Application import run
    with tempfile.TemporaryDirectory(prefix="wxr-schedule-", ignore_cleanup_errors=True) as tmp, \
            serve_fixture(pages={PATH: FIRST, PATH+"?end": LAST, PATH+"?opening": OPENING}) as origin:
        Config.CheckOrigin = origin
        Config.StoragePath = tmp
        Config.ScheduledLaunch = True
        Config.LaunchUrl = origin + PATH
        path = Path(tmp)
        now = datetime.now()
        plan = Plan(enabled=True, startup=True, speed=16, at="00:00", mode=1, minutes=1,
                    book=Config.LaunchUrl, title="离线测试", since=now.date().isoformat())
        plan.save(path/"timer.json")
        j = Journal(path/"timer-history.json")
        j.data["days"][now.date().isoformat()] = {"seconds": 50}
        j.dirty = True
        j.save()
        rc = run()
        history = Journal(j.path)
        rec = history.data["days"][now.date().isoformat()]
        result.update(seconds=rec["seconds"], final=rec.get("state"), events=history.data["events"])
        result["ok"] = (rc == 0 and result.get("final") == "done" and result.get("seconds") >= 59.999
                        and all(result.get(a) for a in ("login_held","loading_held","pause_held",
                                                         "hidden","next_page","next_chapter","reopened")))
        report = json.dumps(result, ensure_ascii=False, indent=2)
        if os.environ.get("WXREADER_SMOKE_REPORT"):
            Path(os.environ["WXREADER_SMOKE_REPORT"]).write_text(report, encoding="utf8")
        return 0 if result["ok"] else 1
