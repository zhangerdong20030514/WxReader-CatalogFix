# -*- coding: utf-8 -*-

"""
@File    : WindowView.py
@Time    : 2022/10/7 15:09
@Author  : DoooReyn<jl88744653@gmail.com>
@Desc    : 主视图
"""
from typing import Optional

from qt_compat import Qt, QTimer, USE_CEF, USE_WEBVIEW2, ARM_EDGE, exec_qt
from qt_compat import (
    QLabel,
    QMainWindow,
    QMenu,
    QStatusBar,
    QSystemTrayIcon,
    QToolBar, QApplication, QLineEdit, QPushButton
)

from conf.Lang import LanguageKeys
from conf.Config import Config
from conf.Menus import MainToolbar, MainTray
from conf.ResMap import ResMap
from conf.Views import Views
from helper.Cmm import Cmm
from helper.GUI import GUI
from helper.I18n import I18n
from helper.NetHelper import NetHelper
from helper.Preferences import ShortcutMode, UserKey, gPreferences
from helper.Signals import gSignals
from ui.model.CefModel import CefModel
if USE_CEF:
    from ui.view.CefView import CefView as BrowserView
elif USE_WEBVIEW2:
    from ui.view.EdgeView import EdgeView as BrowserView
else:
    from ui.view.WebEngineView import WebEngineView as BrowserView
from ui.view.NoticeView import NoticeView, ContentFillType
from ui.view.OptionsView import OptionsView
from ui.view.SponsorView import SponsorView
from ui.view.ToolbarAction import ScrollableAction, PinnedAction, SpeedDwAction, SpeedUpAction
from ui.view.ViewDelegate import ViewDelegate


class _View(ViewDelegate):
    """主视图 UI"""

    def __init__(self, win, code, key):
        super(_View, self).__init__(win, code, key)

        # 工具栏
        # noinspection PyTypeChecker
        self.ui_tool_bar = QToolBar(self.view)
        self.ui_tool_bar.setFloatable(False)
        self.ui_tool_bar.setMovable(False)
        self.ui_tool_bar.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.ui_tool_bar.setAllowedAreas(Qt.ToolBarArea.TopToolBarArea)
        self.ui_tool_bar.setContextMenuPolicy(Qt.PreventContextMenu)
        self.ui_tool_bar.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.toolbar_bindings = {}
        self.ui_act_help = self.addToolbarAction(MainToolbar.ActionHelp)
        self.ui_act_about = self.addToolbarAction(MainToolbar.ActionAbout)
        self.ui_act_sponsor = self.addToolbarAction(MainToolbar.ActionSponsor)
        self.ui_act_back_home = self.addToolbarAction(MainToolbar.ActionBackHome)
        self.ui_act_refresh = self.addToolbarAction(MainToolbar.ActionRefresh)
        self.ui_act_pinned = self.addToolbarAction(MainToolbar.ActionPinned)
        self.ui_act_export = self.addToolbarAction(MainToolbar.ActionExport)
        self.ui_act_theme = self.addToolbarAction(MainToolbar.ActionTheme)
        self.ui_act_auto = self.addToolbarAction(MainToolbar.ActionAuto)
        self.ui_act_screen = self.addToolbarAction(MainToolbar.ActionFullscreen)
        self.ui_act_profile = self.addToolbarAction(MainToolbar.ActionProfile)
        if Config.Schedules:
            from ui.view.TimerDialog import clock_icon
            self.ui_act_timer = self.ui_tool_bar.addAction(clock_icon(), "定时")
            self.ui_act_timer.setToolTip("阅读计划与本周进度")
            self.ui_act_timer.triggered.connect(self.view.onTimerOptions)
        self.ui_act_speed_dw = self.addToolbarAction(MainToolbar.ActionSpeedDw)
        self.ui_act_speed_up = self.addToolbarAction(MainToolbar.ActionSpeedUp)
        self.ui_act_quit = self.addToolbarAction(MainToolbar.ActionQuit)
        self.applyShortcutMode()
        self.ui_act_auto.setCheckable(True)
        self.ui_act_theme.setEnabled(False)

        # stateful actions
        self.stateful_act_auto = ScrollableAction(self.ui_act_auto)
        self.stateful_act_pinned = PinnedAction(self.ui_act_pinned, self.ui_tool_bar)
        self.stateful_act_speed_up = SpeedUpAction(self.ui_act_speed_up)
        self.stateful_act_speed_dw = SpeedDwAction(self.ui_act_speed_dw)

        # 状态栏
        # noinspection PyTypeChecker
        self.ui_status_bar = QStatusBar(self.view)
        self.ui_show_toolbar = QPushButton(I18n.text(LanguageKeys.toolbar_show))
        self.ui_show_toolbar.clicked.connect(self.view.onToolbarPinned)
        self.ui_status_bar.addWidget(self.ui_show_toolbar)
        self.ui_show_toolbar.setVisible(self.ui_tool_bar.isHidden())
        self.ui_tool_bar.visibilityChanged.connect(self.ui_show_toolbar.setHidden)
        self.ui_lab_status = QLabel('')
        self.ui_edit_url = QLineEdit('')
        self.ui_edit_url.setReadOnly(True)
        self.ui_edit_url.setStyleSheet("QLineEdit { border: none; background-color: #f0f0f0;}")
        self.ui_lab_speed = QLabel('')
        if Config.Schedules:
            self.ui_timer_button = QPushButton("定时")
            self.ui_timer_button.clicked.connect(self.view.onTimerOptions)
            self.ui_timer_button.setStyleSheet("QPushButton{min-height:18px;min-width:40px;"
                                               "font-size:12px;color:#1e588a;background:#ecf5ff;"
                                               "border:none;padding:1px 6px;border-radius:3px;}")
            self.ui_status_bar.addPermanentWidget(self.ui_timer_button)
        self.ui_status_bar.addPermanentWidget(self.ui_lab_status, 1)
        self.ui_status_bar.addPermanentWidget(self.ui_edit_url, 8)
        self.ui_status_bar.addPermanentWidget(self.ui_lab_speed, 1)

        # 系统托盘
        self.ui_tray = QSystemTrayIcon(self.view)
        self.ui_tray.setIcon(GUI.icon(ResMap.icon_app))
        self.ui_tray_menu = QMenu(self.view)
        self.addActionBy(MainTray.ActionHelp, self.ui_tray_menu)
        self.addActionBy(MainTray.ActionQuit, self.ui_tray_menu)
        self.ui_tray.setContextMenu(self.ui_tray_menu)
        self.ui_tray.setToolTip(I18n.text(LanguageKeys.app_name))
        self.ui_tray.show()

        # Webview
        self.ui_cef = BrowserView(self.view)

    def addToolbarAction(self, info):
        action = self.addActionBy(info, self.ui_tool_bar)
        self.view.addAction(action)
        self.toolbar_bindings[info.shortcut] = (action, I18n.text(info.tooltip))
        return action

    def applyShortcutMode(self):
        mode = gPreferences.get(UserKey.General.Shortcuts)
        for sequence, (action, tooltip) in self.toolbar_bindings.items():
            enabled = mode != ShortcutMode.Off and (sequence != 'F1' or mode == ShortcutMode.All)
            action.setShortcut(sequence if enabled else '')
            action.setToolTip('{}    {}'.format(tooltip, sequence) if enabled else tooltip)


class WindowView(QMainWindow):
    """应用主窗口"""

    def __init__(self):
        super(WindowView, self).__init__()

        self.timer_cef: Optional[QTimer] = None
        self.timer_reading: Optional[QTimer] = None
        self.planner = None
        self.view = _View(self, Views.Main, UserKey.General.WinRect)

        self.setupUi()
        self.setupSignals()
        if USE_CEF:
            self.setupCefTimer()
        self.setupReadingTimer()

    def setupUi(self):
        """初始化 UI"""
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StaticContents, True)
        self.setMinimumSize(640, 480)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setWindowTitle(I18n.text(LanguageKeys.app_name))
        self.setWindowIcon(GUI.icon(ResMap.icon_app))
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.view.ui_tool_bar)
        self.setStatusBar(self.view.ui_status_bar)
        self.setCentralWidget(self.view.ui_cef)
        self.view.ui_cef.resize(self.size())
        self.view.ui_cef.embedBrowser()
        self.view.ui_edit_url.setText(gPreferences.get(UserKey.Reader.LatestUrl))
        self.view.stateful_act_auto.onLoad()
        self.view.stateful_act_pinned.onLoad()
        self.refreshSpeed()

    def setupSignals(self):
        """关联信号"""
        # noinspection PyUnresolvedReferences
        self.view.ui_tray.activated.connect(self.onTrayActivated)
        gSignals.cef_load_start.connect(self.onLoadPage)
        gSignals.cef_update_state.connect(self.onLoadPage)
        gSignals.cef_load_finished.connect(self.onLoadPage)
        gSignals.shortcuts_changed.connect(self.view.applyShortcutMode)
        gSignals.reader_refresh_speed.connect(self.refreshSpeed)
        gSignals.reader_status_tip_updated.connect(self.refreshStatusTip)
        gSignals.reader_reading_finished.connect(self.onBookFinished)

    def refreshStatusTip(self, tip: str):
        """刷新状态栏提示"""
        if self.view.ui_lab_status.text() != tip:
            self.view.ui_lab_status.setText(tip)

    def onBookFinished(self):
        """全书完"""
        if self.planner and self.planner.active:
            self.planner.end_of_book()
            return
        self.view.ui_act_auto.setChecked(False)
        self.view.stateful_act_auto.onChanged()
        self.activateWindow()
        self.showNormal()
        Cmm.playBeep()
        NetHelper.httpGet(gPreferences.get(UserKey.Profile.NoticeUrl))

    def actionForShortcut(self, sequence: str):
        """Look up the active Qt action for an embedded browser key."""
        binding = self.view.toolbar_bindings.get(sequence)
        if not binding or not self.isActiveWindow() or self.isMinimized() or QApplication.activeModalWidget():
            return None
        action, _ = binding
        return action if action.isEnabled() and not action.shortcut().isEmpty() else None

    def refreshSpeed(self):
        """刷新状态栏阅读速度"""
        speed = (self.view.ui_cef.speed() if self.planner and self.planner.active
                 else gPreferences.get(UserKey.Reader.Speed))
        self.view.ui_lab_speed.setText(I18n.text(LanguageKeys.tips_speed).format(speed))

    def nativeEvent(self, event_type, message):
        if USE_CEF and hasattr(self, 'view') and self.view.ui_cef.consumeF10Menu(message):
            return True, 0
        return super().nativeEvent(event_type, message)

    def onLoadPage(self):
        """更新页面网址"""
        self.view.ui_edit_url.setText(self.view.ui_cef.url())

    def setupCefTimer(self):
        """启动 CEF 更新定时器"""
        self.timer_cef = QTimer()
        # noinspection PyUnresolvedReferences
        self.timer_cef.timeout.connect(self.onRunCef)
        self.timer_cef.start(CefModel.MS_CEF)

    def setupReadingTimer(self):
        """启动阅读器更新定时器"""
        self.timer_reading = QTimer()
        # noinspection PyUnresolvedReferences
        self.timer_reading.timeout.connect(self.onAutoReading)
        self.timer_reading.start(CefModel.MS_AUTO)

    def onRunCef(self):
        """CEF 更新"""
        self.view.ui_cef.runLoop()

    def stopCef(self):
        """停止 CEF 更新"""
        self.timer_reading.stop()
        if self.timer_cef is not None:
            self.timer_cef.stop()
        self.view.ui_cef.quit()

    def onAutoReading(self):
        """阅读器更新"""
        self.view.ui_cef.doScroll()

    def closeEvent(self, event):
        """关闭事件：停止定时器、关闭 CEF、保存数据"""
        if self.planner:
            self.planner.close()
        self.stopCef()
        self.view.closeEvent(event)
        super(WindowView, self).closeEvent(event)

    def resizeEvent(self, event):
        """视图尺寸变化事件"""
        self.view.resizeEvent(event)
        super(WindowView, self).resizeEvent(event)

    def onTrayActivated(self, reason: QSystemTrayIcon.ActivationReason):
        """系统托盘图标触发事件"""
        if reason in (QSystemTrayIcon.ActivationReason.DoubleClick,
                      QSystemTrayIcon.ActivationReason.MiddleClick,
                      QSystemTrayIcon.ActivationReason.Trigger):
            if self.planner:
                self.planner.restore()
                return
            self.activateWindow()
            if self.isFullScreen():
                self.showFullScreen()
            else:
                if self.isMaximized():
                    self.showMaximized()
                else:
                    self.showNormal()

    def onToolbarQuit(self):
        """退出阅读"""
        self.close()
        QApplication.exit()

    def onToolbarBackHome(self):
        """回到首页"""
        self.view.ui_cef.doBackHome()

    def onToolbarReload(self):
        """重新加载"""
        self.view.ui_cef.doReload()

    def onToolbarExport(self):
        """导出笔记"""
        self.view.ui_cef.doExport()

    def onToolbarTheme(self):
        """切换主题"""
        self.view.ui_cef.doTheme()

    def onToolbarSetAuto(self):
        """切换自动阅读"""
        if self.planner and self.planner.active:
            self.planner.pause(not self.view.ui_act_auto.isChecked())
            return
        self.view.stateful_act_auto.onChanged()
        self.view.ui_cef.doAuto()
        if not self.view.ui_act_auto.isChecked():
            self.refreshStatusTip("")

    def onToolbarFullscreen(self):
        """切换全屏"""
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def onToolbarSpeedUp(self):
        """提高速度"""
        if self.planner and self.planner.active:
            self.planner.speed_step(1)
            return
        self.view.stateful_act_speed_up.onChanged()
        self.view.ui_cef.doSpeed()
        self.refreshSpeed()

    def onToolbarSpeedDown(self):
        """降低速度"""
        if self.planner and self.planner.active:
            self.planner.speed_step(-1)
            return
        self.view.stateful_act_speed_dw.onChanged()
        self.view.ui_cef.doSpeed()
        self.refreshSpeed()

    def onToolbarPinned(self):
        """收起工具栏"""
        self.view.stateful_act_pinned.onChanged()

    @staticmethod
    def onToolbarSponsor():
        """打开赞助视图"""
        exec_qt(SponsorView())

    @staticmethod
    def onToolbarHelp():
        """打开帮助视图"""
        exec_qt(NoticeView(Views.Help,
                   UserKey.Help.WinRect,
                   I18n.text(LanguageKeys.toolbar_help),
                   Cmm.readFile(ResMap.html_help),
                   ContentFillType.Html
                   ))

    @staticmethod
    def onToolbarAbout():
        """打开关于视图"""
        content = Cmm.readFile(ResMap.html_about)
        if not USE_CEF:
            from ui.view.WebReader import engine_versions
            versions = engine_versions()
            if USE_WEBVIEW2:
                arch = "ARM64" if ARM_EDGE else "x86"
                detail = f"<p>Microsoft Edge WebView2 · {arch}<br>运行时 " + versions["webview2"] + "</p>"
            else:
                detail = ("<p>Qt WebEngine {webengine}<br>Chromium {chromium}"
                          "<br>Chromium安全补丁版本 {chromium_security}</p>").format(**versions)
            content = content.replace("</body>", detail + "</body>")
        exec_qt(NoticeView(Views.About,
                   UserKey.About.WinRect,
                   I18n.text(LanguageKeys.toolbar_about),
                   content,
                   ContentFillType.Html
                   ))

    def onTimerOptions(self):
        if self.planner:
            self.planner.settings()

    @staticmethod
    def onToolbarProfile():
        """打开选项视图"""
        exec_qt(OptionsView())
