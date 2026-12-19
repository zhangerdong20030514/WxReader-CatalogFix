"""Windows x86/ARM64 WebView2 adapter, hosted by a native child of the Qt window."""
import ctypes
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from qt_compat import Qt, QWidget, QVBoxLayout, QUrl, QTimer, Signal, QMessageBox, ARM_EDGE, QCoreApplication
from conf.Config import Config
from conf.ResMap import ResMap
from helper.Cmm import Cmm
from helper.ReaderResources import catalogue_source
from helper.Signals import gSignals
from ui.view.WebReader import WebReader, PageBridge

_host_type = None


def host_type():
    global _host_type
    if _host_type is None:
        # The Qt GUI thread runs the Windows message loop used by WebView2.
        if ctypes.windll.ole32.OleInitialize(None) not in (0, 1):
            raise RuntimeError("无法初始化浏览器界面线程")
        if ARM_EDGE:
            from pythonnet import load
            directory = Path(sys._MEIPASS)/"WxEdge"
            load("coreclr", runtime_config=str(directory/"WxReader.runtimeconfig.json"),
                 dotnet_root=str(directory/"dotnet"))
        else:
            directory = Path(sys.executable).resolve().parent
        import clr
        clr.AddReference(str(directory/"Microsoft.Web.WebView2.Core.dll"))
        clr.AddReference(str(directory/"WxReader.EdgeHost.dll"))
        from WxReader import EdgeHost
        _host_type = EdgeHost
    return _host_type


def versions():
    try:
        return {"webview2": str(host_type().Version())}
    except Exception as exc:
        if sys.stderr:
            print("WebView2 runtime:", str(exc)[:420], file=sys.stderr)
        return {"webview2": "不可用"}


def reader_script(origin):
    commands = Cmm.readFile(ResMap.js_inject)
    if not commands:
        raise RuntimeError("Missing reading controls")
    return """
    (() => {
        if (window !== top || location.origin !== %s) return;
        const send = (...values) => window.chrome.webview.postMessage(JSON.stringify(values));
        document.addEventListener("DOMContentLoaded", () => {
            window.updateState = text => send("status", String(text));
            window.sendAction = action => send("action", action);
            window.savedNotes = (name, text) => send("notes", String(name), String(text));
    """ % json.dumps(origin) + catalogue_source() + "\n" + commands + """
            send("ready");
        }, {once:true});
    })();
    """


class EdgeWidget(QWidget):
    loadStarted = Signal()
    loadFinished = Signal(bool)
    urlChanged = Signal(QUrl)
    renderProcessTerminated = Signal(str, int)

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self._url = QUrl("about:blank")
        self._title = ""
        self._host = None
        self._calls = {}
        self._number = 0
        self._closed = False
        self._events = QTimer(self)
        self._events.timeout.connect(self._poll)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)

    def initialize(self):
        cls = host_type()
        from System import IntPtr
        self._host = cls()
        self._sync_bounds()
        origin = Config.CheckOrigin or "https://weread.qq.com"
        directory = Path(Cmm.appStorageAt()) / "WebView2"
        self._host.Start(IntPtr(int(self.winId())), str(directory), origin, reader_script(origin))
        self._events.start(32)

    def _sync_bounds(self):
        if self._host is not None and not self._closed and not QCoreApplication.closingDown():
            scale = self.devicePixelRatioF()
            self._host.SetBounds(round(self.width()*scale), round(self.height()*scale),
                                 self.isVisible() and not self.window().isMinimized())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_bounds()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_bounds()

    def hideEvent(self, event):
        super().hideEvent(event)
        if self._host is not None and not self._closed and not QCoreApplication.closingDown():
            self._host.SetBounds(0, 0, False)

    def _poll(self):
        for _ in range(64):
            if self._closed or self._host is None:
                break
            raw = self._host.NextEvent()
            if raw is None:
                break
            event, _, value = str(raw).partition(":")
            if event == "js":
                token, _, data = value.partition(":")
                callback = self._calls.pop(int(token), None)
                if callback:
                    try:
                        result = json.loads(data)
                    except (ValueError, TypeError):
                        result = None
                    callback(result)
            elif event in ("start", "url"):
                self._url = QUrl(value)
                if event == "start":
                    self.loadStarted.emit()
                self.urlChanged.emit(self._url)
            elif event == "loaded":
                self.loadFinished.emit(value == "1")
            elif event == "title":
                self._title = value
            elif event == "msg" and self.owner.on_weread():
                self._handle_message(value)
            elif event == "key":
                action = self.window().actionForShortcut(value)
                if action is not None:
                    action.trigger()
            elif event == "error":
                self.loadFinished.emit(False)
                self.renderProcessTerminated.emit(value, 1)
                self.owner.updateState("WebView2加载失败")
                if sys.stderr:
                    print("WebView2:", value[:280], file=sys.stderr, flush=True)

    def _handle_message(self, message):
        try:
            data = json.loads(message)
        except (ValueError, RecursionError):
            return
        if not isinstance(data, list) or not data:
            return
        bridge = self.owner.bridge
        if data == ["ready"]:
            bridge.installed()
        elif data[0] == "status" and len(data) == 2 and isinstance(data[1], str):
            bridge.status(data[1][:4096])
        elif data[0] == "action" and len(data) == 2 and type(data[1]) is int and data[1] in (1, 2):
            bridge.action(data[1])
        elif data[0] == "notes" and len(data) == 3 and all(isinstance(v, str) for v in data):
            bridge.notes(data[1][:150], data[2])

    def setUrl(self, target):
        if self._host and not self._closed:
            self._host.Go(target.toString())

    def reload(self):
        if self._host and not self._closed:
            self._host.Reload()

    def page(self):
        return self

    def title(self):
        return self._title

    def url(self):
        return self._url

    def lifecycleState(self):
        return SimpleNamespace(name="Visible" if self.isVisible() else "Hidden")

    def runJavaScript(self, script, world, callback=None):
        if self._closed or self._host is None:
            if callback:
                callback(None)
            return
        token = 0
        if callback is not None:
            self._number += 1
            token = self._number
            self._calls[token] = callback
        self._host.Execute(token, script)

    def stop(self):
        self._closed = True
        self._events.stop()
        self._calls.clear()
        if self._host:
            self._host.Dispose()
            self._host = None


class EdgeView(QWidget, WebReader):
    def __init__(self, host):
        super().__init__(host)
        self.initialize_reader()
        self.bridge = PageBridge(self)
        self.web = EdgeWidget(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.web)

    def embedBrowser(self):
        if versions()["webview2"] == "不可用":
            if not (Config.ScheduledLaunch or Config.CheckOrigin):
                QMessageBox.warning(self, "WebView2", "请安装Microsoft Edge WebView2运行时后重试。\n"
                                    "https://developer.microsoft.com/microsoft-edge/webview2/")
            raise SystemExit(2)
        self.web.initialize()
        self.connect_reader()
        self.bind_keys()
        gSignals.shortcuts_changed.connect(self.bind_keys)

    def bind_keys(self):
        if self.web._host is not None:
            keys = (k for k,(action,_) in self.window().view.toolbar_bindings.items() if not action.shortcut().isEmpty())
            self.web._host.SetShortcuts("|".join(keys))
