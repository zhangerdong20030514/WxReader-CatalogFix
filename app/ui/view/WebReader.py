"""Shared origin checks, reading controls and host callbacks for the two browser engines."""
import json
from qt_compat import QObject, Slot, QUrl, USE_WEBVIEW2
from conf.Config import Config
from helper.Preferences import gPreferences, UserKey
from helper.Signals import gSignals
from ui.model.CefModel import CefModel
from ui.view.ReaderCommands import ReaderCommands

# Qt application script world. The Win32 adapter accepts the same call signature.
WORLD = 1


def engine_versions():
    if USE_WEBVIEW2:
        from ui.view.EdgeView import versions
    else:
        from ui.view.WebEngineView import engine_versions as versions
    return versions()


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


class WebReader(ReaderCommands):
    def initialize_reader(self):
        self.is_ready = False
        self.export_requested = False
        self._scroll_pending = None
        self._closing = False
        self.timer_allowed = None
        self.timer_speed = None
        self.load_failed = False

    def connect_reader(self):
        self.web.loadStarted.connect(self._navigation_started)
        self.web.urlChanged.connect(lambda _: gSignals.cef_update_state.emit())
        self.web.loadFinished.connect(self._navigation_finished)
        address = Config.LaunchUrl or gPreferences.get(UserKey.Reader.LatestUrl) or CefModel.HOME_PAGE
        if address.startswith("chrome-error:"):
            address = CefModel.HOME_PAGE
        self.web.setUrl(QUrl(address))

    def _navigation_started(self):
        self.is_ready = False
        self.load_failed = False
        if self.timer_allowed is not None:
            self.timer_allowed = False
        self.export_requested = False
        self._scroll_pending = None
        gSignals.cef_load_start.emit()

    def _navigation_finished(self, ok):
        self.load_failed = not ok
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

    def scrollable(self):
        return self.timer_allowed if self.timer_allowed is not None else super().scrollable()

    def speed(self):
        return self.timer_speed if self.timer_speed is not None else super().speed()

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
