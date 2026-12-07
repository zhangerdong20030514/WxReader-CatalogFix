"""Offline catalogue regression and sampler using WxReader 2.0.2's own CEF wheel."""
import ctypes as C, ctypes.wintypes as W
import json, os, sys, time, traceback
from pathlib import Path
from cefpython3 import cefpython as cef

here=Path(__file__).resolve().parent
flavour=sys.argv[1]
duration=int(sys.argv[2]) if len(sys.argv)>2 else 0
name=flavour+("-final80" if duration else "-finalcheck")
out=here/(name+".jsonl")
fixed=flavour=="fixed"
repo=here.parent if fixed else Path(os.environ.get("WXREADER_BASELINE", str(here.parent.parent/"WxReader-2.0.2")))
k=C.WinDLL("kernel32",use_last_error=True)
ps=C.WinDLL("psapi",use_last_error=True)
k.GetCurrentProcess.restype=W.HANDLE
k.SetPriorityClass.argtypes=[W.HANDLE,W.DWORD]
k.SetPriorityClass(k.GetCurrentProcess(),0x4000)
class ProcessEntry(C.Structure):
    _fields_=[("size",W.DWORD),("usage",W.DWORD),("pid",W.DWORD),("heap",C.c_size_t),("module",W.DWORD),("threads",W.DWORD),("parent",W.DWORD),("priority",W.LONG),("flags",W.DWORD),("exe",W.WCHAR*260)]
class Memory(C.Structure):
    _fields_=[("cb",W.DWORD),("faults",W.DWORD)]+[(s,C.c_size_t) for s in ("peakws","ws","peakpaged","paged","peaknonpaged","nonpaged","pagefile","peakpagefile","private")]
k.CreateToolhelp32Snapshot.argtypes=[W.DWORD,W.DWORD];k.CreateToolhelp32Snapshot.restype=W.HANDLE
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.CloseHandle.argtypes=[W.HANDLE]
k.Process32FirstW.argtypes=[W.HANDLE,C.POINTER(ProcessEntry)];k.Process32NextW.argtypes=k.Process32FirstW.argtypes
ps.GetProcessMemoryInfo.argtypes=[W.HANDLE,C.POINTER(Memory),W.DWORD]
def tree_memory():
    snap=k.CreateToolhelp32Snapshot(2,0); entry=ProcessEntry();entry.size=C.sizeof(entry); pairs=[]
    try:
        ok=k.Process32FirstW(snap,C.byref(entry))
        while ok:
            pairs.append((entry.pid,entry.parent));ok=k.Process32NextW(snap,C.byref(entry))
    finally: k.CloseHandle(snap)
    ids={os.getpid()}
    while True:
        more={p for p,par in pairs if par in ids}-ids
        if not more:break
        ids.update(more)
    private=ws=0; n=0
    for pid in ids:
        h=k.OpenProcess(0x410,False,pid)
        if h:
            try:
                mem=Memory();mem.cb=C.sizeof(mem)
                if ps.GetProcessMemoryInfo(h,C.byref(mem),mem.cb): private+=mem.private;ws+=mem.ws;n+=1
            finally:k.CloseHandle(h)
    return {"private_mib":round(private/1048576,2),"working_mib":round(ws/1048576,2),"processes":n}
def record(**data):
    data["local_time"]=time.strftime("%Y-%m-%d %H:%M:%S")
    with out.open("a",encoding="utf8") as f:f.write(json.dumps(data,ensure_ascii=False)+"\n")
    print(json.dumps(data,ensure_ascii=True),flush=True)
class Render:
    def GetViewRect(self,rect_out,**_):rect_out.extend([0,0,1050,720]);return True
    def OnPaint(self,**_): pass
class Ready:
    def __init__(self):self.loaded=False
    def OnLoadEnd(self,browser,frame,http_code):
        if frame.IsMain() and frame.GetUrl().startswith("https://weread.qq.com/web/reader/qa-offline"):
            self.loaded=True
def pump(seconds):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        cef.MessageLoopWork();time.sleep(.009)
class Replies:
    def __init__(self):self.pending={}
    def receive(self,key,value): self.pending[key]=json.loads(value)
def main():
    out.write_text("",encoding="utf8")
    cef.Initialize(settings={"windowless_rendering_enabled":True,"log_file":str(here/(name+".log")),"log_severity":cef.LOGSEVERITY_ERROR},
                   switches={"disable-gpu":"","disable-gpu-compositing":""})
    info=cef.WindowInfo();info.SetAsOffscreen(0)
    b=cef.CreateBrowserSync(window_info=info,settings={"windowless_frame_rate":20},url="about:blank")
    handler=Ready(); render=Render();b.SetClientHandler(handler);b.SetClientHandler(render)
    replies=Replies();bindings=cef.JavascriptBindings(bindToFrames=False);bindings.SetFunction("qaReply",replies.receive);b.SetJavascriptBindings(bindings)
    b.WasResized();b.SendFocusEvent(True);pump(.3)
    frame=b.GetMainFrame()
    frame.LoadString('<html><head><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="default-src &#39;none&#39;; script-src &#39;unsafe-inline&#39; &#39;unsafe-eval&#39;; style-src &#39;unsafe-inline&#39;"></head><body>Offline fixture</body></html>',"https://weread.qq.com/web/reader/qa-offline")
    limit=time.monotonic()+15
    while not handler.loaded and time.monotonic()<limit:pump(.03)
    frame=b.GetMainFrame()
    seq=[0]
    def evaluate(expr,limit=20):
        seq[0]+=1;key=str(seq[0])
        b.GetMainFrame().ExecuteJavascript("Promise.resolve().then(function(){return ("+expr+");}).then(function(v){qaReply("+json.dumps(key)+",JSON.stringify({ok:true,v:v}));},function(e){qaReply("+json.dumps(key)+",JSON.stringify({ok:false,error:String(e)}));});")
        end=time.monotonic()+limit
        while key not in replies.pending and time.monotonic()<end:pump(.01)
        if key not in replies.pending:raise RuntimeError("No renderer response: "+expr[:100])
        res=replies.pending.pop(key)
        if not res["ok"]:raise RuntimeError(res["error"])
        return res.get("v")
    try:
        assert evaluate("location.origin")=="https://weread.qq.com"
        template=(here/"fixture.html").read_text(encoding="utf8")
        content=template.split("<script>")[0].replace("CATALOG_SECTION",(here/"catalog-section.html").read_text(encoding="utf8"))
        boot=template.split("<script>",1)[1].split("</script>")[0]
        frame.ExecuteJavascript("document.body.innerHTML="+json.dumps(content,ensure_ascii=False)+";")
        frame.ExecuteJavascript(boot)
        basecode=(repo/"resources/js/inject.js").read_text(encoding="utf8")
        frame.ExecuteJavascript(basecode)
        if fixed:
            catalogcode=(repo/"resources/js/compact_catalog.js").read_text(encoding="utf8")
            frame.ExecuteJavascript(catalogcode)
            frame.ExecuteJavascript(basecode);frame.ExecuteJavascript(catalogcode)
        else:frame.ExecuteJavascript("if(window.onload)window.onload();")
        n=evaluate("document.querySelector('.readerCatalog_list').children.length");assert n==3338,n
        listener_count=evaluate("""(async function(){var parent=document.querySelector('.renderTargetContainer');for(var i=0;i<300;i++){var t=document.createElement('div');t.className='reader_toolbar_container';parent.appendChild(t);await Promise.resolve();t.remove();await Promise.resolve();}return window.qaRegistered;})()""")
        assert listener_count==(1 if fixed else 300),listener_count
        frame.ExecuteJavascript((here/"bench.js").read_text(encoding="utf8"))
        summary=evaluate("qaBench("+("true" if fixed else "false")+",16)",45)
        if fixed:
            assert summary["maxRows"]<35 and summary["picked"]=="卷一·五帝本纪第一",summary
            assert summary["cleanup"] and summary["fallback"] and summary["locked"] and summary["open_panel_preserved"],summary
        record(event="check",engine=cef.GetVersion()["chrome_version"],entries=n,selection_listeners=listener_count,results=summary,**tree_memory())
        if duration:
            start=time.monotonic();next_run=start;next_sample=start;cycles=0;max_rows=0
            while time.monotonic()-start<duration:
                now=time.monotonic()
                if now>=next_run:
                    result=evaluate("qaSoakCycle()")
                    if not result["cleanup"] or result["rows"]>=35:
                        details=evaluate("(function(){var a=document.querySelector('.readerCatalog_list_scroll_area');return {toolbar:!!document.getElementById('wxreader-large-catalog'),slots:document.querySelectorAll('[data-wxr-slot]').length,areaRect:a.getBoundingClientRect().height,hidden:document.hidden};})()")
                        raise RuntimeError("Cycle %d: %r / %r"%(cycles+1,result,details))
                    max_rows=max(max_rows,result["rows"]);cycles+=1;next_run=now+5
                if now>=next_sample:
                    mem=tree_memory()
                    if mem["private_mib"]>1300:raise RuntimeError("Resource limit: "+str(mem))
                    record(event="sample",minutes=round((now-start)/60,2),cycles=cycles,max_rows=max_rows,**mem)
                    next_sample=now+60
                pump(.25)
            record(event="complete",minutes=round((time.monotonic()-start)/60,2),cycles=cycles,max_rows=max_rows,
                   remaining_overlays=evaluate("document.querySelectorAll('#wxreader-large-catalog').length"),selection_listeners=evaluate("qaRegistered"),**tree_memory())
    finally:
        frame=None
        b.CloseBrowser(True);pump(.5);b=None;bindings=None;cef.Shutdown()
if __name__=="__main__":
    try:main()
    except Exception:traceback.print_exc();sys.exit(1)
