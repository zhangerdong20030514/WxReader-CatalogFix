"""Build a separate Windows x64 preview using the project's Qt WebEngine backend."""
import argparse
from importlib import metadata
from pathlib import Path
import shutil
import sys
import tempfile

from assemble_catalogfix import pe_machine
from native_desktop import ROOT, command


NAME = "WxReader-WebEngine-Preview"


def add_notices(target):
    shutil.copytree(ROOT / "licenses", target)
    shutil.copy2(ROOT / "LICENSE.md", target / "PROJECT-LICENSE.md")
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


def build(output):
    if sys.platform != "win32" or pe_machine(Path(sys.executable)) != 0x8664:
        raise SystemExit("The preview builder requires Windows x64 Python.")
    output.mkdir(parents=True, exist_ok=True)
    app = output / NAME
    if app.exists():
        raise SystemExit(f"Choose an output directory without an existing {NAME} build.")

    with tempfile.TemporaryDirectory(prefix="wxr-pyi-", dir=output) as tmp:
        work = Path(tmp)
        command(
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
            "--windowed", "--name", NAME, "--log-level", "WARN",
            "--icon", ROOT / "resources/icon/app.ico", "--paths", ROOT / "app",
            "--workpath", work / "work", "--specpath", work, "--distpath", work / "dist",
            "--exclude-module", "cefpython3", "--exclude-module", "PySide2",
            "--exclude-module", "PyQt5", "--exclude-module", "PyQt6",
            "--hidden-import", "PySide6.QtWebChannel", "--hidden-import", "PySide6.QtWebEngineWidgets",
            ROOT / "app/windows_webengine_preview.py",
        )
        staged = work / "dist" / NAME
        for name in (NAME + ".exe", "Qt6WebEngineCore.dll", "QtWebEngineProcess.exe"):
            files = list(staged.rglob(name))
            if len(files) != 1 or pe_machine(files[0]) != 0x8664:
                raise RuntimeError(f"Expected one x64 binary for {name}.")
        for name in ("qwindows.dll", "qtwebengine_resources.pak", "icudtl.dat"):
            if not any(staged.rglob(name)):
                raise RuntimeError(f"Missing browser runtime file: {name}.")
        add_notices(staged / "licenses")
        staged.rename(app)
    return app / (NAME + ".exe")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(build(args.out.resolve()))
