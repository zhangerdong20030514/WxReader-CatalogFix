# Windows 便携包

## Windows x64 · Qt WebEngine

使用64位Python 3.12，在仓库根目录执行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/windows-webengine.txt
.\.venv\Scripts\python.exe scripts/package/windows_release.py --arch x64 --out dist/packages
```

打包入口为 `app/windows_webengine.py`。构建器从新建目录收集程序、运行库及许可，解压ZIP后通过 `WxReader.exe --smoke-test` 检查长目录和最小化后的翻章。运行报告和ZIP校验值保存在 `verification-windows-x64.json`。

普通启动时，浏览器和设置使用 `WxReader.exe` 旁的 `profile` 文件夹。首次启动只从旧版设置中读取速度、步幅和快捷键模式。

## 旧版CEF构建

传入 `--runtime` 时使用CEF启动器。它从便携目录的 `runtime/pythonw.exe` 加载 `app/Application.py`。

| 路径 | 来源 |
| --- | --- |
| `app/` | 当前发布标签的应用代码及 Qt 已编译资源 |
| `WxReader.exe` 及 `source/WxReaderLauncher.cs` | [启动器源码](WxReaderLauncher.cs)，使用 .NET Framework C# 编译器和上游 `resources/icon/app.ico` |
| `runtime/` | 对应架构的 Python 3.7.9 嵌入式发行版及 cefpython3 66.0。x64 使用 PySide6 6.4.3，x86 使用 PySide2 5.15.2.1 和同版 shiboken2。 |
| `licenses/` | WxReader 声明及相关第三方组件的许可、通知 |

可使用 [assemble_catalogfix.py](assemble_catalogfix.py) 组装便携目录。`--runtime` 指向已准备好的对应架构的嵌入式 Python 文件夹，其 `Lib/site-packages` 包含已解包的匹配 Windows wheels。组装脚本只处理本地文件。

```powershell
py -3.12 scripts/package/windows_release.py --arch x86 --runtime C:/build/python37-win32 --out dist/packages
```

替换示例中的运行时路径后执行。组装完成后，保留上游及各依赖的许可证文件；Windows Launcher 的编译步骤由脚本执行。Release 的使用说明与验证记录另外随包提供。构建所用项目及运行时可从各自官方来源核对。[Python 3.7.9](https://www.python.org/downloads/release/python-379/) · [PySide6 6.4.3](https://pypi.org/project/PySide6/6.4.3/) · [cefpython3 66.0](https://pypi.org/project/cefpython3/66.0/)
