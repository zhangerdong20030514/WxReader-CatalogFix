# Windows构建与安装测试

2.0.3的三个架构都使用相同的阅读、目录、定时和重读逻辑。Windows x64打包Qt WebEngine，x86和原生ARM64使用系统的[Microsoft Edge WebView2](https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution)。运行时缺失时请使用[微软官方安装程序](https://developer.microsoft.com/microsoft-edge/webview2/)。

## 便携ZIP

在Windows仓库根目录构建，以下命令使用Python 3.12作为打包工具。x64和ARM64需要对应架构的Python。每次构建使用空的输出目录。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/windows-webengine.txt
.\.venv\Scripts\python.exe scripts/package/windows_release.py --arch x64 --out dist/windows-x64
```

- **ARM64**　在Windows ARM64机器使用原生Python，依赖文件换成 `requirements/windows-arm64.txt`，并传入 `--arch arm64 --out dist/windows-arm64`。构建器检查主程序、Qt核心、WebView2加载器和随附.NET Desktop运行库的ARM64架构。微软运行库的下载链接和SHA-512见[依赖清单](dotnet-arm64.json)。
- **32位x86**　使用 `python scripts/package/windows_release.py --arch x86 --out dist/windows-x86`。构建器从[固定清单](win32-inputs.json)获取32位Python 3.10.11、PySide2界面、Python.NET及微软WebView2 SDK，核验SHA-256后用Windows自带的.NET Framework编译器构建x86启动器和适配器。此版不打包旧CEF。Windows上需有.NET Framework 4.6.2或以上版本。
- **资料位置**　便携版使用程序旁的 `profile`。安装版数据位于 `%LOCALAPPDATA%\WxReader-CatalogFix\Profiles` 的架构子目录内。不要把使用过的整个程序目录上传至Release。

## 安装EXE

[Windows工作流](../../.github/workflows/windows-bundles.yml)先构建ZIP并解压运行，再在Ubuntu上用NSIS将同一份文件打包为当前用户安装版。下面的命令需要已经生成的ZIP及同目录下的 `verification-windows-x64.json`。

```sh
python3 scripts/package/windows_setup.py --arch x64 --folder dist/windows-x64 --out dist/installer
```

安装会添加开始菜单及桌面快捷方式，可在Windows的「已安装的应用」中卸载。卸载时请先退出程序。卸载器会尝试移除本副本的系统定时启动，并保留个人资料。

安装测试只在干净的GitHub标准运行器中进行。工作流静默安装，逐文件比对安装目录和ZIP，检查注册表和快捷方式，再执行阅读、计划和定时测试。卸载后检查个人资料标记仍然存在，安装目录、快捷方式和卸载项均已移除。x86进程测试在64位Windows上运行，覆盖32位程序和适配器。具体WebView2运行时取决于测试机的安装环境。
