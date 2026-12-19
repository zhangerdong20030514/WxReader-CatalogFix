"""Qt WebEngine desktop backend. The web/native bridge is isolated from the website's JS."""
import json
from os.path import join

from PySide6.QtCore import QCoreApplication, QFile, QIODevice, Qt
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
from ui.view.WebReader import PageBridge, WebReader

WORLD = QWebEngineScript.ScriptWorldId.ApplicationWorld.value


def engine_versions():
    return {
        "webengine": qWebEngineVersion(),
        "chromium": qWebEngineChromiumVersion(),
        "chromium_security": qWebEngineChromiumSecurityPatchVersion(),
    }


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


class WebEngineView(QWidget, WebReader):
    def __init__(self, host):
        super().__init__(host)
        self.initialize_reader()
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
        self.connect_reader()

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
