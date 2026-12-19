"""Windows portable launcher. Each unpacked copy owns its local profile."""
import json
import os
from pathlib import Path
import sys

from qt_compat import QApplication, QMessageBox, QtCore, USE_WEBVIEW2, ARM_EDGE

from Application import main as run_desktop
from conf.Config import Config
from helper.Cmm import Cmm
from helper.Preferences import ShortcutMode, UserKey, default_user_data


def copy_reading_preferences(source):
    try:
        settings = json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return
    if not isinstance(settings, dict):
        return
    for key, limit in ((UserKey.Reader.Speed, 100), (UserKey.Reader.Step, 10)):
        value = settings.get(key)
        if type(value) is int and 1 <= value <= limit:
            default_user_data[key] = value
    shortcuts = settings.get(UserKey.General.Shortcuts)
    if shortcuts in (ShortcutMode.ExceptF1, ShortcutMode.Off, ShortcutMode.All):
        default_user_data[UserKey.General.Shortcuts] = shortcuts


def profile_error(message):
    if "--scheduled" in sys.argv:
        return 1
    app = QApplication([])
    QMessageBox.warning(None, "WxReader CatalogFix", message)
    return 1


def profile_path(launcher):
    if not launcher:
        return Path(Cmm.appStorageAt())
    marker = launcher.parent / "installed.arch"
    if marker.is_file():
        arch = marker.read_text(encoding="ascii").strip()
        if arch in ("x86", "x64", "arm64"):
            return Path(os.environ["LOCALAPPDATA"])/Config.AppName/"Profiles"/arch
    return launcher.parent / "profile"


def remove_startup(profile):
    """The per-user uninstaller stops only its own schedule and preserves all user data."""
    from helper.DesktopPlan import save_plan
    from helper.ReadingPlan import Plan
    from dataclasses import replace
    if not profile.is_dir():
        return 0
    lock = QtCore.QLockFile(str(profile/"WxReader.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        return 3
    try:
        path = profile/"timer.json"
        plan = Plan.load(path)
        if plan.startup:
            save_plan(path, plan, replace(plan, startup=False))
        return 0
    except (OSError, ValueError, TypeError):
        return 4
    finally:
        lock.unlock()


def main():
    if sys.platform != "win32":
        raise SystemExit("Use the Windows runtime.")
    legacy_config = Path(Cmm.appConfigAt())
    Config.AppName = "WxReader-CatalogFix"
    Config.AppTitleSuffix = (" · WebView2 (ARM64)" if ARM_EDGE else
                             " · WebView2 (x86)" if USE_WEBVIEW2 else " · WebEngine")
    executable = Path(sys.executable).resolve()
    if getattr(sys, "frozen", False):
        Config.PortableLauncher = executable
    elif USE_WEBVIEW2 and executable.parent.name.lower() == "runtime":
        Config.PortableLauncher = executable.parent.parent / "WxReader.exe"
    profile = profile_path(Config.PortableLauncher)
    if "--remove-startup" in sys.argv:
        return remove_startup(profile)
    if any(flag in sys.argv for flag in ("--smoke-test", "--timer-smoke-test", "--plan-check")):
        return run_desktop(test_background=True)
    if "--scheduled" in sys.argv and not (profile / "timer.json").is_file():
        return 0
    try:
        profile.mkdir(parents=True, exist_ok=True)
    except OSError:
        return profile_error("请把整个便携包解压到可写入的文件夹后再启动。")
    Config.StoragePath = str(profile)
    if not Path(Cmm.appConfigAt()).exists():
        copy_reading_preferences(legacy_config)
    return run_desktop()


if __name__ == "__main__":
    sys.exit(main())
