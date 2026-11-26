# WxReader CatalogFix

微信读书桌面阅读器，保留自动阅读和长目录快捷操作。这个版本基于 [DoooReyn/WxReader v2.0.2](https://github.com/DoooReyn/WxReader)，改进了长目录的滚动、排序和章节跳转，也修复了反复选中文字和播放提示音时的对象累积。

**[下载多平台预览版](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/tag/v2.0.2-catalogfix.2)** · [之前的 Windows x64 稳定版](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/tag/v2.0.2-catalogfix.1)

| 系统 | 选哪个文件 | 打开方法 |
| --- | --- | --- |
| Windows | 64 位选 `Windows-x64.zip`；32 位选 `Windows-x86.zip` | 完整解压后双击 `WxReader.exe` |
| macOS 13+ | Intel 和 Apple 芯片使用同一个 `macOS-Intel-and-AppleSilicon.app.zip` | 完整解压得到 `WxReader.app` |
| Linux | Intel、AMD 64 位选 `Linux-x86_64-offline.tar.gz`，ARM64 选 `Linux-arm64-offline.tar.gz` | 解压后运行根目录的 `./WxReader` |
| Debian 13 | 想使用系统 Qt 可选较小的 `wxreader-catalogfix-system_2.0.2.2_all.deb` | 用 `sudo apt install ./wxreader-catalogfix-system_2.0.2.2_all.deb` 安装 |

Windows 两种便携包都从实际 ZIP 解压并运行过。macOS/Linux 离线包检查了内置解释器、Qt 浏览器组件的架构及归档完整性。在对应系统上的运行验证单独记在 Release 中。macOS 离线应用没有 Apple Developer ID 签名或公证。[离线包与系统要求](docs/离线包.md) · [原生构建说明](docs/桌面构建.md)

## 快速开始

1. 从 Releases 选对应系统和处理器的包启动应用。如果正在使用同一台电脑上的旧版，先退出旧版。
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

Windows x64 的原版 CEF 环境使用 Python 3.7.9 和 PySide6 6.4.3。Windows x86 在 32 位 Python 3.7.9 环境中安装 `requirements/windows-x86.txt`。以下是 x64 示例。

```powershell
py -3.7 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "PySide6==6.4.3" "cefpython3==66.0"
.\.venv\Scripts\python.exe app\Application.py
```

macOS 或 Linux 可用目标 CPU 的 Python 3.12 建虚拟环境，安装 `requirements/desktop-webengine.txt` 后运行 `python app/Application.py`。GitHub Release 中的 Python wheel 同样依赖相应平台的 PySide6。

[Windows 打包说明](scripts/package/CatalogFix.md) · [macOS/Linux 打包说明](docs/桌面构建.md) · [性能测试记录](benchmarks/README.md)

## 致谢与许可

感谢 **DoooReyn** 开发原版 WxReader。本仓库保留上游版权和许可声明，各第三方组件沿用各自许可。[原始仓库](https://github.com/DoooReyn/WxReader) · [许可说明](LICENSE.md)
