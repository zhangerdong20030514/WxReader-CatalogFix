"""Reader actions shared by the native Windows CEF view and Qt WebEngine."""
from qt_compat import QFileDialog
from conf.Lang import LanguageKeys
from helper.Cmm import Cmm
from helper.I18n import I18n
from helper.Preferences import UserKey, gPreferences
from helper.Signals import gSignals
from ui.model.CefModel import CefModel


class ReaderCommands:
    def sendAction(self, act: int):
        """执行 JS -> Py 动作"""
        if act in CefModel.Action.values:
            if act == CefModel.Action.ScrollToEnd:
                self.doPageTurning()
            elif act == CefModel.Action.ReadingFinished:
                self.doReadingFinished()
        else:
            print(f"[未知的动作] {act}")

    def savedNotes(self, filename, content):
        """执行导出笔记"""
        title = I18n.text(LanguageKeys.tips_export_note)
        where, _ = QFileDialog.getSaveFileName(self, title, filename, filter='*.md')
        if len(where) > 0:
            Cmm.saveAs(where, content)

    def isReading(self):
        """是否在阅读页面"""
        return CefModel.isBookUrl(self.url())

    def doPageTurning(self):
        """翻页/下一章"""
        if self.isReading() and self.scrollable() and self.is_ready:
            self.executeFunction(CefModel.JsMethod.NextChapter)

    def doReadingFinished(self):
        """全书完"""
        gSignals.reader_reading_finished.emit()

    def doExport(self):
        """导出笔记"""
        if self.isReading() and self.is_ready:
            self.executeFunction(CefModel.JsMethod.ExportNotes)

    def doTheme(self):
        """切换主题"""
        if self.isReading() and self.is_ready:
            self.executeFunction(CefModel.JsMethod.ChangeTheme)

    def doAuto(self):
        """切换自动阅读"""
        self.doScroll()

    def doSpeed(self):
        """更新阅读速度"""
        self.doScroll()

    def doScroll(self):
        """执行页面滚动"""
        if self.scrollable() and self.isReading() and self.is_ready:
            self.executeFunction(CefModel.JsMethod.DoScroll, self.speed())

    @staticmethod
    def updateState(state: str):
        """更新状态"""
        gSignals.reader_status_tip_updated.emit(state)

    @staticmethod
    def scrollable():
        """是否自动阅读"""
        return gPreferences.get(UserKey.Reader.Scrollable)

    @staticmethod
    def speed():
        """当前阅读速度"""
        return gPreferences.get(UserKey.Reader.Speed)
