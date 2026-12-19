# -*- coding: utf-8 -*-

"""
@File    : Config.py
@Time    : 2022/10/22 14:38
@Author  : DoooReyn<jl88744653@gmail.com>
@Desc    : 软件配置
"""


class Config:
    # 应用名称
    AppName = 'WxReader'
    AppTitleSuffix = ''
    # A portable build or offline self-test can choose its own profile.
    StoragePath = None
    CheckOrigin = None
    Schedules = False
    PortableLauncher = None
    ScheduledLaunch = False
    LaunchUrl = ""

    # 应用配置文件名称
    AppConfig = 'WxReader.json'

    # 调试模式
    DEBUG = False

    # CEF 语言配置
    LocaleAt = "locales/zh-CN.pak"

    # Windows 音效资源路径
    MediaAt = "C:/Windows/Media/{}.wav"
