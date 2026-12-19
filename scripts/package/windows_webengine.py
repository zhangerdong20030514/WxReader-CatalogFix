"""Build the Windows x64 portable distribution using the Qt WebEngine backend."""
import argparse
from importlib import metadata
from pathlib import Path
import shutil
import sys
import tempfile

from assemble_catalogfix import pe_machine
from native_desktop import ROOT, VERSION, command


NAME = "WxReader"


def add_notices(target):
    shutil.copytree(ROOT / "licenses", target)
    shutil.copy2(ROOT / "LICENSE.md", target / "PROJECT-LICENSE.md")
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", target / "PYTHON-LICENSE.txt")
    for package in ("PySide6", "PySide6-Essentials", "PySide6-Addons", "PySide6-WebEngine",
                    "PySide6-Pdf", "shiboken6", "PyInstaller"):
        dist = metadata.distribution(package)
        for item in dist.files or ():
            if not item.parts[0].endswith(".dist-info"):
                continue
            if item.name != "METADATA" and not {"license", "licenses"} & {
                part.lower().split(".")[0] for part in item.parts[1:]
            }:
                continue
            source = Path(dist.locate_file(item))
            if source.is_file():
                dest = target / package / Path(*item.parts[1:])
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, dest)


def version_file(work):
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
    )

    number = tuple(int(n) for n in VERSION.split("."))
    number = number + (0,) * (4 - len(number))
    values = {
        "FileDescription": "WxReader CatalogFix",
        "FileVersion": VERSION,
        "OriginalFilename": NAME + ".exe",
        "ProductName": "WxReader CatalogFix",
        "ProductVersion": VERSION,
    }
    strings = [StringStruct(key, value) for key, value in values.items()]
    version = VSVersionInfo(
        ffi=FixedFileInfo(filevers=number, prodvers=number, fileType=1),
        kids=[StringFileInfo([StringTable("040904B0", strings)]),
              VarFileInfo([VarStruct("Translation", [1033, 1200])])],
    )
    path = work / "version.txt"
    path.write_text(str(version), encoding="utf8")
    return path


def build(output, arch="x64"):
    expected = {"x64":0x8664, "arm64":0xaa64}[arch]
    if sys.platform != "win32" or pe_machine(Path(sys.executable)) != expected:
        raise SystemExit("The WebEngine builder requires a matching Windows Python.")
    output.mkdir(parents=True, exist_ok=True)
    app = output / NAME
    if app.exists():
        raise SystemExit(f"Choose an output directory without an existing {NAME} build.")

    with tempfile.TemporaryDirectory(prefix="wxr-pyi-", dir=output) as tmp:
        work = Path(tmp)
        command(
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
            "--windowed", "--name", NAME, "--log-level", "WARN",
            "--icon", ROOT / "resources/icon/app.ico", "--version-file", version_file(work),
            "--paths", ROOT / "app",
            "--workpath", work / "work", "--specpath", work, "--distpath", output,
            "--exclude-module", "cefpython3", "--exclude-module", "PySide2",
            "--exclude-module", "PyQt5", "--exclude-module", "PyQt6", "--exclude-module", "ui.view.EdgeView",
            "--hidden-import", "PySide6.QtWebChannel", "--hidden-import", "PySide6.QtWebEngineWidgets",
            ROOT / "app/windows_webengine.py",
        )
        for name in (NAME + ".exe", "Qt6WebEngineCore.dll", "QtWebEngineProcess.exe"):
            files = list(app.rglob(name))
            if len(files) != 1 or pe_machine(files[0]) != expected:
                raise RuntimeError(f"Expected one {arch} binary for {name}.")
        for name in ("qwindows.dll", "qtwebengine_resources.pak", "icudtl.dat"):
            if not any(app.rglob(name)):
                raise RuntimeError(f"Missing browser runtime file: {name}.")
        add_notices(app / "licenses")
    return app / (NAME + ".exe")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--arch", choices=("x64","arm64"), default="x64")
    args = parser.parse_args()
    print(build(args.out.resolve(), args.arch))
