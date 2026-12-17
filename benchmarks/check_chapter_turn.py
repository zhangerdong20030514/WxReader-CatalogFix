"""Offline Qt test for fractional scroll limits and asynchronous chapter changes."""
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from conf import Resources
from conf.Config import Config
from conf.ResMap import ResMap
from helper.Cmm import Cmm
from helper.Preferences import gPreferences, UserKey
from ui.view.WebEngineView import WORLD
from ui.view.WindowView import WindowView
import desktop_smoke as fixture


PAGE = """<!doctype html><meta charset=utf-8>
<style>body{margin:0}main{height:calc(100vh + 470px)}</style>
<main class="readerChapterContent">Test</main>
<footer class="readerFooter">
<button class="readerFooter_button" id="previous">上一章</button>
<button class="readerFooter_button">上一页</button>
<button class="readerFooter_button">购买下一页</button>
<button class="readerFooter_button" aria-disabled="true">下一页</button>
<button class="readerFooter_button" id="pay">购买本章</button>
<button class="readerFooter_button" hidden>下一章</button>
<button class="readerFooter_button" id="next" disabled>下一章</button>
</footer>
<script>
const body=document.body;
body.dataset.keys=body.dataset.clicks=0;
document.addEventListener("click",e=>body.dataset.clicks=Number(body.dataset.clicks)+1);
document.addEventListener("keydown",e=>{
 if(e.keyCode!==39)return;
 body.dataset.keys=Number(body.dataset.keys)+1;
 if(body.dataset.part==='2'){
    body.dataset.part='3';
    document.querySelector('main').style.height='4000px';
    history.replaceState({},'', '?chapter=3');scrollTo(0,0);
    return;
 }
 const loader=document.createElement("div");
 loader.className="readerChapterContentLoading";
 loader.textContent="Loading";
 body.appendChild(loader);
 if(body.dataset.part==='1'){
    setTimeout(()=>{
        loader.remove();
        // Same URL, same footer element, and no scroll event on this short final page.
        body.dataset.part='2';
        document.querySelector('main').style.height='45px';
        document.querySelector('#next').textContent='下一章';
        scrollTo(0,0);
    },600);
 }
});
</script>"""


def pump(app, seconds):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        app.processEvents()
        time.sleep(.012)


def run():
    app = QApplication([])
    app.setStyleSheet(Cmm.readFile(ResMap.theme_default))
    fixture.BACKGROUND_HTML = PAGE
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile, fixture.serve_fixture() as origin:
        Config.StoragePath = profile
        Config.CheckOrigin = origin
        gPreferences.init()
        gPreferences.set(UserKey.Reader.LatestUrl, origin + fixture.BACKGROUND_PATH)
        gPreferences.set(UserKey.Reader.Speed, 1)
        window = WindowView()
        window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        window.setGeometry(-20000, -20000, 767, 611)
        window.show()
        view = window.view.ui_cef

        def js(code):
            results = []
            view.web.page().runJavaScript(code, WORLD, results.append)
            for _ in range(100):
                pump(app, .015)
                if results:
                    return results[0]
            raise TimeoutError("No reply from isolated WebEngine world")

        def snapshot():
            return json.loads(js("""JSON.stringify({dpr:devicePixelRatio,
                gap:document.scrollingElement.scrollHeight-document.scrollingElement.clientHeight-scrollY,
                y:scrollY, clicks:Number(document.body.dataset.clicks), keys:Number(document.body.dataset.keys)})"""))

        try:
            for _ in range(120):
                pump(app, .05)
                if view.is_ready:
                    break
            assert view.is_ready
            # Toolbar toggles can change the available viewport by a pixel.
            window.view.ui_act_auto.trigger()
            pump(app, .2)
            for i in range(24):
                js(f"document.querySelector('main').style.height='calc(100vh + {470 + i/10}px)';"
                   "scrollTo(0, document.scrollingElement.scrollHeight)")
                pump(app, .045)
                before = snapshot()
                if before["gap"] > .01 or before["dpr"] == 1:
                    break
            pump(app, .8)
            blocked = snapshot()
            assert blocked["clicks"] == blocked["keys"] == 0, blocked
            js("document.querySelector('#next').disabled=false")
            pump(app, 1.3)
            turning = snapshot()
            assert turning["keys"] == 1 and turning["clicks"] == 0, turning
            # Wait longer than the fallback deadline with no URL change. The old
            # footer is still present while the following chapter is loading.
            pump(app, 3.6)
            waiting = snapshot()
            assert waiting["keys"] == 1 and waiting["clicks"] == 0, waiting
            js("""document.querySelector('.readerChapterContentLoading').remove();
                  document.querySelector('main').style.height='4000px';
                  history.replaceState({},'', '?chapter=2');scrollTo(0,0)""")
            pump(app, .8)
            after = snapshot()
            assert 0 < after["y"] < 100 and after["keys"] == 1 and not after["clicks"], after
            js("""document.body.dataset.part='1';
                  document.querySelector('#next').textContent='下 一 页';
                  scrollTo(0, document.scrollingElement.scrollHeight)""")
            pump(app, 1.8)
            assert js("document.body.dataset.part") == "2"
            assert js("location.search") == "?chapter=2"
            assert snapshot()["keys"] == 2
            pump(app, 4)
            final = snapshot()
            assert js("location.search") == "?chapter=3"
            assert final["keys"] == 3 and not final["clicks"] and 0 < final["y"] < 150, final
            print(json.dumps(dict(ok=True, scale=before["dpr"], gap=before["gap"],
                                  turns=final["keys"], extra_clicks=final["clicks"],
                                  short_page=True, next_scroll=final["y"])))
        finally:
            window.close()
            pump(app, .2)


if __name__ == "__main__":
    run()
