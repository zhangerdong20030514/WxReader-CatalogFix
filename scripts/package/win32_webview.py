"""Build a true 32-bit Windows launcher/Qt UI with Microsoft's Evergreen WebView2 runtime."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
import zipfile

from assemble_catalogfix import ROOT, pe_machine


def sha256(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def inputs(cache, only=None):
    lock = json.loads(Path(__file__).with_name("win32-inputs.json").read_text(encoding="utf8"))
    cache.mkdir(parents=True, exist_ok=True)

    def download(name):
        record = lock[name]
        target = cache / record["filename"]
        if target.is_file() and sha256(target) == record["sha256"]:
            return name, target
        for attempt in range(4):
            try:
                with urllib.request.urlopen(record["url"], timeout=120) as response, target.open("wb") as dst:
                    shutil.copyfileobj(response, dst)
                if sha256(target) != record["sha256"]:
                    raise ValueError("Mismatched SHA-256 for " + name)
                return name, target
            except (OSError, ValueError):
                if attempt == 3:
                    raise
                time.sleep(attempt + 1)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(download, only or lock))


def keep(name, path):
    # Only the native UI uses Qt5. Exclude Qt5 WebEngine and the old CEF runtime.
    if name not in ("PySide2", "shiboken2") or ".dist-info/" in path:
        return True
    if name == "shiboken2":
        return path.endswith((".pyd", ".dll", ".py"))
    base = path.split("/")[-1].lower()
    if path.startswith(("PySide2/plugins/platforms/", "PySide2/plugins/imageformats/",
                        "PySide2/plugins/iconengines/", "PySide2/support/")):
        return True
    modules = ("Core", "Gui", "Network", "Widgets", "Svg")
    return (path == "PySide2/__init__.py" or base.startswith(("msvcp", "vcruntime", "concrt"))
            or base in ("qt5qml.dll","pyside2.abi3.dll") or
            any(base in ("qt"+m.lower()+".pyd","qt5"+m.lower()+".dll") for m in modules))


def build_x86(output, cache):
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Use an empty distribution folder.")
    files = inputs(cache)
    runtime = output / "runtime"
    libs = runtime / "Lib" / "site-packages"
    with zipfile.ZipFile(files.pop("python")) as py:
        py.extractall(runtime)
    (runtime/"python310._pth").write_text(
        "python310.zip\n.\nLib\\site-packages\n..\\app\nimport site\n",encoding="ascii")
    shutil.copytree(ROOT/"app",output/"app",ignore=shutil.ignore_patterns("__pycache__","*.pyc","*.log"))
    shutil.copytree(ROOT/"licenses",output/"licenses")
    shutil.copy2(ROOT/"LICENSE.md",output/"licenses/PROJECT-LICENSE.md")
    legal = output/"licenses/WebView2"
    legal.mkdir()
    with zipfile.ZipFile(files.pop("webview2")) as sdk:
        for item in ("lib/net462/Microsoft.Web.WebView2.Core.dll","runtimes/win-x86/native/WebView2Loader.dll"):
            (runtime/Path(item).name).write_bytes(sdk.read(item))
        for item in ("LICENSE.txt","NOTICE.txt"):
            (legal/item).write_bytes(sdk.read(item))
    for key, whl in files.items():
        with zipfile.ZipFile(whl) as z:
            for item in z.namelist():
                if keep(key, item):
                    z.extract(item,libs)
    csc = Path(os.environ["WINDIR"])/"Microsoft.NET/Framework/v4.0.30319/csc.exe"
    common=[str(csc),"/nologo","/optimize+","/codepage:65001","/platform:x86","/reference:System.Windows.Forms.dll"]
    folder = Path(__file__).resolve().parent
    subprocess.run(common+["/target:library","/reference:System.Drawing.dll",
                    "/reference:"+str(runtime/"Microsoft.Web.WebView2.Core.dll"),
                    "/out:"+str(runtime/"WxReader.EdgeHost.dll"),str(folder/"EdgeHost.cs")],check=True)
    subprocess.run(common+["/target:winexe","/win32icon:"+str(ROOT/"resources/icon/app.ico"),
                    "/out:"+str(output/"WxReader.exe"),str(folder/"WebView2Launcher.cs")],check=True)
    for binary in (output/"WxReader.exe",runtime/"pythonw.exe",runtime/"python310.dll",
                   libs/"PySide2/QtCore.pyd",runtime/"WxReader.EdgeHost.dll",runtime/"WebView2Loader.dll"):
        if pe_machine(binary) != 0x14c:
            raise RuntimeError("Expected x86 native binary: "+binary.name)
    return output/"WxReader.exe"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--cache",type=Path,required=True)
    args=parser.parse_args()
    print(build_x86(args.out.resolve(),args.cache.resolve()))
