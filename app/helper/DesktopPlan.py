"""Opt-in current-user startup, separate from the in-process reading clock."""
import os
from pathlib import Path, PurePosixPath
import plistlib
import subprocess
import sys
import tempfile

from conf.Config import Config

LABEL = "io.github.zhangerdong20030514.wxreader-catalogfix.reading"
UNIT = "wxreader-catalogfix-reading"
MARKER = "# WxReader CatalogFix · managed user schedule"
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def startup_tooltip():
    if sys.platform == "darwin":
        host = "macOS用户启动代理（launchd）"
    elif sys.platform == "win32":
        host = "Windows任务计划程序"
    else:
        host = "Linux用户定时器（systemd --user）"
    return "保存后使用" + host + "，取消勾选并保存即可移除。"


def launch_command():
    """Preserve the selected virtual environment and the stable installed path."""
    if Config.PortableLauncher:
        return [str(Config.PortableLauncher), "--scheduled"]
    if getattr(sys, "frozen", False):
        return [str(Path(sys.executable).absolute()), "--scheduled"]
    entry = "windows_webengine.py" if sys.platform == "win32" and Config.AppName == "WxReader-CatalogFix" else "Application.py"
    script = Path(__file__).resolve().parents[1] / entry
    exe = Path(sys.executable).absolute()
    if sys.platform == "win32" and (exe.parent / "pythonw.exe").exists():
        exe = exe.parent / "pythonw.exe"
    return [str(exe), "-B", str(script), "--scheduled"]


def slots(plan):
    for weekday in range(7):
        at, minutes = plan.slot(weekday)
        if minutes:
            hh, mm = map(int, at.split(":"))
            yield weekday, hh, mm


def mac_definition(command, plan):
    calendar = [dict(Weekday=(day+1) % 7, Hour=hh, Minute=mm) for day, hh, mm in slots(plan)]
    exe = PurePosixPath(command[0])
    if exe.parent.name == "MacOS" and exe.parent.parent.name == "Contents" and exe.parents[2].suffix == ".app":
        # Let LaunchServices own the app lifetime. Replacing the agent while
        # reading then stops only the short-lived launcher, never the reader.
        command = ["/usr/bin/open","-g","-n",str(exe.parents[2]),"--args",*command[1:]]
    return plistlib.dumps(dict(Label=LABEL, ProgramArguments=command, StartCalendarInterval=calendar,
                               LimitLoadToSessionType="Aqua", RunAtLoad=bool(plan.catch_up),
                               KeepAlive=False, ProcessType="Interactive"), sort_keys=False)


def systemd_quote(value):
    if any(ord(c) < 32 for c in value):
        raise ValueError("启动路径不能包含控制字符")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"'


def linux_definitions(command, plan):
    calendar = "".join(f"OnCalendar={DAYS[d]} *-*-* {h:02d}:{m:02d}:00\n" for d, h, m in slots(plan))
    line = " ".join(systemd_quote(value) for value in command)
    service = (f"{MARKER}\n[Unit]\nDescription=WxReader scheduled reading\n"
               "After=graphical-session.target\n[Service]\nType=exec\n"
               f"ExecStart={line}\nRestart=no\n")
    timer = (f"{MARKER}\n[Unit]\nDescription=WxReader user reading plan\n[Timer]\n"
             f"{calendar}AccuracySec=1s\nPersistent={'yes' if plan.catch_up else 'no'}\n"
             f"Unit={UNIT}.service\n[Install]\nWantedBy=timers.target\n")
    return {UNIT + ".service": service.encode(), UNIT + ".timer": timer.encode()}


def _run(*args, required=True):
    env = os.environ.copy()
    # systemctl and launchctl must resolve their system libraries, even when
    # the calling program was bundled with its own Qt and C++ runtime.
    if getattr(sys, "frozen", False):
        for key in ("LD_LIBRARY_PATH","DYLD_LIBRARY_PATH"):
            old = env.pop(key+"_ORIG",None)
            if old:
                env[key] = old
            else:
                env.pop(key,None)
    try:
        p = subprocess.run(args, capture_output=True, timeout=15, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OSError("无法连接当前用户的系统调度服务，请确认已登录图形桌面。") from exc
    if required and p.returncode:
        detail = p.stderr.decode("utf8", "replace").strip()[:200]
        raise OSError(f"{Path(args[0]).name} 未完成操作，请检查当前用户权限。{detail}")
    return p.returncode == 0


def _write(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(prefix=".wxreader-", dir=path.parent, delete=False) as file:
        tmp = Path(file.name)
        try:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        except OSError:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _apply(files, install, stop, reload, start):
    """Leave unrelated jobs alone. Restore the previous definitions on an error."""
    previous = {}
    for path in files:
        if path.is_symlink():
            raise ValueError("系统计划文件是链接，未做更改。")
        old = path.read_bytes() if path.exists() else None
        if old is not None:
            if path.suffix == ".plist":
                try:
                    owned = plistlib.loads(old).get("Label") == LABEL
                except (ValueError, AttributeError, plistlib.InvalidFileException):
                    owned = False
            else:
                owned = old.startswith((MARKER + "\n").encode())
            if not owned:
                raise ValueError("已存在同名的其他计划，未做更改。")
        previous[path] = old
    had_files = any(data is not None for data in previous.values())
    if not install and not had_files:
        return
    if had_files:
        stop()
    try:
        for path, data in files.items():
            _write(path, data if install else None)
        reload()
        if install:
            start()
    except (OSError, ValueError) as original:
        try:
            if install:
                try:
                    stop()
                except OSError:
                    pass
            for path, data in previous.items():
                _write(path, data)
            reload()
            if had_files:
                start()
        except OSError as rollback:
            raise OSError(f"计划更新失败，恢复旧计划时也遇到问题。{rollback}") from original
        raise


def configure(command, plan):
    install = plan.enabled and plan.startup
    if sys.platform == "win32":
        from helper import WindowsPlan
        return WindowsPlan.configure(command[0], plan, command[1:])
    if sys.platform == "darwin":
        if install and (command[0].startswith("/Volumes/") or "/AppTranslocation/" in command[0]):
            raise ValueError("请先将应用移入「应用程序」并从那里打开，再启用定时启动。")
        path = Path.home()/"Library"/"LaunchAgents"/(LABEL + ".plist")
        domain = f"gui/{os.getuid()}"
        service = domain + "/" + LABEL
        ctl = "/bin/launchctl"

        def stop():
            if _run(ctl, "print", service, required=False):
                _run(ctl, "bootout", service)

        _apply({path: mac_definition(command, plan)}, install, stop, lambda: None,
               lambda: _run(ctl, "bootstrap", domain, str(path)))
    elif sys.platform.startswith("linux"):
        root = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")/"systemd"/"user"
        files = {root/name: data for name, data in linux_definitions(command, plan).items()}
        timer = UNIT + ".timer"

        def ctl(*args):
            return _run("systemctl", "--user", *args)

        def stop():
            if (root/timer).exists():
                ctl("disable", "--now", timer)

        def start():
            ctl("enable", "--now", timer)
            ctl("is-active", "--quiet", timer)

        _apply(files, install, stop, lambda: ctl("daemon-reload"), start)
    else:
        raise ValueError("此平台仅支持程序内定时阅读。")


def save_plan(path, previous, plan, executable=None):
    """Persist the plan only together with its requested startup configuration."""
    plan.validate()
    command = [str(Path(executable).absolute()), "--scheduled"] if executable else launch_command()
    if (sys.platform == "win32" and previous.startup and previous.task_path and
            os.path.normcase(previous.task_path) != os.path.normcase(command[0])):
        raise ValueError("程序位置已改变。请先在原目录关闭定时启动，再移动便携目录。")
    plan.task_path = command[0] if plan.startup else ""
    plan.save(path)
    if previous.startup or plan.startup:
        try:
            configure(command, plan)
        except (OSError, ValueError):
            previous.save(path)
            raise
