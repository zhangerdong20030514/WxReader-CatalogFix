"""Windows x64 WebEngine launcher with a profile beside the unpacked app."""
import json
from pathlib import Path
import sys

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox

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
    app = QApplication([])
    QMessageBox.warning(None, "WxReader CatalogFix", message)
    return 1


def main():
    # The host architecture can be ARM64 even when this process is emulated x64.
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise SystemExit("Use a 64-bit Windows Python runtime.")
    legacy_config = Path(Cmm.appConfigAt())
    Config.AppName = "WxReader-CatalogFix"
    Config.AppTitleSuffix = " · WebEngine"
    if "--smoke-test" in sys.argv:
        return run_desktop(test_background=True)

    profile = (Path(sys.executable).resolve().parent / "profile"
               if getattr(sys, "frozen", False) else Path(Cmm.appStorageAt()))
    try:
        profile.mkdir(parents=True, exist_ok=True)
    except OSError:
        return profile_error("请把整个便携包解压到可写入的文件夹后再启动。")
    Config.StoragePath = str(profile)
    lock = QLockFile(str(profile / "WxReader.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        return profile_error("阅读器已打开，或当前文件夹的资料无法写入。")
    try:
        if not Path(Cmm.appConfigAt()).exists():
            copy_reading_preferences(legacy_config)
        return run_desktop()
    finally:
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
