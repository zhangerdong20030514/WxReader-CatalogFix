# 实验与复核

## 对象与方法

基线为项目保留的上游标签 `v2.0.2`，修复代码在本仓库主分支及发布标签中。运行环境为 Windows x64、Python 3.7.9、PySide6 6.4.3 和 cefpython3 66.0。对目录排版的测量使用原运行时，并在独立进程中与主机 Qt 对象保留测试分开进行。

| 记录 | 采样对象与单位 |
| --- | --- |
| [离线目录对照](results/catalogue-benchmark.json) | 同一份 3,338 项目录结构上的 16 次排序。中位数与 P95 均为毫秒。对照算法一次性移动全部行，然后读取布局；原生无字箭头本身执行首尾跳转。 |
| [官网滚轮对照](results/online-wheel.json) | 分别使用访客会话发送 45 次滚轮输入，记录视窗内参与排版的行数、移动距离和离屏帧间隔。 |
| [Qt 对象和框架事件](results/qt-lifetime.json) | 播放静音 WAV 后统计仍归应用所有的音效对象。对主框架和子框架分别触发受控加载事件。 |
| [80 分钟进程采样](results/memory-80min.csv) | 每分钟记录 Python 测试宿主及 CEF 子进程的专用内存和工作集，单位为 MiB。首行和末行可能与整分钟采样贴近。 |
| [主动垃圾回收对照](results/retention.json) | 独立运行 5／100／300／1,500 轮时的回收前后对象数量。该测试与 80 分钟自然运行各用独立进程。 |
| [便携版与快速关闭检查](results/functional-checks.json) | 验证真实章节选择、安装包入口和延迟动画帧时的目录清理。 |

线上核对使用正常 Qt 便携版入口及独立 CEF 访客会话。离线长测从目录末尾开始，循环执行打开目录、滚动、正倒序、定位、跳转和关闭。用同一份记录可以核对首页所报告的起点、峰值、终点与完成轮数。

## 在 Windows 上复核运行逻辑

便携版的 `--smoke-test` 还会检查首次打开目录。测试页在网页可交互时打开面板，随后生成3,338条章节，同时暂缓一个本机资源响应。`before_load`记录整页加载完成前已参与排版的行数。测试也核对稍后出现的首尾跳转箭头、倒序和原生章节选择。

先在仓库根目录检出独立对照工作树，确保运行两个版本时各自加载对应的代码。

```powershell
git worktree add --detach ../WxReader-2.0.2 v2.0.2
py -3.7 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "PySide6==6.4.3" "cefpython3==66.0"
.\.venv\Scripts\python.exe benchmarks\make_fixture.py
.\.venv\Scripts\python.exe benchmarks\qt_lifetime.py stock
.\.venv\Scripts\python.exe benchmarks\qt_lifetime.py fixed
.\.venv\Scripts\python.exe benchmarks\cef_bench.py stock
.\.venv\Scripts\python.exe benchmarks\cef_bench.py fixed
```

需要重跑 80 分钟时执行 `.\.venv\Scripts\python.exe benchmarks\cef_bench.py fixed 4800`。如对照工作树在其他位置，可用环境变量 `WXREADER_BASELINE` 指定路径。

原始测量使用当日官网公开目录的结构快照。随仓库的生成器构造等规模的独立测试目录，保留首章、锁定项和层级等回归条件，其余条目使用合成标题。这样可以复验行数上限、排序、定位、清理和监听器行为。硬件、目录结构细节、显示模式及引擎版本都会改变耗时。官网真实访问和活动奖励到账属于不同观测，本项目的实验数据只覆盖前者的界面行为及本地性能。
