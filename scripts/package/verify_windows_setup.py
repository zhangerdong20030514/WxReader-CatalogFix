"""Install, verify the installed payload, and remove it on a disposable Windows runner."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import winreg
import zipfile

from native_desktop import PRODUCT, VERSION, sha
from windows_release import verify_app


def app_folder(kind):
    buf = ctypes.create_unicode_buffer(1024)
    if ctypes.windll.shell32.SHGetFolderPathW(None, kind, None, 0, buf):
        raise OSError("Cannot resolve shortcut directory")
    return Path(buf.value)


def checked(command):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    subprocess.run([str(v) for v in command], check=True, timeout=200, startupinfo=startup)


def check(arch, folder, destination):
    if os.environ.get("GITHUB_ACTIONS")!="true" or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":
        raise RuntimeError("Use a disposable Windows runner")
    stem = PRODUCT+"-Windows-"+arch
    data = json.loads((folder/"installer-input.json").read_text(encoding="utf8"))
    setup = folder/(stem+"-Setup.exe")
    archive = folder/(stem+".zip")
    for p in (setup,archive):
        expected = data["assets"][p.name]
        if p.stat().st_size!=expected["bytes"] or sha(p)!=expected["sha256"]:
            raise ValueError("Input was modified")
    local = Path(os.environ["LOCALAPPDATA"])
    installed = local/"Programs"/("WxReader-CatalogFix-"+arch)
    user = local/"WxReader-CatalogFix"/"Profiles"/arch
    key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\WxReader-CatalogFix-"+arch
    link = f"WxReader CatalogFix ({arch}).lnk"
    shortcuts = [app_folder(k)/link for k in (16,2)]
    if any(p.exists() for p in [installed, user, *shortcuts]):
        raise RuntimeError("Refusing to overwrite existing files")
    def registry():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_READ|winreg.KEY_WOW64_32KEY) as item:
                return winreg.QueryValueEx(item,"DisplayVersion")[0]
        except FileNotFoundError:
            return None
    if registry():
        raise RuntimeError("Existing installation")
    checked([setup,"/S"])
    if (registry()!=VERSION or not all(p.is_file() for p in shortcuts)
            or (installed/"installed.arch").read_text().strip()!=arch):
        raise RuntimeError("Installer did not create the expected shortcuts, marker and registry entry")
    count=0
    with zipfile.ZipFile(archive) as z:
        for item in z.namelist():
            if item.endswith("/"):
                continue
            file=installed/Path(item).relative_to("WxReader-CatalogFix")
            with z.open(item) as src:
                if hashlib.file_digest(src,"sha256").hexdigest()!=sha(file):
                    raise ValueError("Installed file differs: "+item)
            count+=1
    if count!=data["payload_files"]:
        raise ValueError("Install count mismatch")
    checked([installed/"WxReader.exe","--scheduled"])
    if user.exists() or (installed/"profile").exists():
        raise RuntimeError("Disabled plan started the application")
    tests=verify_app(installed,arch,folder/"installed-tests")
    user.mkdir(parents=True,exist_ok=True)
    marker=user/"check-preserve-user-settings.txt"
    marker.write_text("preserve",encoding="utf8")
    checked([installed/"Uninstall.exe","/S"])
    for _ in range(100):
        if not installed.exists():
            break
        time.sleep(.25)
    if installed.exists() or any(p.exists() for p in shortcuts) or registry():
        raise RuntimeError("Uninstall did not finish cleanly")
    if marker.read_text(encoding="utf8")!="preserve":
        raise RuntimeError("Uninstall changed user data")
    data["setup"]=dict(installed=True,files_matched=count,shortcuts=True,registration=True,default_off=True,
                       uninstalled=True,user_data_preserved=True,**tests)
    destination.mkdir(exist_ok=True,parents=True)
    for p in (archive,setup):
        shutil.copyfile(p,destination/p.name)
    (destination/"verification.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(arch, count, "files verified, reader, timer, installer and uninstaller passed.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch",choices=("x86","x64","arm64"),required=True)
    parser.add_argument("--folder",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    check(args.arch,args.folder.resolve(),args.out.resolve())
