# Windows x64 便携包

当前 Release 的 `WxReader.exe` 是小型 Windows 启动器。程序入口为同目录的 `app/Application.py`；`runtime/pythonw.exe` 在应用目录作为工作目录时载入它。Release 附有 ZIP 的 SHA-256 校验和。

## 发布组成

| 路径 | 来源 |
| --- | --- |
| `app/` | 当前发布标签的应用代码及 Qt 已编译资源 |
| `WxReader.exe` 及 `source/WxReaderLauncher.cs` | [启动器源码](WxReaderLauncher.cs)，使用 .NET Framework C# 编译器和上游 `resources/icon/app.ico` |
| `runtime/` | Python 3.7.9 Windows x64 嵌入式发行版，附带使用到的 Qt/PySide6 6.4.3、shiboken6 6.4.3 和 cefpython3 66.0 运行文件 |
| `licenses/` | WxReader 声明及相关第三方组件的许可、通知 |

可使用 [assemble_catalogfix.py](assemble_catalogfix.py) 查看并执行便携目录的组装。参数 `--runtime` 指向已经准备好的嵌入式 Python 文件夹，其 `Lib/site-packages` 包含对应的 Windows x64 wheel 文件。组装脚本只处理本地文件。

```powershell
py -3 scripts/package/assemble_catalogfix.py --runtime C:/build/python37 --out dist/WxReader
```

替换示例中的运行时路径后执行。组装完成后，保留上游及各依赖的许可证文件；Windows Launcher 的编译步骤由脚本执行。Release 的使用说明与验证记录另外随包提供。构建所用项目及运行时可从各自官方来源核对。[Python 3.7.9](https://www.python.org/downloads/release/python-379/) · [PySide6 6.4.3](https://pypi.org/project/PySide6/6.4.3/) · [cefpython3 66.0](https://pypi.org/project/cefpython3/66.0/)
