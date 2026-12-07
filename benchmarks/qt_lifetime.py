import gc, json, math, os, pathlib, sys, struct, tempfile, wave
root=pathlib.Path(__file__).resolve().parent
base=sys.argv[1]
repo=root.parent if base=="fixed" else pathlib.Path(os.environ.get("WXREADER_BASELINE", str(root.parent.parent/"WxReader-2.0.2")))
sys.path.insert(0,str(repo/"app"))
from PySide6.QtCore import QCoreApplication
from PySide6.QtMultimedia import QSoundEffect
from conf import Resources
from conf.Config import Config
from conf.ResMap import ResMap
from helper.Cmm import Cmm
from ui.view.CefView import ClientHandler
app=QCoreApplication([])
with tempfile.TemporaryDirectory(dir=str(root)) as tmp:
    sample=pathlib.Path(tmp)/"silent.wav"
    with wave.open(str(sample),"wb") as wav:
        wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(8000);wav.writeframes(b"\0\0"*80)
    Config.MediaAt=str(sample)
    for _ in range(32): Cmm.playBeep()
    for _ in range(8):app.processEvents()
    gc.collect()
    sounds=len(app.findChildren(QSoundEffect))
    assert sounds==(0 if base=="fixed" else 32),sounds
class Frame:
    def __init__(self,main):self.main=main;self.count=0
    def IsMain(self):return self.main
    def ExecuteJavascript(self,js):assert js;self.count+=1
class Browser:
    def __init__(self,main):self.main=main
    def GetMainFrame(self):return self.main
    def GetUrl(self):return "https://weread.qq.com/"
main=Frame(True);sub=Frame(False);b=Browser(main)
h=ClientHandler() if base=="fixed" else ClientHandler(None)
for _ in range(40):
    h.OnLoadStart(b,sub);h.OnLoadEnd(b,sub,200)
child_injections=main.count
assert child_injections==(0 if base=="fixed" else 40),child_injections
h.OnLoadStart(b,main)
if base=="fixed":
    assert main.count==1 and not h.is_ready
h.OnLoadEnd(b,main,200)
if base=="fixed":
    assert main.count==3 and h.is_ready
    for attr,filename in [('js_inject','inject.js'),('js_compact_catalog','compact_catalog.js')]:
        # Git may check out LF resources as CRLF on Windows; compare the source text.
        embedded = Cmm.readFile(getattr(ResMap,attr)).replace("\r\n", "\n")
        assert embedded == (repo/'resources/js'/filename).read_text(encoding='utf8')
print(json.dumps(dict(version=base,silent_notifications=32,retained_sound_objects=sounds,
                      child_frame_loads=40,main_frame_script_injections_from_children=child_injections)))
