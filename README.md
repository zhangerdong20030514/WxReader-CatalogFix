# WxReader CatalogFix · 微信读书自动阅读器

WxReader CatalogFix支持Windows、macOS和Linux。登录微信读书（WeRead），从书架打开一本书，点工具栏的「自动」即可按设定速度滚动正文。在上下滚动阅读模式下，遇到「下一页」会继续读本章，遇到「下一章」会自动跨章。

这个版本基于DoooReyn的WxReader v2.0.2。针对《二十四史》这类有数千个章节的长书，改进了目录滚动、正倒序切换和开篇定位，也修复了反复选中文字和播放提示音时的对象累积。[原始仓库](https://github.com/DoooReyn/WxReader)

**[下载Windows x64、macOS和Linux最新版](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/latest)** · [Windows 32位（2.0.2.3）](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.2-catalogfix.3/WxReader-CatalogFix-2.0.2.3-Windows-x86.zip) · [项目主页](https://zhangerdong20030514.github.io/WxReader-CatalogFix/) · [历史版本](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases)

2.0.2.5修复了长章节停在「下一页」和部分显示缩放下无法翻章的问题。[更新记录](CHANGELOG.md)

Windows x64、macOS和Linux原生包都内置Qt WebEngine 6.140.0（Chromium 140）。在工具栏点「关于」可查看内核版本。Windows x64便携包请解压到新的可写文件夹，首次使用时扫码登录。浏览器资料和设置保存在程序旁的 `profile` 文件夹里，分享给其他人时请使用原始ZIP。

| 系统 | 选哪个文件 | 打开方法 |
| --- | --- | --- |
| Windows x64 | 2.0.2.5 的 `Windows-x64.zip` | 完整解压后双击 `WxReader.exe` |
| Windows 32位 | 2.0.2.3 的 `Windows-x86.zip` | 完整解压后双击 `WxReader.exe` |
| Windows 11 ARM | 通过系统仿真运行Windows包 | 各版本的兼容性测试结果见对应的Release |
| macOS 14及以上 | Apple芯片选 `macOS-arm64`，Intel选 `macOS-x86_64` | 打开 `.dmg` 后将应用拖到“应用程序”，或完整解压 `.app.zip` |
| Ubuntu 24.04 / Linux | Intel、AMD 64 位选 `amd64.deb` 或 `Linux-x86_64.tar.gz`，ARM64 选 `arm64.deb` 或 `Linux-arm64.tar.gz` | 用 `sudo apt install ./文件名.deb` 安装，或解压 tar 包并运行 `./WxReader` |
| Debian 13轻量版 | `wxreader-catalogfix-system_2.0.2.5_all.deb` 使用系统提供的Qt，内核版本随发行版变化 | 用apt安装。需要内置Chromium 140时选上方对应架构的原生包 |

Windows便携包从ZIP解压后验证。macOS与Linux的8个原生包都在对应处理器上启动，验证了长目录和最小化后跨章滚动。macOS包使用临时签名，未经Apple公证。下载校验和与测试结果见对应的Release。[原生构建说明](docs/桌面构建.md) · [原生构建记录](https://github.com/zhangerdong20030514/WxReader-CatalogFix/actions/workflows/desktop-packages.yml) · [附加兼容性检查](https://github.com/zhangerdong20030514/WxReader-CatalogFix/actions/workflows/desktop-compatibility.yml)

## 快速开始

1. 从 Releases 选对应系统和处理器的包启动应用。如果正在使用同一台电脑上的旧版，先退出旧版。
2. 登录微信读书，从书架打开一本书，点「自动」开始或暂停阅读，用「加速」和「减速」调整滚动速度。默认也可以按 `F10` 开始或暂停。
3. 需要用电脑做别的事时，直接最小化阅读器就行。读完整本书时，阅读器会提示并尝试显示主窗口。

「选项 → 阅读器快捷键」提供三种模式。默认保留F1给Snipaste等工具，也可全部关闭或恢复原版的全部按键。帮助可从工具栏打开。工具栏收起后，点窗口底部的「显示工具栏」即可找回。

**长书推荐**　想挂机自动阅读，可以选一本篇幅长的书，省去经常换书的麻烦。推荐尹小林校注的《二十四史：完本精校大全集》，从《史记》一路读到《明史》。[在微信读书打开《二十四史》](https://weread.qq.com/web/reader/1d4328e072a6d3131d4e066)

### 用“微信阅读自动阅读”工具刷时长，需要让窗口一直显示在前台吗？

可以最小化窗口，电脑保持唤醒即可。退出阅读器或让电脑休眠会中断自动阅读。实际计入的阅读时长，请在手机微信读书App里用同一账号查看。

## 长目录怎么用

正文仍在加载时也可以点目录。网站的章节分批出现后，达到300项的目录会显示「定位开篇」等快捷按钮，滚动时只排版屏幕附近的章节。小目录沿用网站的布局。

- **定位开篇**　想从头再读，点它，再点高亮的章节名。《二十四史》会定位到「卷一·五帝本纪第一」。
- **切为倒序／切为正序**　切换章节排列顺序。原有的小箭头可以直接跳到目录开头或末尾。
- **当前章／原目录**　分别用于找回正在读的位置、恢复原来的目录布局。

![《二十四史》目录中高亮的开篇章节及快捷按钮](docs/images/catalog.png)

## 从源码运行

Windows x64版使用64位Python 3.12。可按以下步骤启动WebEngine版。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/windows-webengine.txt
.\.venv\Scripts\python.exe app\windows_webengine.py
```

Windows x86在32位Python 3.7.9环境中安装 `requirements/windows-x86.txt`。macOS或Linux使用目标CPU的Python 3.12创建虚拟环境，安装 `requirements/desktop-webengine.txt`。这些环境使用 `python app/Application.py` 启动。

[Windows 打包说明](scripts/package/CatalogFix.md) · [macOS/Linux 打包说明](docs/桌面构建.md) · [性能测试记录](benchmarks/README.md)

## 致谢与许可

感谢 **DoooReyn** 开发原版 WxReader。本仓库保留上游版权和许可声明，各第三方组件沿用各自许可。[原始仓库](https://github.com/DoooReyn/WxReader) · [许可说明](LICENSE.md)
