# -*- coding: utf-8 -*-
"""WxReader desktop entry point."""
import sys
import tempfile
from os.path import join

from qt_compat import QApplication, QLocale, Qt, QtCore, USE_CEF, exec_qt
from conf.Config import Config
from conf.Lang import LanguageKeys
from conf.ResMap import ResMap
from conf import Resources  # registers the embedded Qt resources on import
from helper.Cmm import Cmm
from helper.GUI import GUI
from helper.I18n import I18n
from helper.Preferences import gPreferences, UserKey
from ui.view.WindowView import WindowView


def initialize_cef(check):
    from cefpython3 import cefpython as cef
    sys.excepthook = cef.ExceptHook
    cef.Initialize(settings={
        "debug": Config.DEBUG,
        "locale": join(cef.GetModuleDirectory(), Config.LocaleAt),
        "windowless_rendering_enabled": True,
        "persist_user_preferences": not check,
        "persist_session_cookies": not check,
        "log_file": "" if check else join(Cmm.appStorageAt(), "cef.log"),
        "log_severity": cef.LOGSEVERITY_DISABLE if check else cef.LOGSEVERITY_DEFAULT,
        "cache_path": "" if check else Cmm.appStorageAt(),
        "context_menu": {"enabled": False},
    }, switches={"disable-gpu": "", "disable-gpu-compositing": ""})
    return cef


def run(check=False, test_background=False):
    Config.DEBUG = "--DEBUG" in sys.argv
    if not USE_CEF:
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    QLocale.setDefault(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
    gPreferences.init()
    if check:
        gPreferences.set(UserKey.Reader.LatestUrl, "about:blank")
        gPreferences.set(UserKey.Reader.Scrollable, False)
    cef = initialize_cef(check) if USE_CEF else None
    app = QApplication(sys.argv)
    app.setStyleSheet(Cmm.readFile(ResMap.theme_default))
    app.setWindowIcon(GUI.icon(ResMap.icon_app))
    app.setApplicationName(Config.AppName)
    app.setApplicationDisplayName(I18n.text(LanguageKeys.app_name))

    win = WindowView()
    if check:
        from desktop_smoke import SmokeTest
        win.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if sys.platform == "win32":
            win.move(-20000, -20000)
        probe = SmokeTest(win, test_background=test_background)
        probe.start()
    win.show()
    if not check:
        win.activateWindow()
        win.raise_()
    result = exec_qt(app)
    if check:
        result = 0 if probe.passed else 1
        del probe
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    del win
    if cef is not None:
        del app
        cef.Shutdown()
    return result


def main(test_background=False):
    if "--smoke-test" not in sys.argv:
        return run()
    from desktop_smoke import serve_fixture
    with tempfile.TemporaryDirectory(prefix="wxreader-check-") as temp, serve_fixture(hold_load=True) as origin:
        Config.StoragePath = temp
        Config.CheckOrigin = origin
        return run(check=True, test_background=test_background)


if __name__ == "__main__":
    sys.exit(main())
