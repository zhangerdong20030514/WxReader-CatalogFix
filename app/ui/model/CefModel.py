# -*- coding: utf-8 -*-

"""
@File    : CefModel.py
@Time    : 2022/9/27 17:21
@Author  : DoooReyn<jl88744653@gmail.com>
@Desc    : cef 数据
"""


class CefModel:
    # 首页
    HOME_PAGE = "https://weread.qq.com"

    # 阅读页面
    BOOK_PAGE = "https://weread.qq.com/web/reader/"

    # CEF 刷新频率
    MS_CEF = 10

    # 自动阅读刷新频率
    MS_AUTO = 85

    class Action:
        """Js -> Python 动作"""

        # 滚动至底部
        ScrollToEnd = 1

        # 全书完
        ReadingFinished = 2

        values = (ScrollToEnd, ReadingFinished,)

    class PyMethod:
        """Js to Py Binding"""
        UpdateState = 'updateState'
        SendAction = 'sendAction'
        SavedNotes = 'savedNotes'

    class JsMethod:
        """Py to Js Binding"""
        NextChapter = 'nextChapter'
        ExportNotes = 'exportNotes'
        ChangeTheme = 'changeTheme'
        DoScroll = 'doScroll'
        Alert = 'alert'

    @staticmethod
    def isBookUrl(url: str):
        """是否阅读页面"""
        return url.startswith(CefModel.BOOK_PAGE)
