"""Qt WebEngine desktop backend. The web/native bridge is isolated from the website's JS."""
import json
from os.path import join

from PySide6.QtCore import QCoreApplication, QFile, QIODevice, QObject, Qt, QUrl, Slot
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import (
    QWebEnginePage, QWebEngineProfile, QWebEngineScript, qWebEngineChromiumSecurityPatchVersion,
    qWebEngineChromiumVersion, qWebEngineVersion,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QVBoxLayout, QWidget

from conf.ResMap import ResMap
from conf.Config import Config
from helper.Cmm import Cmm
from helper.ReaderResources import catalogue_source
from helper.Preferences import UserKey, gPreferences
from helper.Signals import gSignals
from ui.model.CefModel import CefModel
from ui.view.ReaderCommands import ReaderCommands

WORLD = QWebEngineScript.ScriptWorldId.ApplicationWorld.value


def engine_versions():
    return {
        "webengine": qWebEngineVersion(),
        "chromium": qWebEngineChromiumVersion(),
        "chromium_security": qWebEngineChromiumSecurityPatchVersion(),
    }


class PageBridge(QObject):
    def __init__(self, view):
        super().__init__(view)
        self.view = view

    @Slot()
    def installed(self):
        if self.view.on_weread():
            self.view.is_ready = True

    @Slot(str)
    def status(self, value):
        if self.view.on_weread():
            self.view.updateState(value)

    @Slot(int)
    def action(self, value):
        if self.view.isReading() and self.view.scrollable():
            self.view.sendAction(value)

    @Slot(str, str)
    def notes(self, title, content):
        if self.view.isReading() and self.view.export_requested:
            self.view.export_requested = False
            self.view.savedNotes(title, content)


def reader_script():
    channel_js = QFile(":/qtwebchannel/qwebchannel.js")
    if not channel_js.open(QIODevice.ReadOnly):
        raise RuntimeError("Qt WebChannel JavaScript resource is missing")
    bootstrap = bytes(channel_js.readAll()).decode("utf8")
    catalog = catalogue_source()
    commands = Cmm.readFile(ResMap.js_inject)
    if not catalog or not commands:
        raise RuntimeError("WxReader's bundled reading scripts are missing")
    js = """
    (function () {
        if (window.top !== window || location.origin !== %s) return;
    """ % json.dumps(Config.CheckOrigin or "https://weread.qq.com") + bootstrap + """
        new QWebChannel(qt.webChannelTransport, function (channel) {
            const bridge = channel.objects.wxreader;
            window.updateState = value => bridge.status(String(value));
            window.sendAction = value => bridge.action(value);
            window.savedNotes = (name, text) => bridge.notes(String(name), String(text));
    """ + catalog + "\n" + commands + """
            bridge.installed();
        });
    })();
    """
    script = QWebEngineScript()
    script.setName("WxReader catalogue and reader controls")
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
    script.setRunsOnSubFrames(False)
    script.setWorldId(WORLD)
    script.setSourceCode(js)
    return script


class WebEngineView(QWidget, ReaderCommands):
    def __init__(self, host):
        super().__init__(host)
        self.is_ready = False
        self.export_requested = False
        self._scroll_pending = None
        self._closing = False
        self.web = QWebEngineView(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.web)

    def embedBrowser(self):
        owner = QCoreApplication.instance()
        if Config.CheckOrigin:
            self.profile = QWebEngineProfile(owner)  # off the record for offline checks
        else:
            self.profile = QWebEngineProfile("WxReader", owner)
            storage = join(Cmm.appStorageAt(), "WebEngine")
            self.profile.setPersistentStoragePath(join(storage, "profile"))
            self.profile.setCachePath(join(storage, "cache"))
            self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
        self.destroyed.connect(self.profile.deleteLater)
        page = QWebEnginePage(self.profile, self.web)
        self.web.setPage(page)
        self.channel = QWebChannel(page)
        self.bridge = PageBridge(self)
        self.channel.registerObject("wxreader", self.bridge)
        page.setWebChannel(self.channel, WORLD)
        page.scripts().insert(reader_script())
        page.newWindowRequested.connect(self._open_popup)
        self.web.loadStarted.connect(self._navigation_started)
        self.web.urlChanged.connect(lambda _: gSignals.cef_update_state.emit())
        self.web.loadFinished.connect(self._navigation_finished)
        address = gPreferences.get(UserKey.Reader.LatestUrl) or CefModel.HOME_PAGE
        if address.startswith("chrome-error:"):
            address = CefModel.HOME_PAGE
        self.web.setUrl(QUrl(address))

    def _open_popup(self, request):
        if not request.isUserInitiated():
            return
        popup = QWebEngineView(self)
        popup.setWindowFlag(Qt.WindowType.Window)
        popup.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        page = QWebEnginePage(self.profile, popup)
        popup.setPage(page)
        page.windowCloseRequested.connect(popup.close)
        page.titleChanged.connect(popup.setWindowTitle)
        request.openIn(page)
        popup.resize(600, 640)
        popup.show()

    def _navigation_started(self):
        self.is_ready = False
        self.export_requested = False
        self._scroll_pending = None
        gSignals.cef_load_start.emit()

    def _navigation_finished(self, ok):
        if not ok:
            self.is_ready = False
        gSignals.cef_load_finished.emit()

    def on_weread(self):
        if self._closing:
            return False
        url = self.web.url()
        if Config.CheckOrigin:
            origin = QUrl(Config.CheckOrigin)
            return url.scheme() == origin.scheme() and url.host() == origin.host() and url.port() == origin.port()
        return (url.scheme() == "https" and url.host() == "weread.qq.com" and
                url.port(-1) in (-1, 443))

    def url(self):
        return self.web.url().toString()

    def isReading(self):
        return self.on_weread() and self.web.url().path().startswith("/web/reader/")

    def doAuto(self):
        if self.isReading() and self.is_ready and self.scrollable():
            self.executeFunction("resetChapterTurn")
        super().doAuto()

    def executeFunction(self, name, *args):
        if self._closing or not self.on_weread():
            return
        js = "(typeof window[%s] === 'function') && window[%s](%s)" % (
            json.dumps(name), json.dumps(name), ", ".join(json.dumps(a) for a in args))
        if name == CefModel.JsMethod.ExportNotes:
            self.export_requested = True
        if name != CefModel.JsMethod.DoScroll:
            self.web.page().runJavaScript(js, WORLD)
            return
        if self._scroll_pending is not None:
            return
        token = object()
        self._scroll_pending = token
        def completed(*_):
            if self._scroll_pending is token:
                self._scroll_pending = None
        self.web.page().runJavaScript(js, WORLD, completed)

    def doBackHome(self):
        self.web.setUrl(QUrl(CefModel.HOME_PAGE))

    def doReload(self):
        self.web.reload()

    def quit(self):
        if self._closing:
            return
        if self.on_weread():
            gPreferences.set(UserKey.Reader.LatestUrl, self.url())
        self._closing = True
        self._scroll_pending = None
        self.web.stop()
