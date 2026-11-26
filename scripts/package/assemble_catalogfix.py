"""Assemble a Windows desktop archive from a matching Python 3.7 embedded runtime and wheels."""
import argparse
import os
import shutil
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QT_FILES = (
    "pyside6.abi3.dll", "Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll", "Qt6Svg.dll",
    "Qt6OpenGL.dll", "Qt6Network.dll", "Qt6DBus.dll", "QtCore.pyd", "QtGui.pyd",
    "QtWidgets.pyd", "QtNetwork.pyd",
)
CEF_ROOT_FILES = (
    "__init__.py", "cef_100_percent.pak", "cef_200_percent.pak", "cef_extensions.pak",
    "cef.pak", "cefpython_py37.pyd", "chrome_elf.dll", "d3dcompiler_43.dll",
    "d3dcompiler_47.dll", "devtools_resources.pak", "icudtl.dat", "libcef.dll",
    "libEGL.dll", "libGLESv2.dll", "License", "LICENSE.txt", "msvcp100.dll",
    "msvcp140.dll", "msvcp90.dll", "natives_blob.bin", "README.txt", "snapshot_blob.bin",
    "subprocess.exe", "v8_context_snapshot.bin", "widevinecdmadapter.dll",
)
PYTHON_ROOT_FILES = (
    "_asyncio.pyd", "_bz2.pyd", "_ctypes.pyd", "_decimal.pyd", "_elementtree.pyd",
    "_hashlib.pyd", "_lzma.pyd", "_msi.pyd", "_multiprocessing.pyd", "_overlapped.pyd",
    "_queue.pyd", "_socket.pyd", "_sqlite3.pyd", "_ssl.pyd", "libcrypto-1_1.dll",
    "libssl-1_1.dll", "LICENSE.txt", "pyexpat.pyd", "python.exe", "python3.dll",
    "python37.dll", "python37.zip", "pythonw.exe", "select.pyd", "sqlite3.dll",
    "unicodedata.pyd", "vcruntime140.dll", "winsound.pyd",
)

def copy_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(src), str(dst))

def copy_tree(src, dst, excluded=()):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(str(src), str(dst),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.log", *excluded))

def pe_machine(path):
    with path.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("Missing DOS header: " + str(path))
        stream.seek(0x3c)
        offset = struct.unpack("<I", stream.read(4))[0]
        stream.seek(offset)
        if stream.read(4) != b"PE\0\0":
            raise ValueError("Missing PE header: " + str(path))
        return struct.unpack("<H", stream.read(2))[0]

def assemble(runtime, output, arch):
    if not (runtime / "python37.dll").is_file():
        raise SystemExit("--runtime must point to an embedded Python 3.7 directory")
    expected = {"x86": 0x14c, "x64": 0x8664}[arch]
    qt_name = "PySide2" if arch == "x86" else "PySide6"
    binding_name = "shiboken2" if arch == "x86" else "shiboken6"
    if pe_machine(runtime / "python.exe") != expected:
        raise SystemExit("Python architecture does not match --arch " + arch)
    if output.exists() and any(output.iterdir()):
        raise SystemExit("Choose an empty output directory for the portable release")
    site = runtime / "Lib" / "site-packages"
    package = output / "runtime" / "Lib" / "site-packages"
    for name in PYTHON_ROOT_FILES:
        copy_file(runtime / name, output / "runtime" / name)
    (output / "runtime" / "python37._pth").write_text(
        "python37.zip\n.\nLib\\site-packages\n..\\app\nimport site\n", encoding="ascii")
    copy_tree(ROOT / "app", output / "app")
    for name in ("LICENSE.ME", "LICENSE.QT"):
        copy_file(ROOT / "licenses" / name, output / "licenses" / "WxReader" / name)
    copy_tree(ROOT / "licenses/third-party/Qt", output / "licenses/Qt")

    for name in CEF_ROOT_FILES:
        copy_file(site / "cefpython3" / name, package / "cefpython3" / name)
    for folder in ("locales", "swiftshader"):
        if (site / "cefpython3" / folder).is_dir():
            copy_tree(site / "cefpython3" / folder, package / "cefpython3" / folder)

    qt = site / qt_name
    target = package / qt_name
    qt_files = QT_FILES
    if arch == "x86":
        qt_files = tuple(name.replace("Qt6", "Qt5").replace("pyside6", "pyside2") for name in QT_FILES)
        qt_files += ("Qt5Qml.dll", "Qt5Pdf.dll", "libEGL.dll", "libGLESv2.dll",
                     "d3dcompiler_47.dll", "opengl32sw.dll", "qt.conf")
    for name in qt_files:
        copy_file(qt / name, target / name)
        stub = (qt / name).with_suffix(".pyi")
        if stub.is_file():
            copy_file(stub, target / stub.name)
    for file in qt.glob("*.py"):
        copy_file(file, target / file.name)
    for folder in ("support", "plugins/iconengines", "plugins/imageformats", "plugins/styles"):
        copy_tree(qt / folder, target / folder)
    for name in ("qwindows.dll", "qoffscreen.dll"):
        copy_file(qt / "plugins/platforms" / name, target / "plugins/platforms" / name)
    for name in ("qt_zh_CN.qm", "qtbase_zh_CN.qm"):
        if (qt / "translations" / name).is_file():
            copy_file(qt / "translations" / name, target / "translations" / name)
    copy_tree(site / binding_name, package / binding_name, ("*.lib", "*.h"))
    qt_meta = (("PySide2-5.15.2.1.dist-info", "shiboken2-5.15.2.1.dist-info") if arch == "x86"
               else ("PySide6_Essentials-6.4.3.dist-info", "shiboken6-6.4.3.dist-info"))
    for folder in ("cefpython3-66.0.dist-info",) + qt_meta:
        for file in (site / folder).iterdir():
            if file.name == "METADATA" or "license" in file.name.lower():
                copy_file(file, output / "licenses" / folder / file.name)

    launcher = ROOT / "scripts/package/WxReaderLauncher.cs"
    copy_file(launcher, output / "source" / launcher.name)
    csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
    subprocess.run([str(csc), "/nologo", "/target:winexe", "/platform:" + arch, "/optimize+",
                    "/codepage:65001", "/reference:System.Windows.Forms.dll",
                    "/win32icon:" + str(ROOT / "resources/icon/app.ico"),
                    "/out:" + str(output / "WxReader.exe"), str(launcher)], check=True)
    for binary in (output / "WxReader.exe", output / "runtime/pythonw.exe",
                   package / qt_name / "QtCore.pyd", package / "cefpython3/cefpython_py37.pyd",
                   package / "cefpython3/libcef.dll", package / "cefpython3/subprocess.exe"):
        if pe_machine(binary) != expected:
            raise SystemExit("Mixed architecture in release: " + str(binary))
    print(output / "WxReader.exe")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--arch", choices=("x64", "x86"), default="x64")
    args = parser.parse_args()
    assemble(args.runtime.resolve(), args.out.resolve(), args.arch)
