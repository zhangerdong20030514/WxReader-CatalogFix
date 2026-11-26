"""Offline release smoke test: exercise the packaged GUI, renderer, bridge, and native chapter list."""
import json
import os
import platform
import struct
import sys
import time

from qt_compat import QtCore, QTimer, USE_CEF
from helper.Signals import gSignals

URL = "https://weread.qq.com/web/reader/wxreader-offline-port-test"
HTML = """<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<style>body{margin:0}.readerCatalog{display:none;width:420px;height:580px}.readerCatalog_list_scroll_area{height:440px;overflow:auto}li{height:44px}</style>
<button class="readerControls_item catalog" title="目录">目录</button><div class="readerCatalog">
<span class="readerCatalog_scroller"></span><section class="readerCatalog_list_scroll_area"><ul class="readerCatalog_list"></ul></section></div>
<script>
const panel=document.querySelector('.readerCatalog'), list=panel.querySelector('ul');
let html='';for(let i=0;i<3338;i++){
 const name=i===0?'扉页':i===1?'史记':i===2?'卷一·五帝本纪第一':'测试章节 '+i;
 html+='<li class="readerCatalog_list_item'+(i===3337?' readerCatalog_list_item_selected':'')+'"><div class="readerCatalog_list_item_inner readerCatalog_list_item_level_'+(i<2?1:2)+'"><div class="readerCatalog_list_item_info"><div class="readerCatalog_list_item_title"><span class="readerCatalog_list_item_title_text">'+name+'</span></div></div></div></li>';
}list.innerHTML=html;
document.querySelector('.catalog').onclick=()=>{panel.style.display='block';};
list.onclick=e=>{const row=e.target.closest('li');if(row){document.body.setAttribute('data-picked',row.textContent);panel.style.display='none';}};
</script>"""

PROBE = """(async function(){
 if(!window.__wxReaderPageInstalled || !window.__wxReaderLargeCatalog ||
    typeof window.updateState!=='function'||window.__wxSmokeStarted)return;
 window.__wxSmokeStarted=true;
 const delay=ms=>new Promise(r=>setTimeout(r,ms));
 try {
    const click=sel=>{const el=document.querySelector(sel);if(!el)throw Error('Missing '+sel);el.click();};
    const list=document.querySelector('.readerCatalog_list');
    click('.catalog');await delay(200);
    click('[data-wxr=sort]');await delay(80);
    const reversed=list.querySelector('[data-wxr-slot="0"]')===list.lastElementChild;
    const rendered=list.querySelectorAll('[data-wxr-slot]').length;
    click('[data-wxr=first]');click('[data-wxr-opening] .readerCatalog_list_item_title_text');
    await delay(400);
    const chapter=document.body.getAttribute('data-picked');
    const cleanup=!document.getElementById('wxreader-large-catalog');
    const ok=list.children.length===3338 && reversed && rendered>0 && rendered<35 && chapter==='卷一·五帝本纪第一' && cleanup;
    window.updateState('WX_PORT:'+JSON.stringify({ok:ok,rows:list.children.length,painted:rendered,reverse:reversed,picked:chapter,clean:cleanup,user_agent:navigator.userAgent}));
 }catch(e){window.updateState('WX_PORT:'+JSON.stringify({ok:false,error:String(e)}));}
})()"""


class SmokeTest:
    def __init__(self, window):
        self.window = window
        self.view = window.view.ui_cef
        self.passed = False
        self.done = False
        self.started = time.monotonic()
        self.fixture_installed = False
        self.timer = QTimer(window)

    def start(self):
        gSignals.reader_status_tip_updated.connect(self.received)
        self.timer.timeout.connect(self.poll)
        self.timer.start(400)
        QTimer.singleShot(200, self.load_fixture)

    def load_fixture(self):
        if USE_CEF:
            self.view.page().LoadString(HTML, URL)
        else:
            self.view.web.setHtml(HTML, QtCore.QUrl(URL))

    def poll(self):
        if self.done:
            return
        if time.monotonic() - self.started > 55:
            self.finish({"ok": False, "error": "Timed out waiting for the offline catalogue", "ready": self.view.is_ready, "url": self.view.url()})
            return
        if USE_CEF:
            frame = self.view.page()
            if frame.GetUrl() != URL:
                return
            if not self.fixture_installed:
                # LoadString is an in-memory document with no HTTP status. Use the
                # same installation path as a successful real main-frame navigation.
                from ui.view.CefView import install_reader
                install_reader(self.view.handler, frame)
                self.fixture_installed = True
            frame.ExecuteJavascript(PROBE)
        else:
            from ui.view.WebEngineView import WORLD
            self.view.web.page().runJavaScript(PROBE, WORLD)

    def received(self, status):
        if status.startswith("WX_PORT:") and not self.done:
            self.finish(json.loads(status[len("WX_PORT:"):]))

    def finish(self, result):
        self.done = True
        self.timer.stop()
        self.passed = bool(result.get("ok"))
        result.update(system=platform.system(), machine=platform.machine(),
                      pointer_bits=struct.calcsize("P") * 8, qt=QtCore.qVersion(),
                      backend="CEF" if USE_CEF else "QtWebEngine")
        encoded = json.dumps(result, ensure_ascii=True)
        dest = os.environ.get("WXREADER_SMOKE_REPORT")
        if dest:
            with open(dest, "w", encoding="utf8") as output:
                output.write(encoded + "\n")
        if sys.stdout:
            print(encoded, flush=True)
        QTimer.singleShot(0, self.window.onToolbarQuit)
