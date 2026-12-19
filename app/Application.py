# -*- coding: utf-8 -*-
"""WxReader desktop entry point."""
import sys
from datetime import datetime
from pathlib import Path
import tempfile
from os.path import join

from qt_compat import QApplication, QLocale, Qt, QtCore, QT5, USE_CEF, USE_WEBVIEW2, exec_qt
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
    Config.Schedules = not USE_CEF and not check
    if not USE_CEF and not USE_WEBVIEW2:
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    QLocale.setDefault(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
    gPreferences.init()
    if Config.Schedules:
        gPreferences.set(UserKey.Reader.Scrollable, False)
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
    if Config.Schedules:
        from ui.view.TimerController import TimerController
        win.planner = TimerController(win)
        if Config.CheckOrigin:
            from timer_smoke import Probe
            probe = Probe(win)
    if check:
        from desktop_smoke import SmokeTest
        win.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if sys.platform == "win32":
            win.move(-20000, -20000)
        probe = SmokeTest(win, test_background=test_background)
        probe.start()
    if Config.ScheduledLaunch:
        win.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if win.planner.plan.tray and win.view.ui_tray.isSystemTrayAvailable():
            # Chromium needs an initial viewport. Initialize Qt off-screen so that no
            # window, taskbar button or focus transfer is visible on a scheduled launch.
            win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            win.show()
            win.hide()
            win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, False)
        else:
            win.showMinimized() if win.planner.plan.tray else win.show()
    else:
        win.show()
    if not check and not Config.ScheduledLaunch:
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


def main(test_background=True):
    if USE_WEBVIEW2 and QT5:
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling)
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps)
        QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    if "--plan-check" in sys.argv and not USE_CEF:
        from plan_smoke import check
        return check()
    if "--smoke-test" in sys.argv:
        from desktop_smoke import serve_fixture
        options = {"ignore_cleanup_errors": True} if sys.version_info >= (3, 10) else {}
        with tempfile.TemporaryDirectory(prefix="wxreader-check-", **options) as temp, serve_fixture(hold_load=True) as origin:
            Config.StoragePath = temp
            Config.CheckOrigin = origin
            return run(check=True, test_background=test_background and not USE_CEF)
    if "--timer-smoke-test" in sys.argv and not USE_CEF:
        from timer_smoke import smoke
        return smoke()
    if USE_CEF:
        return run()

    from helper.ReadingPlan import Journal, Plan, book_key, clean_book
    from ui.view.TimerController import request_window
    Config.ScheduledLaunch = "--scheduled" in sys.argv
    if sys.platform.startswith("linux") and Config.ScheduledLaunch:
        import os
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            return 0
    profile = Path(Cmm.appStorageAt())
    if Config.ScheduledLaunch and not (profile / "timer.json").is_file():
        return 0
    try:
        profile.mkdir(parents=True, exist_ok=True)
    except OSError:
        return 1
    lock = QtCore.QLockFile(str(profile / "WxReader.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        return 0 if Config.ScheduledLaunch or request_window(profile) else 1
    try:
        if Config.ScheduledLaunch:
            try:
                plan = Plan.load(profile / "timer.json")
                journal = Journal(profile / "timer-history.json")
                if not plan.startup or not plan.due(datetime.now(), journal):
                    return 0
                last = clean_book(journal.data.get("last"))
                Config.LaunchUrl = last if last and book_key(last) == book_key(plan.book) else plan.book
            except (TypeError, OSError, ValueError):
                return 1
        return run()
    finally:
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
