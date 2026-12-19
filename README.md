# WxReader CatalogFix · 微信读书自动阅读器

WxReader CatalogFix是一款支持Windows、macOS和Linux的微信读书桌面阅读器，支持定时启动、后台阅读和自动退出。登录微信读书（WeRead），从书架打开一本书，点工具栏的「自动」即可按设定速度滚动正文。在上下滚动阅读模式下，遇到「下一页」会继续读本章，遇到「下一章」会自动跨章。

这个版本基于DoooReyn的WxReader v2.0.2。针对《二十四史》这类有数千个章节的长书，改进了目录滚动、正倒序切换和开篇定位，也修复了反复选中文字和播放提示音时的对象累积。[原始仓库](https://github.com/DoooReyn/WxReader)

**[下载2.0.3](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/tag/v2.0.3)** · [更新记录](CHANGELOG.md) · [项目主页](https://zhangerdong20030514.github.io/WxReader-CatalogFix/) · [历史版本](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases)

## 选择下载包

| 平台 | 处理器 | 安装版 | 免安装包 |
| --- | --- | --- | --- |
| Windows | Intel / AMD 64位 | [安装EXE](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-Windows-x64-Setup.exe) | [便携ZIP](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-Windows-x64.zip) |
| Windows | 32位（x86） | [安装EXE](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-Windows-x86-Setup.exe) | [便携ZIP](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-Windows-x86.zip) |
| Windows | ARM64 | [安装EXE](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-Windows-arm64-Setup.exe) | [便携ZIP](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-Windows-arm64.zip) |
| macOS 14及以上 | Apple芯片 | [PKG](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-macOS-arm64.pkg) | [DMG](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-macOS-arm64.dmg) · [应用ZIP](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-macOS-arm64.app.zip) |
| macOS 14及以上 | Intel | [PKG](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-macOS-x86_64.pkg) | [DMG](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-macOS-x86_64.dmg) · [应用ZIP](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-macOS-x86_64.app.zip) |
| Linux | Intel / AMD 64位 | [DEB](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/wxreader-catalogfix_2.0.3_amd64.deb) | [tar.gz](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-Linux-x86_64.tar.gz) |
| Linux | ARM64 | [DEB](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/wxreader-catalogfix_2.0.3_arm64.deb) | [tar.gz](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/WxReader-CatalogFix-2.0.3-Linux-arm64.tar.gz) |

[Debian 13轻量包](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/wxreader-catalogfix-system_2.0.3_all.deb) · [Python wheel](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/wxreader_catalogfix-2.0.3-py3-none-any.whl) · [SHA-256校验和](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/SHA256SUMS.txt) · [构建和测试记录](https://github.com/zhangerdong20030514/WxReader-CatalogFix/releases/download/v2.0.3/BUILD-INFO.json)

- **Windows**　大多数电脑选x64。安装版为当前用户创建开始菜单和桌面快捷方式。便携版请完整解压到新的可写目录，运行 `WxReader.exe`。32位和ARM64版使用[微软Edge WebView2运行时](https://developer.microsoft.com/microsoft-edge/webview2/)，缺少时请先安装。
- **macOS**　可用PKG安装到「应用程序」，也可以打开DMG拖入应用或解压应用ZIP。请先把应用移到固定位置再设置定时启动。应用使用临时签名，安装包未经Apple公证。
- **Linux**　原生包以Ubuntu 24.04为测试基线。可用 `sudo apt install ./文件名.deb` 安装，或解压tar.gz后运行 `./WxReader`。Debian轻量版使用系统提供的Qt。
- **浏览器内核**　Windows x64、macOS及Linux原生包内置Qt WebEngine 6.140.0（Chromium 140）。Windows x86和ARM64随系统WebView2更新。在「关于」中查看当前版本。

## 快速开始

1. 从 Releases 选对应系统和处理器的包启动应用。如果正在使用同一台电脑上的旧版，先退出旧版。
2. 登录微信读书，从书架打开一本书，点「自动」开始或暂停阅读，用「加速」和「减速」调整滚动速度。默认也可以按 `F10` 开始或暂停。
3. 需要用电脑做别的事时，直接最小化阅读器就行。手动模式下读完会提醒。定时模式可选择停止或尝试从开篇继续阅读。

「选项 → 阅读器快捷键」提供三种模式。默认保留F1给Snipaste等工具，也可全部关闭或恢复原版的全部按键。帮助可从工具栏打开。工具栏收起后，点窗口底部的「显示工具栏」即可找回。

**长书推荐**　想挂机自动阅读，可以选一本篇幅长的书，省去经常换书的麻烦。推荐尹小林校注的《二十四史：完本精校大全集》，从《史记》一路读到《明史》。[在微信读书打开《二十四史》](https://weread.qq.com/web/reader/1d4328e072a6d3131d4e066)

## 设置定时阅读

1. 在微信读书网页中切到「上下滚动阅读」，打开想读的书，点击工具栏或底部的「定时」。选「使用当前书」可保存当前阅读页。书架首页不会被误选，也可以直接选预置的《二十四史》。
2. 先点「试读1分钟」检查滚动。试读不保存计划，不计入周进度。
3. 勾选「启用定时阅读」后保存。希望退出程序后也能按时打开，再勾选「允许系统定时启动」。两个开关默认都关闭。
4. 「启动与结束」可设置托盘、速度、读完后的操作和自动退出。系统启动的程序可到点退出，手动打开的窗口会保留。没有托盘的桌面环境会改用最小化。

| 方案 | 默认安排 |
| --- | --- |
| 每周5小时 | 当地时间20:00开始。周一至周六每天55分钟，周日10分钟，合计340分钟。启用补读后，漏读时间分摊到周六，每天最多90分钟 |
| 每日固定 | 每天使用同一开始时间和时长 |
| 按星期自定义 | 每天可以单独设定开关、时间和时长 |

![定时阅读设置，默认关闭系统启动](docs/images/timer.png)

Windows使用当前用户的任务计划程序，macOS使用用户级LaunchAgent，Linux使用systemd用户定时器。请保持系统唤醒并登录图形桌面。电脑休眠时程序不会唤醒设备，未登录、断网、暂停和等待正文期间不累计有效滚动时间。周一零点重新统计。已错过的打卡日期无法补回。

**升级和卸载**　更换程序副本前，请在旧版取消「允许系统定时启动」并保存，避免多份程序重复启动。Windows安装版的本地资料位于 `%LOCALAPPDATA%\WxReader-CatalogFix\Profiles` 下对应架构的子目录，卸载时保留。便携版保存在程序旁的 `profile` 文件夹。请不要分享含登录资料的目录。macOS与Linux在移除应用前也请先关闭系统定时启动。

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

macOS或Linux使用对应CPU的Python 3.12创建虚拟环境，安装 `requirements/desktop-webengine.txt` 后运行 `python app/Application.py`。Windows x86和ARM64使用额外的WebView2组件，构建步骤见下方Windows说明。

[Windows 打包说明](scripts/package/CatalogFix.md) · [macOS/Linux 打包说明](docs/桌面构建.md) · [性能测试记录](benchmarks/README.md)

## 致谢与许可

感谢 **DoooReyn** 开发原版 WxReader。本仓库保留上游版权和许可声明，各第三方组件沿用各自许可。[原始仓库](https://github.com/DoooReyn/WxReader) · [许可说明](LICENSE.md)
