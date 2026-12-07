import ctypes
from ctypes import wintypes
from typing import Optional

from qt_compat import QTimer, QWidget
from cefpython3 import cefpython as cef

from conf.Lang import LanguageKeys
from conf.ResMap import ResMap
from helper.Cmm import Cmm
from helper.I18n import I18n
from helper.Preferences import UserKey, gPreferences
from helper.Signals import gSignals
from ui.model.CefModel import CefModel
from ui.view.ReaderCommands import ReaderCommands
from helper.ReaderResources import catalogue_source

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
_user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_int, ctypes.c_int, wintypes.UINT)

# Translate CEF's window-local key events to the same sequences used by QAction.
_MODIFIER_KEYS = (cef.EVENTFLAG_SHIFT_DOWN | cef.EVENTFLAG_CONTROL_DOWN |
                  cef.EVENTFLAG_ALT_DOWN | cef.EVENTFLAG_COMMAND_DOWN)
_KEY_TRANSITIONS = (cef.KEYEVENT_RAWKEYDOWN, cef.KEYEVENT_KEYDOWN, cef.KEYEVENT_KEYUP)
_KEY_SEQUENCES = {(0, 0x70 + offset): 'F{}'.format(offset + 1) for offset in range(12)}
_KEY_SEQUENCES.update({(0, 0xBB): '=', (0, 0xBD): '-', (cef.EVENTFLAG_ALT_DOWN, ord('Q')): 'Alt+Q'})
_WM_SYSCOMMAND = 0x0112
_SC_KEYMENU = 0xF100


def install_reader(handler, frame):
    frame.ExecuteJavascript(handler.js_catalog)
    frame.ExecuteJavascript(handler.js_inject)
    handler.is_ready = True
    gSignals.cef_load_finished.emit()

class ClientHandler(object):
    """CEF浏览器事件监听"""

    def __init__(self, action_for_shortcut=None):
        self.is_ready = False
        self._action_for_shortcut = action_for_shortcut
        self.f10_menu_pending = False
        self.js_inject = Cmm.readFile(ResMap.js_inject)
        self.js_catalog = catalogue_source()

    # noinspection PyUnusedLocal
    # noinspection PyMethodMayBeStatic
    def OnLoadingProgressChange(self, browser, progress):
        """页面加载进度事件"""
        # print('=> DisplayHandler::OnLoadingProgressChange()')
        # print("     progress: ", progress)
        return True

    # noinspection PyUnusedLocal
    # noinspection PyMethodMayBeStatic
    def OnAddressChange(self, browser, frame, url):
        """页面URL切换事件"""
        if not frame.IsMain():
            return
        # print('=> DisplayHandler:OnAddressChange()')
        # print("     url: ", url)
        gSignals.cef_update_state.emit()

    # noinspection PyUnusedLocal
    # noinspection PyMethodMayBeStatic
    def OnLoadStart(self, browser, frame):
        """页面加载开始事件"""
        if not frame.IsMain():
            return
        self.is_ready = False
        # The reader can accept clicks while images and other resources are still loading.
        # This independent, idempotent script does not require the JS-to-Python bridge.
        frame.ExecuteJavascript(self.js_catalog)
        # print('=> LoadHandler::OnLoadStart()')
        # print("     url: ", browser.GetUrl())
        gSignals.cef_load_start.emit()

    # noinspection PyUnusedLocal
    # noinspection PyMethodMayBeStatic
    def OnLoadEnd(self, browser, frame, http_code):
        """页面加载结束事件"""
        if not frame.IsMain():
            return
        # print("=> LoadHandler::OnLoadEnd()")
        # print("     http code: ", http_code)
        if 200 <= http_code < 300 or http_code == 304:
            install_reader(self, frame)
        else:
            self.is_ready = False

    # noinspection PyUnusedLocal
    # noinspection PyMethodMayBeStatic
    def OnLoadError(self, browser, frame, error_code, error_text_out, failed_url):
        """页面加载失败事件"""
        # Replacing an in-flight navigation also reports ERR_ABORTED, sometimes
        # after the replacement document is ready.
        if error_code == cef.ERR_ABORTED or not frame.IsMain():
            return
        self.is_ready = False
        reason = "".join(error_text_out)
        reason = I18n.text(LanguageKeys.debug_network_error).format(error_code, reason)
        # print("=> LoadHandler::OnLoadError()")
        # print("     url : ", failed_url)
        # print("     code: ", error_code)
        # print("     text: ", reason)
        frame.ExecuteFunction(CefModel.JsMethod.Alert, reason)
        Cmm.playBeep()

    # noinspection PyUnusedLocal
    # noinspection PyMethodMayBeStatic
    def OnPreKeyEvent(self, browser, event, event_handle, is_keyboard_shortcut_out):
        """Only consume keys bound to an enabled action in the active reader window."""
        kind = event.get("type")
        if not self._action_for_shortcut or kind not in _KEY_TRANSITIONS:
            return False
        self.f10_menu_pending = False
        modifiers = event.get("modifiers", 0) & _MODIFIER_KEYS
        sequence = _KEY_SEQUENCES.get((modifiers, event.get("windows_key_code")))
        if sequence is None or (event.get("focus_on_editable_field") and sequence in ('=', '-')):
            return False
        action = self._action_for_shortcut(sequence)
        if action is None:
            return False
        self.f10_menu_pending = sequence == 'F10'
        # Windows lParam bit 30 distinguishes a held key from its initial press.
        if kind == cef.KEYEVENT_RAWKEYDOWN and not (event.get("native_key_code", 0) & (1 << 30)):
            # Let CEF finish dispatching before an action opens a modal dialog or quits.
            QTimer.singleShot(0, action.trigger)
        return True

class CefView(QWidget, ReaderCommands):
    """Qt CEF 部件"""

    def __init__(self, host: QWidget):
        """
        创建 CEF 部件
        :param host: 宿主部件
        """
        super(CefView, self).__init__(host)

        self.host = host
        self.browser: Optional[cef.PyBrowser] = None
        self.handler: Optional[ClientHandler] = None

    @property
    def is_ready(self):
        return self.handler is not None and self.handler.is_ready

    def embedBrowser(self):
        """嵌入 CEF 窗体"""
        window_info = cef.WindowInfo()
        rect = [0, 0, self.width(), self.height()]
        window_info.SetAsChild(self.handleId(), rect)

        # 创建 Webview
        url = gPreferences.get(UserKey.Reader.LatestUrl) or CefModel.HOME_PAGE
        if url == "chrome-error://chromewebdata/":
            # fix [issue#19](https://github.com/DoooReyn/WxReader/issues/19)
            url = CefModel.HOME_PAGE
        self.handler = ClientHandler(self.host.actionForShortcut)
        self.browser = cef.CreateBrowserSync(window_info, url="about:blank")
        self.browser.SetClientHandler(self.handler)

        # 绑定 JS -> Py 接口
        jsb = cef.JavascriptBindings(bindToFrames=True)
        jsb.SetFunction(CefModel.PyMethod.UpdateState, self.updateState)
        jsb.SetFunction(CefModel.PyMethod.SendAction, self.sendAction)
        jsb.SetFunction(CefModel.PyMethod.SavedNotes, self.savedNotes)
        self.browser.SetJavascriptBindings(jsb)
        self.browser.LoadUrl(url)

    def handleId(self):
        """CEF 窗口ID"""
        return int(self.winId())

    def consumeF10Menu(self, native_message):
        # Windows can request the top-level system menu after CEF has handled F10.
        if not self.handler or not self.handler.f10_menu_pending:
            return False
        msg = wintypes.MSG.from_address(int(native_message))
        if msg.message == _WM_SYSCOMMAND and (msg.wParam & 0xFFF0) == _SC_KEYMENU and msg.lParam == 0:
            self.handler.f10_menu_pending = False
            return True
        return False

    def quit(self):
        """退出 CEF"""
        if self.browser:
            self.handler._action_for_shortcut = None
            gPreferences.set(UserKey.Reader.LatestUrl, self.browser.GetUrl())
            self.browser.CloseBrowser(True)
            self.browser = None

    def url(self):
        """当前页面网址"""
        return self.browser.GetUrl()

    def focusInEvent(self, event):
        """Webview 焦点进入事件"""
        if self.browser:
            cef.WindowUtils().OnSetFocus(self.handleId(), 0, 0, 0)
            self.browser.SetFocus(True)

    def focusOutEvent(self, event):
        """Webview 焦点移出事件"""
        if self.browser:
            self.browser.SetFocus(False)

    def moveEvent(self, _):
        """Webview 移动同步"""
        if self.browser:
            self.browser.NotifyMoveOrResizeStarted()

    def resizeEvent(self, event):
        """窗口尺寸同步"""
        if self.browser:
            self._size_child()
            self.browser.NotifyMoveOrResizeStarted()

    def showEvent(self, event):
        super(CefView, self).showEvent(event)
        if self.browser:
            self._size_child()

    def _size_child(self):
        # CEF's HWND uses device pixels. Query its actual Qt parent client rect,
        # including on WOW64 and high-DPI Windows, without activating a window.
        rect = wintypes.RECT()
        if _user32.GetClientRect(self.handleId(), ctypes.byref(rect)):
            _user32.SetWindowPos(self.browser.GetWindowHandle(), None, 0, 0,
                                 rect.right - rect.left, rect.bottom - rect.top, 0x0014)

    def executeFunction(self, *args):
        """调用 Js Function"""
        self.page().ExecuteFunction(*args)

    def doBackHome(self):
        """回到首页"""
        self.browser.LoadUrl(CefModel.HOME_PAGE)

    def doReload(self):
        """刷新页面"""
        self.browser.Reload()

    def page(self):
        """当前页面 Frame"""
        return self.browser.GetMainFrame()

    @staticmethod
    def runLoop():
        """CEF事件循环"""
        cef.MessageLoopWork()
