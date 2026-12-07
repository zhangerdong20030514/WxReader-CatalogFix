# WxReader CatalogFix · 微信读书自动阅读器

WxReader CatalogFix支持Windows、macOS和Linux。登录微信读书（WeRead），从书架打开一本书，点工具栏的「自动」即可按设定速度滚动正文，读到章末会自动翻到下一章。

这个版本基于DoooReyn的WxReader v2.0.2。针对《二十四史》这类有数千个章节的长书，改进了目录滚动、正倒序切换和开篇定位，也修复了反复选中文字和播放提示音时的对象累积。[原始仓库](https://github.com/DoooReyn/WxReader)

**[下载桌面版](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/tag/v2.0.2-catalogfix.2)** · [之前的 Windows x64 版](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/tag/v2.0.2-catalogfix.1)

| 系统 | 选哪个文件 | 打开方法 |
| --- | --- | --- |
| Windows | 64 位选 `Windows-x64.zip`；32 位选 `Windows-x86.zip` | 完整解压后双击 `WxReader.exe` |
| Windows 11 ARM | 推荐 `Windows-x64.zip`，x86 ZIP 也通过了兼容模式验证 | 使用 Windows 的 x64／x86 仿真层 |
| macOS | Apple 芯片选 `macOS-arm64`，Intel 选 `macOS-x86_64` | 打开 `.dmg` 后将应用拖到“应用程序”，或完整解压 `.app.zip` |
| Ubuntu 24.04 / Linux | Intel、AMD 64 位选 `amd64.deb` 或 `Linux-x86_64.tar.gz`，ARM64 选 `arm64.deb` 或 `Linux-arm64.tar.gz` | 用 `sudo apt install ./文件名.deb` 安装，或解压 tar 包并运行 `./WxReader` |
| Debian 13 | 想使用发行版自带的 Qt，可选较小的 `wxreader-catalogfix-system_2.0.2.2_all.deb` | 用 apt 安装，让系统解析本机架构所需的依赖 |

Windows 两种 ZIP 已在 Windows 上解压运行。macOS 的 Intel 和 Apple Silicon 包分别在相应的 Mac 上启动，Linux x86-64 与 ARM64 的自带 Qt 版本分别在对应的 Ubuntu 运行器上启动。macOS 包使用临时签名，未做 Apple Developer ID 签名或公证。下载校验和及各附件的测试范围见 Release。[原生构建说明](docs/桌面构建.md) · [原生构建验证](https://github.com/zhangerdong20030514/WxReader-CatalogFix/actions/runs/45784831951) · [附加兼容性检查](https://github.com/zhangerdong20030514/WxReader-CatalogFix/actions/runs/45787922674)

## 快速开始

1. 从 Releases 选对应系统和处理器的包启动应用。如果正在使用同一台电脑上的旧版，先退出旧版。
2. 登录微信读书，从书架打开一本书，点「自动」开始或暂停阅读，用「加速」和「减速」调整滚动速度。默认也可以按 `F10` 开始或暂停。
3. 需要用电脑做别的事时，直接最小化阅读器就行。读完整本书时，阅读器会提示并尝试显示主窗口。

测试版在「选项 → 阅读器快捷键」提供三种模式。默认保留F1给Snipaste等工具，也可全部关闭或恢复原版的全部按键。帮助可从工具栏打开。工具栏收起后，点窗口底部的「显示工具栏」即可找回。

**长书推荐**　想挂机自动阅读，可以选一本篇幅长的书，省去经常换书的麻烦。推荐尹小林校注的《二十四史：完本精校大全集》，从《史记》一路读到《明史》。[在微信读书打开《二十四史》](https://weread.qq.com/web/reader/1d4328e072a6d3131d4e066)

### 用“微信阅读自动阅读”工具刷时长，需要让窗口一直显示在前台吗？

可以最小化窗口，电脑保持唤醒即可。退出阅读器或让电脑休眠会中断自动阅读。实际计入的阅读时长，请在手机微信读书App里用同一账号查看。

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
