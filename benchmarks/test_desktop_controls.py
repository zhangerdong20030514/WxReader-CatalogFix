"""Offline regressions for cancelled navigations and application shortcuts."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from qt_compat import QApplication, Qt, QT5, USE_CEF, QWidget
from conf import Resources  # register the packaged Qt resources
from conf.Config import Config
from helper.Cmm import Cmm
from helper.Preferences import ShortcutMode, UserKey, gPreferences
from ui.view.OptionsView import OptionsView
from ui.view.WindowView import WindowView

if QT5:
    from PySide2.QtTest import QTest
else:
    from PySide6.QtTest import QTest
if USE_CEF:
    from ctypes import addressof, wintypes
    from ui.view.CefView import CefView, ClientHandler, cef


class DesktopControlsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        profile = tempfile.TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        storage = patch.object(Config, "StoragePath", profile.name)
        storage.start()
        self.addCleanup(storage.stop)
        # An existing profile predating the shortcut setting.
        Path(Cmm.appConfigAt()).write_text(json.dumps({UserKey.Reader.Speed: 17}), encoding="utf8")
        gPreferences.init()

    @unittest.skipUnless(USE_CEF, "Windows CEF error callback")
    def test_cancelled_navigation_does_not_clear_ready_or_report_an_error(self):
        handler = ClientHandler()
        frame = Mock()
        frame.IsMain.return_value = True
        handler.is_ready = True
        with patch.object(Cmm, "playBeep") as beep:
            handler.OnLoadError(None, frame, cef.ERR_ABORTED, ["ERR_ABORTED"], "")
            self.assertTrue(handler.is_ready)
            frame.ExecuteFunction.assert_not_called()
            beep.assert_not_called()

            frame.IsMain.return_value = False
            handler.OnLoadError(None, frame, -105, ["ERR_NAME_NOT_RESOLVED"], "")
            self.assertTrue(handler.is_ready)
            frame.ExecuteFunction.assert_not_called()
            beep.assert_not_called()

            frame.IsMain.return_value = True
            handler.OnLoadError(None, frame, -105, ["ERR_NAME_NOT_RESOLVED"], "")
            self.assertFalse(handler.is_ready)
            method, text = frame.ExecuteFunction.call_args[0]
            self.assertEqual(method, "alert")
            self.assertIn("ERR_NAME_NOT_RESOLVED", text)
            beep.assert_called_once()

    @unittest.skipUnless(USE_CEF, "Windows system-menu message")
    def test_system_menu_is_suppressed_only_after_a_handled_f10(self):
        view = CefView(None)
        self.addCleanup(view.close)
        view.handler = ClientHandler()
        msg = wintypes.MSG()
        msg.message, msg.wParam = 0x0112, 0xF100  # WM_SYSCOMMAND, SC_KEYMENU
        self.assertFalse(view.consumeF10Menu(addressof(msg)))
        view.handler.f10_menu_pending = True
        msg.lParam = ord(" ")  # Alt+Space opens the ordinary window menu.
        self.assertFalse(view.consumeF10Menu(addressof(msg)))
        msg.lParam = 0
        self.assertTrue(view.consumeF10Menu(addressof(msg)))
        self.assertFalse(view.consumeF10Menu(addressof(msg)))

    def test_shortcut_modes_in_qt_and_the_embedded_browser(self):
        # Real Qt actions and input events, with a local widget in place of the website.
        page = QWidget()
        page.embedBrowser = Mock()
        page.consumeF10Menu = lambda message: False
        page.doAuto = Mock()
        page.doSpeed = Mock()
        page.doScroll = Mock()
        page.quit = Mock()
        show_help = Mock()

        class TestWindow(WindowView):
            def setupCefTimer(self):
                pass

            def onToolbarHelp(self):
                show_help()

        with patch("ui.view.WindowView.BrowserView", return_value=page):
            window = TestWindow()
            window.show()
            window.activateWindow()
            self.app.processEvents()
            self.addCleanup(window.close)
            options = OptionsView()
            self.addCleanup(options.close)
            modes = options.view.ui_shortcuts
            self.assertEqual(gPreferences.get(UserKey.Reader.Speed), 17)
            self.assertEqual(modes.currentData(), ShortcutMode.ExceptF1)
            self.assertTrue(window.isActiveWindow())

            def browser_key(key, modifiers=0, editable=False):
                handled = []
                for kind in (cef.KEYEVENT_RAWKEYDOWN, cef.KEYEVENT_KEYUP):
                    event = {"type": kind, "windows_key_code": key, "modifiers": modifiers,
                             "focus_on_editable_field": editable}
                    handled.append(handler.OnPreKeyEvent(None, event, 0, [False]))
                self.assertEqual(handled[0], handled[1])
                self.app.processEvents()
                return handled[1]

            if USE_CEF:
                handler = ClientHandler(window.actionForShortcut)
                self.assertFalse(browser_key(0x70))
                self.assertFalse(browser_key(0xBD, editable=True))
                self.assertEqual(gPreferences.get(UserKey.Reader.Speed), 17)
            QTest.keyClick(window, Qt.Key_F1)
            show_help.assert_not_called()
            QTest.keyClick(window, Qt.Key_F10)
            self.assertTrue(window.view.ui_act_auto.isChecked())
            if USE_CEF:
                self.assertTrue(browser_key(0x79))
                self.assertFalse(window.view.ui_act_auto.isChecked())

            modes.setCurrentIndex(modes.findData(ShortcutMode.Off))
            self.assertTrue(all(action.shortcut().isEmpty() for action in window.view.ui_tool_bar.actions()))
            self.assertNotIn("F1", window.view.ui_act_help.toolTip())
            before = window.view.ui_act_auto.isChecked()
            QTest.keyClick(window, Qt.Key_F10)
            if USE_CEF:
                self.assertFalse(browser_key(0x79))
            self.assertEqual(window.view.ui_act_auto.isChecked(), before)
            gPreferences.init()
            self.assertEqual(gPreferences.get(UserKey.General.Shortcuts), ShortcutMode.Off)

            window.view.ui_tool_bar.widgetForAction(window.view.ui_act_help).click()
            show_help.assert_called_once()
            window.view.ui_act_pinned.trigger()
            self.assertTrue(window.view.ui_show_toolbar.isVisible())
            window.view.ui_show_toolbar.click()
            self.assertTrue(window.view.ui_tool_bar.isVisible())
            self.assertFalse(window.view.ui_show_toolbar.isVisible())

            modes.setCurrentIndex(modes.findData(ShortcutMode.All))
            QTest.keyClick(window, Qt.Key_F1)
            self.assertEqual(show_help.call_count, 2)
            if USE_CEF:
                self.assertFalse(browser_key(0x70, cef.EVENTFLAG_CONTROL_DOWN))
                self.assertTrue(browser_key(0x70))
                self.assertEqual(show_help.call_count, 3)
            other = QWidget()
            other.show()
            other.activateWindow()
            self.app.processEvents()
            self.addCleanup(other.close)
            self.assertFalse(window.isActiveWindow())
            before = show_help.call_count
            QTest.keyClick(other, Qt.Key_F1)
            if USE_CEF:
                self.assertFalse(browser_key(0x70))
            self.assertEqual(show_help.call_count, before)


if __name__ == "__main__":
    unittest.main()
