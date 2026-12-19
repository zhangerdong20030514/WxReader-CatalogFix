"""Offline release smoke test: exercise the packaged GUI, renderer, bridge, and native chapter list."""
import json
import os
import platform
import struct
import sys
import time
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from qt_compat import QtCore, QTimer, USE_CEF, USE_WEBVIEW2
from helper.Preferences import UserKey, gPreferences
from helper.Signals import gSignals
from conf.Config import Config

FIXTURE_PATH = "/web/reader/wxreader-offline-port-test"
BACKGROUND_PATH = "/web/reader/wxreader-background-test"
BACKGROUND_HTML = """<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<style>body{margin:0}main{height:calc(100vh + 470.2px)}</style>
<main>离线章节，用于检查最小化后的滚动与自动翻章。</main>
<div class="readerFooter"><button class="readerFooter_button" hidden>下一章</button>
<button class="readerFooter_button" id="next"><span>下一页</span></button></div>
<script>
if (!location.search) sessionStorage.clear();
const next = document.querySelector('#next');
function distanceToBottom() {
    const root = document.scrollingElement;
    return root.scrollHeight - root.clientHeight - root.scrollTop;
}
next.addEventListener('click', () => {
    sessionStorage.turnGap = distanceToBottom();
    sessionStorage.turnClicks = Number(sessionStorage.turnClicks || 0) + 1;
    if (document.body.dataset.part === '2' && !location.search) {
        setTimeout(() => { location.search = '?chapter=2'; }, 1100);
    }
});
document.addEventListener('keydown', event => {
    if (event.keyCode !== 39) return;
    sessionStorage.turnKeys = Number(sessionStorage.turnKeys || 0) + 1;
    if (location.search || document.body.dataset.part) return;
    // The first navigation changes the visible page without changing location.
    // The chapter button then accepts a click only, exercising the fallback.
    sessionStorage.pageGap = distanceToBottom();
    const loader = document.createElement('div');
    loader.className = 'readerChapterContentLoading';
    loader.textContent = '加载中';
    document.body.appendChild(loader);
    setTimeout(() => {
        loader.remove();
        document.body.dataset.part = '2';
        document.querySelector('main').style.height = 'calc(100vh + 190px)';
        next.querySelector('span').textContent = '下一章';
        scrollTo(0, 0);
    }, 600);
});
</script>"""
BACKGROUND_PROBE = """JSON.stringify({
    visibility: document.visibilityState,
    offset: window.scrollY,
    chapter: location.search ? 2 : 1,
    part: Number(document.body?.dataset.part || 1),
    pageGap: Number(sessionStorage.pageGap || 0),
    gap: Number(sessionStorage.turnGap || 0),
    clicks: Number(sessionStorage.turnClicks || 0),
    keys: Number(sessionStorage.turnKeys || 0),
    fixture: location.pathname === '/web/reader/wxreader-background-test',
    installed: !!window.__wxReaderPageInstalled
})"""

HTML = """<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<style>body{margin:0}.readerCatalog{display:none;width:420px;height:580px}.readerCatalog_list_scroll_area{height:440px;overflow:auto}li{height:44px}</style>
<button class="readerControls_item catalog" title="目录">目录</button><div class="readerCatalog">
<div class="readerCatalog_actions"></div><section class="readerCatalog_list_scroll_area"><ul class="readerCatalog_list"></ul></section></div>
<!-- held resource -->
<script>
const panel=document.querySelector('.readerCatalog'), list=panel.querySelector('ul');
let html='';for(let i=0;i<3338;i++){
 const name=i===0?'扉页':i===1?'史记':i===2?'卷一·五帝本纪第一':'测试章节 '+i;
 html+='<li class="readerCatalog_list_item'+(i===3337?' readerCatalog_list_item_selected':'')+'"><div class="readerCatalog_list_item_inner readerCatalog_list_item_level_'+(i<2?1:2)+'"><div class="readerCatalog_list_item_info"><div class="readerCatalog_list_item_title"><span class="readerCatalog_list_item_title_text">'+name+'</span></div></div></div></li>';
}
const opener=document.querySelector('.catalog');
opener.onclick=()=>{
 panel.style.display='block';
 if(!list.children.length) setTimeout(()=>{
  list.innerHTML=html;
  setTimeout(()=>{panel.querySelector('.readerCatalog_actions').innerHTML='<span class="readerCatalog_scroller"></span>';},60);
 },40);
};
list.onclick=e=>{const row=e.target.closest('li');if(row){document.body.setAttribute('data-picked',row.textContent);panel.style.display='none';}};
const pending=document.getElementById('wx-test-pending');
if(pending) document.addEventListener('DOMContentLoaded',()=>{
 opener.click(); // A real user can open the panel before window.load or CEF OnLoadEnd.
 const deadline=performance.now()+7000;
 function check(){
  const count=list.querySelectorAll('[data-wxr-slot]').length;
  if(!count && performance.now()<deadline){setTimeout(check,30);return;}
  pending.dataset.rows=String(count);
  pending.dataset.state=document.readyState;
  fetch('/release-pending-resource').catch(()=>{});
 }
 check();
});
</script>"""

PROBE = """(async function(){
 if(!window.__wxReaderPageInstalled || !window.__wxReaderLargeCatalog ||
    typeof window.updateState!=='function'||window.__wxSmokeStarted)return;
 const pending=document.getElementById('wx-test-pending');
 if(pending && !pending.hasAttribute('data-rows'))return;
 window.__wxSmokeStarted=true;
 const delay=ms=>new Promise(r=>setTimeout(r,ms));
 try {
    const click=sel=>{const el=document.querySelector(sel);if(!el)throw Error('Missing '+sel);el.click();};
    const list=document.querySelector('.readerCatalog_list');
    if(pending){
        const earlyRows=Number(pending.dataset.rows);
        if(!(earlyRows>0 && earlyRows<35) || pending.dataset.state!=='interactive')
            throw Error('Long catalogue was not active before the pending resource finished');
    } else {
        click('.catalog');await delay(200);
    }
    click('[data-wxr=sort]');await delay(80);
    const reversed=list.querySelector('[data-wxr-slot="0"]')===list.lastElementChild;
    const rendered=list.querySelectorAll('[data-wxr-slot]').length;
    const area=list.parentElement;
    for(let i=0;i<60 && !document.querySelector('[data-wxr-jump]');i++)await delay(20);
    click('[data-wxr-jump]');
    const reachedEnd=area.scrollHeight-area.scrollTop-area.clientHeight<=1;
    click('[data-wxr-jump]');
    if(!reachedEnd || area.scrollTop!==0)throw Error('Late native scroll arrow did not reach both ends');
    click('[data-wxr=first]');click('[data-wxr-opening] .readerCatalog_list_item_title_text');
    await delay(400);
    const chapter=document.body.getAttribute('data-picked');
    const cleanup=!document.getElementById('wxreader-large-catalog');
    const ok=list.children.length===3338 && reversed && rendered>0 && rendered<35 && chapter==='卷一·五帝本纪第一' && cleanup;
    window.updateState('WX_PORT:'+JSON.stringify({ok:ok,rows:list.children.length,painted:rendered,
      before_load:pending?Number(pending.dataset.rows):null,reverse:reversed,picked:chapter,clean:cleanup,user_agent:navigator.userAgent}));
 }catch(e){window.updateState('WX_PORT:'+JSON.stringify({ok:false,error:String(e)}));}
})()"""


@contextmanager
def serve_fixture(hold_load=False, pages=None):
    # An actual successful top-level navigation works consistently on every
    # Chromium backend, including on a read-only mounted macOS disk image.
    release = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def handle(self):
            try:
                super().handle()
            except (ConnectionResetError, BrokenPipeError):
                # Chromium can close an idle speculative connection at shutdown.
                pass

        def do_GET(self):
            if self.path == FIXTURE_PATH:
                page = HTML
                if hold_load:
                    page = page.replace('<!-- held resource -->', '<img hidden id="wx-test-pending" src="/pending.svg">')
                body, mime = page.encode("utf8"), "text/html; charset=utf-8"
            elif pages and self.path in pages:
                body, mime = pages[self.path].encode("utf8"), "text/html; charset=utf-8"
            elif self.path in (BACKGROUND_PATH, BACKGROUND_PATH + "?chapter=2"):
                body, mime = BACKGROUND_HTML.encode("utf8"), "text/html; charset=utf-8"
            elif self.path == "/pending.svg" and hold_load:
                release.wait(15)
                body, mime = b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>', "image/svg+xml"
            elif self.path == "/release-pending-resource" and hold_load:
                release.set()
                body, mime = b"", "text/plain"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield "http://127.0.0.1:" + str(server.server_port)
        finally:
            release.set()
            server.shutdown()
            thread.join(timeout=3)


class SmokeTest:
    def __init__(self, window, test_background=False):
        self.window = window
        self.view = window.view.ui_cef
        self.passed = False
        self.done = False
        self.started = time.monotonic()
        self.timer = QTimer(window)
        self.diagnostics = {}
        self.last_snapshot = 0.0
        self.test_background = test_background
        self.catalogue_result = None
        self.background_scroll = 0
        self.second_page_scroll = 0

    def start(self):
        gSignals.reader_status_tip_updated.connect(self.received)
        if not USE_CEF:
            self.view.web.loadFinished.connect(lambda ok: self.diagnostics.update(load_ok=ok))
            self.view.web.page().renderProcessTerminated.connect(
                lambda status, code: self.diagnostics.update(renderer_exit=code, reason=str(status)))
        self.timer.timeout.connect(self.poll)
        self.timer.start(400)
        QTimer.singleShot(200, self.load_fixture)

    def load_fixture(self):
        url = Config.CheckOrigin + FIXTURE_PATH
        if USE_CEF:
            self.view.page().LoadUrl(url)
        else:
            self.view.web.setUrl(QtCore.QUrl(url))

    def poll(self):
        if self.done:
            return
        if self.catalogue_result is not None:
            self.poll_background()
            return
        if time.monotonic() - self.started > 55:
            self.finish({"ok": False, "error": "Timed out waiting for the offline catalogue",
                         "ready": self.view.is_ready, "url": self.view.url()[:160],
                         "diagnostics": self.diagnostics})
            return
        if USE_CEF:
            self.view.page().ExecuteJavascript(PROBE)
        else:
            from ui.view.WebReader import WORLD
            self.view.web.page().runJavaScript(PROBE, WORLD)
            if time.monotonic() - self.last_snapshot >= 3:
                self.last_snapshot = time.monotonic()
                state = """JSON.stringify({origin:location.origin,document:document.readyState,
                    bridge:typeof window.updateState,catalog:!!window.__wxReaderLargeCatalog,
                    page:!!window.__wxReaderPageInstalled,rows:document.querySelectorAll('.readerCatalog_list_item').length})"""
                self.view.web.page().runJavaScript(state, WORLD,
                    lambda value: self.diagnostics.update(page_state=value) if value else None)

    def received(self, status):
        if status.startswith("WX_PORT:") and not self.done:
            result = json.loads(status[len("WX_PORT:"):])
            if self.test_background and result["ok"]:
                self.catalogue_result = result
                self.started = time.monotonic()
                self.window.showMinimized()
                self.view.web.setUrl(QtCore.QUrl(Config.CheckOrigin + BACKGROUND_PATH))
            else:
                self.finish(result)

    def poll_background(self):
        if time.monotonic() - self.started > 50:
            self.finish(dict(self.catalogue_result, ok=False, error="Minimized reading did not advance",
                             background_scroll_px=self.background_scroll, diagnostics=self.diagnostics))
            return
        page = self.view.web.page()
        self.diagnostics.update(background_ready=self.view.is_ready, background_url=self.view.url(),
                                background_minimized=self.window.isMinimized(),
                                background_lifecycle=page.lifecycleState().name)
        from ui.view.WebReader import WORLD
        page.runJavaScript(BACKGROUND_PROBE, WORLD, self.background_sample)

    def background_sample(self, sample):
        if self.done or not sample:
            return
        sample = json.loads(sample)
        self.diagnostics["background_page"] = sample
        if not self.view.is_ready or not sample["fixture"] or not self.window.isMinimized():
            return
        if sample["visibility"] != "hidden":
            self.diagnostics["background_visibility"] = sample["visibility"]
            return
        action = self.window.view.ui_act_auto
        if not action.isChecked():
            gPreferences.set(UserKey.Reader.Speed, 24)
            action.trigger()
        if sample["chapter"] == 1:
            if sample["part"] == 1:
                self.background_scroll = max(self.background_scroll, sample["offset"])
            else:
                self.second_page_scroll = max(self.second_page_scroll, sample["offset"])
        elif self.background_scroll and sample["offset"] > 0:
            action.trigger()
            if (sample["clicks"] != 1 or sample["keys"] != 2 or not self.second_page_scroll
                    or abs(sample["gap"]) > 1 or abs(sample["pageGap"]) > 1):
                self.finish(dict(self.catalogue_result, ok=False, error="Missing, duplicate or early turn",
                                 diagnostics=self.diagnostics))
                return
            self.finish(dict(self.catalogue_result, background_scroll_px=self.background_scroll,
                             same_url_second_page_px=self.second_page_scroll, page_gap_px=sample["pageGap"],
                             turn_clicks=sample["clicks"], bottom_gap_px=sample["gap"],
                             turn_keys=sample["keys"],
                             background_second_chapter_px=sample["offset"], background_chapter=2,
                             window_minimized=True, document_visibility=sample["visibility"]))

    def finish(self, result):
        self.done = True
        self.timer.stop()
        self.passed = bool(result.get("ok"))
        result.update(system=platform.system(), machine=platform.machine(),
                      pointer_bits=struct.calcsize("P") * 8, qt=QtCore.qVersion(),
                      backend="CEF" if USE_CEF else "WebView2" if USE_WEBVIEW2 else "QtWebEngine")
        if not USE_CEF:
            from ui.view.WebReader import engine_versions
            result.update(engine_versions())
        encoded = json.dumps(result, ensure_ascii=True)
        dest = os.environ.get("WXREADER_SMOKE_REPORT")
        if dest:
            with open(dest, "w", encoding="utf8") as output:
                output.write(encoded + "\n")
        if sys.stdout:
            print(encoded, flush=True)
        QTimer.singleShot(0, self.window.onToolbarQuit)
