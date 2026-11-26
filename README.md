# WxReader CatalogFix

Windows 上的微信读书自动阅读器，支持最小化到任务栏后继续阅读。这个版本基于 [DoooReyn/WxReader v2.0.2](https://github.com/DoooReyn/WxReader)，主要改进了长目录的滚动、排序和章节跳转，也修复了反复选中文字和播放提示音时的内存占用问题。

**[下载 Windows 64 位便携版](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/latest)**

## 快速开始

1. 下载文件名以 `Windows-x64.zip` 结尾的压缩包，完整解压后双击 `WxReader.exe`。如果正在使用原版，先退出原版。
2. 登录微信读书，从书架打开一本书，按 `F10` 开始自动阅读，再按一次暂停。用 `+` 和 `-` 调整滚动速度。
3. 需要用电脑做别的事时，直接最小化阅读器就行。读完整本书时，阅读器会提示并尝试显示主窗口。

**长书推荐**　想挂机自动阅读，可以选一本篇幅长的书，省去经常换书的麻烦。推荐尹小林校注的《二十四史：完本精校大全集》，从《史记》一路读到《明史》。[在微信读书打开《二十四史》](https://weread.qq.com/web/reader/1d4328e072a6d3131d4e066)

## 长目录怎么用

打开目录后，达到 300 项的长目录会显示一组快捷按钮。滚动时只排版屏幕附近的章节，小目录沿用原来的布局。

- **定位开篇**　想从头再读，点它，再点高亮的章节名。《二十四史》会定位到「卷一·五帝本纪第一」。
- **切为倒序／切为正序**　切换章节排列顺序。原有的小箭头可以直接跳到目录开头或末尾。
- **当前章／原目录**　分别用于找回正在读的位置、恢复原来的目录布局。

![《二十四史》目录中高亮的开篇章节及快捷按钮](docs/images/catalog.png)

## 从源码运行

测试环境为 Windows x64、Python 3.7.9 和 PySide6 6.4.3。在仓库根目录执行以下命令即可启动。

```powershell
py -3.7 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "PySide6==6.4.3" "cefpython3==66.0"
.\.venv\Scripts\python.exe app\Application.py
```

[打包说明](scripts/package/CatalogFix.md) · [性能测试记录](benchmarks/README.md)

## 致谢与许可

感谢 **DoooReyn** 开发原版 WxReader。本仓库保留上游版权和许可声明，各第三方组件沿用各自许可。[原始仓库](https://github.com/DoooReyn/WxReader) · [许可说明](LICENSE.md)
