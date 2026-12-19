"""Build and smoke-test native macOS / Linux downloads on the target CPU."""
import argparse
import hashlib
import json
import os
import platform
import plistlib
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = "2.0.3"
PRODUCT = "WxReader-CatalogFix-" + VERSION
DEB_DEPENDS = (
    "libc6 (>= 2.39), libstdc++6, libnss3, libasound2t64 | libasound2, libglib2.0-0t64 | libglib2.0-0, "
    "libfontconfig1, libfreetype6, libdbus-1-3, libx11-6, libx11-xcb1, libxcb1, libxcb-cursor0, "
    "libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-xinerama0, "
    "libxcb-xkb1, libxkbcommon0, libxkbcommon-x11-0, libxext6, libxcomposite1, libxdamage1, "
    "libxfixes3, libxrender1, libxrandr2, libxtst6, libgbm1, libdrm2, libegl1, libgl1, libopengl0, "
    "libxcb-shape0, libxcb-dri3-0, libxcb-randr0, libxcb-sync1, libxcb-xfixes0, libxkbfile1, "
    "libopus0, libpulse0, libwebp7, libwebpmux3, libwebpdemux2, libsnappy1v5, libminizip1t64 | libminizip1, liblcms2-2"
)


def command(*args, **kw):
    return subprocess.run([str(a) for a in args], check=True, **kw)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def smoke(executable, report):
    from verify_runtime import suite
    tests = suite([executable], report.with_suffix(""))
    result = tests.pop("smoke")
    result.update(tests)
    return result


def test_mac_install(pkg, app, work, arch):
    target = Path("/Applications") / app.name
    ident = "io.github.zhangerdong20030514.wxreader-catalogfix.pkg"
    previous = subprocess.run(["pkgutil","--pkg-info",ident],capture_output=True)
    if target.exists() or target.is_symlink() or previous.returncode == 0:
        raise RuntimeError("Refusing to overwrite an existing Mac installation")
    command("sudo","-n","/usr/sbin/installer","-pkg",pkg,"-target","/")
    exe = target / "Contents/MacOS/WxReader"
    if target.is_symlink() or target.resolve() != Path("/Applications/WxReader.app") or sha(exe)!=sha(app/"Contents/MacOS/WxReader"):
        raise RuntimeError("The installed bundle does not match this build")
    command("pkgutil","--pkg-info",ident)
    command("codesign","--verify","--deep","--strict",target)
    validate_bins(target, exe, True, arch)
    result = smoke(exe,work/"mac-installed.json")
    # No removal code is shipped in the PKG. Test only on a clean disposable runner.
    command("sudo","-n","/bin/rm","-rf","/Applications/WxReader.app")
    command("sudo","-n","pkgutil","--forget",ident)
    if target.exists() or subprocess.run(["pkgutil","--pkg-info",ident],capture_output=True).returncode == 0:
        raise RuntimeError("Mac app removal failed")
    return dict(installed=True, removed=True, receipt=ident, runtime=result)


def test_linux_install(deb, source, work, arch):
    target = Path("/opt/wxreader-catalogfix")
    status = ["dpkg-query","-W","-f=${Status}","wxreader-catalogfix"]
    if target.exists() or target.is_symlink() or b"install ok installed" in subprocess.run(status,capture_output=True).stdout:
        raise RuntimeError("Refusing to replace an existing Debian package")
    command("sudo","-n","apt-get","-o","Acquire::Retries=2","install","-y","--no-install-recommends",deb)
    exe = target / "WxReader"
    if b"install ok installed" not in subprocess.check_output(status) or sha(exe)!=sha(source):
        raise RuntimeError("Wrong DEB payload")
    validate_bins(target,exe,False,arch)
    result = smoke(exe,work/"deb-installed.json")
    command("sudo","-n","dpkg","--remove","wxreader-catalogfix")
    if exe.exists() or (Path("/usr/bin/wxreader-catalogfix").is_symlink()) or b"install ok installed" in subprocess.run(status,capture_output=True).stdout:
        raise RuntimeError("Debian package removal failed")
    return dict(installed=True, removed=True, runtime=result)


def icon(work, mac):
    from PIL import Image
    with Image.open(ROOT / "resources/icon/app.ico") as original:
        image = original.convert("RGBA")
    if not mac:
        result = work / "wxreader-catalogfix.png"
        image.resize((256, 256), Image.Resampling.LANCZOS).save(result)
        return result
    iconset = work / "WxReader.iconset"
    iconset.mkdir()
    for side in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            name = "icon_{}x{}{}.png".format(side, side, "@2x" if scale == 2 else "")
            image.resize((side * scale, side * scale), Image.Resampling.LANCZOS).save(iconset / name)
    result = work / "WxReader.icns"
    command("iconutil", "-c", "icns", iconset, "-o", result)
    return result


def build(work, mac, arch):
    ico = icon(work, mac)
    policy = work / "notices"
    shutil.copytree(ROOT / "licenses", policy)
    shutil.copy2(ROOT / "LICENSE.md", policy / "PROJECT-LICENSE.md")
    import importlib.metadata as metadata
    for pkg in ("PySide6", "PySide6-Essentials", "PySide6-Addons", "PySide6-WebEngine",
                "PySide6-Pdf", "shiboken6", "pyinstaller"):
        dist = metadata.distribution(pkg)
        for item in dist.files or []:
            if ".dist-info/" not in str(item) or not (
                    "license" in str(item).lower() or item.name == "METADATA"):
                continue
            src = Path(dist.locate_file(item))
            if src.is_file():
                dst = policy / pkg / Path(*item.parts[1:])
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
            "--windowed", "--name", "WxReader", "--log-level", "WARN",
            "--workpath", work / "analysis", "--specpath", work, "--distpath", work / "dist",
            "--paths", ROOT / "app", "--add-data", str(policy) + ":licenses",
            "--exclude-module", "cefpython3", "--exclude-module", "PySide2", "--exclude-module", "ui.view.EdgeView",
            "--exclude-module", "PyQt5", "--exclude-module", "PyQt6",
            "--hidden-import", "PySide6.QtWebChannel", "--hidden-import", "PySide6.QtWebEngineWidgets"]
    if mac:
        args += ["--icon", ico, "--target-arch", arch,
                 "--osx-bundle-identifier", "io.github.zhangerdong20030514.wxreader-catalogfix"]
    command(*args, ROOT / "scripts/package/desktop_entry.py")
    return ico, work / "dist" / ("WxReader.app" if mac else "WxReader")


def elf_cpu(file):
    with file.open("rb") as f:
        header = f.read(20)
    if header[:4] != b"\x7fELF" or header[4] != 2:
        raise RuntimeError("Expected a 64-bit ELF binary: " + str(file))
    return struct.unpack_from("<H" if header[5] == 1 else ">H", header, 18)[0]


def validate_bins(bundle, main, mac, arch):
    helpers = [p for p in bundle.rglob("QtWebEngineProcess") if p.is_file()]
    libs = ([p for p in bundle.rglob("QtWebEngineCore") if p.is_file()] if mac else
            [p for p in bundle.rglob("libQt6WebEngineCore.so*") if p.is_file()])
    if not helpers or not libs:
        raise RuntimeError("The WebEngine helper or framework is missing")
    for file in (main, helpers[0], libs[0]):
        if mac:
            archs = subprocess.check_output(["lipo", "-archs", str(file)], text=True).split()
            if arch not in archs:
                raise RuntimeError("Missing Mach-O CPU in " + str(file))
        elif elf_cpu(file) != {"x86_64": 62, "arm64": 183}[arch]:
            raise RuntimeError("Unexpected ELF architecture in " + str(file))


def macos(work, bundle, out, arch, install_test):
    plist = bundle / "Contents/Info.plist"
    metadata = plistlib.loads(plist.read_bytes())
    metadata.update(CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION, LSMinimumSystemVersion="14.0")
    plist.write_bytes(plistlib.dumps(metadata))
    command("codesign", "--force", "--sign", "-", "--timestamp=none", bundle)
    command("codesign", "--verify", "--deep", "--strict", bundle)
    zipped = out / (PRODUCT + "-macOS-" + arch + ".app.zip")
    command("ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", bundle, zipped)
    image_src = work / "dmg"
    image_src.mkdir()
    command("ditto", bundle, image_src / bundle.name)
    (image_src / "Applications").symlink_to("/Applications")
    dmg = out / (PRODUCT + "-macOS-" + arch + ".dmg")
    command("hdiutil", "create", "-format", "UDZO", "-volname", "WxReader CatalogFix",
            "-srcfolder", image_src, dmg)
    command("hdiutil", "verify", "-quiet", dmg)
    mounted = work / "mounted"
    mounted.mkdir()
    command("hdiutil", "attach", "-quiet", "-nobrowse", "-readonly", "-mountpoint", mounted, dmg)
    try:
        app = mounted / "WxReader.app"
        exe = app / "Contents/MacOS/WxReader"
        validate_bins(app, exe, True, arch)
        result = smoke(exe, work / "gui-smoke.json")
    finally:
        command("hdiutil", "detach", "-quiet", mounted)
    unpacked = work / "app-zip-check"
    command("ditto", "-x", "-k", zipped, unpacked)
    unpacked_app = unpacked / bundle.name
    command("codesign", "--verify", "--deep", "--strict", unpacked_app)
    result["app_zip"] = smoke(unpacked_app / "Contents/MacOS/WxReader", work / "zip-smoke.json")
    result["app_zip_smoke"] = result["app_zip"]["ok"]
    pkg = out / (PRODUCT + "-macOS-" + arch + ".pkg")
    # Do not relocate the application to a previously mounted DMG or unzipped copy.
    root = work / "pkg-root"
    root.mkdir()
    command("ditto", bundle, root / bundle.name)
    components = work / "components.plist"
    command("pkgbuild", "--analyze", "--root", root, components)
    items = plistlib.loads(components.read_bytes())
    for item in items:
        item["BundleIsRelocatable"] = False
    components.write_bytes(plistlib.dumps(items))
    command("pkgbuild", "--root", root, "--component-plist", components,
            "--identifier", "io.github.zhangerdong20030514.wxreader-catalogfix.pkg",
            "--version", VERSION, "--install-location", "/Applications", pkg)
    if install_test:
        result["pkg"] = test_mac_install(pkg, bundle, work, arch)
    return [dmg, zipped, pkg], result


def linux(work, bundle, out, arch, ico, install_test):
    deb_arch = {"x86_64": "amd64", "arm64": "arm64"}[arch]
    archive = out / (PRODUCT + "-Linux-" + arch + ".tar.gz")
    with tarfile.open(archive, "w:gz", compresslevel=5) as tf:
        tf.add(bundle, arcname="WxReader-CatalogFix")
    debroot = work / "deb"
    program = debroot / "opt/wxreader-catalogfix"
    shutil.copytree(bundle, program, symlinks=True, copy_function=os.link)
    for folder in ("DEBIAN", "usr/bin", "usr/share/applications", "usr/share/icons/hicolor/256x256/apps",
                   "usr/share/doc/wxreader-catalogfix"):
        (debroot / folder).mkdir(parents=True, exist_ok=True)
    (debroot / "usr/bin/wxreader-catalogfix").symlink_to("/opt/wxreader-catalogfix/WxReader")
    (debroot / "usr/share/applications/wxreader-catalogfix.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=WxReader CatalogFix\nExec=/opt/wxreader-catalogfix/WxReader\n"
        "Icon=wxreader-catalogfix\nTerminal=false\nCategories=Office;Viewer;\n", encoding="utf8")
    shutil.copy2(ico, debroot / "usr/share/icons/hicolor/256x256/apps/wxreader-catalogfix.png")
    shutil.copy2(ROOT / "LICENSE.md", debroot / "usr/share/doc/wxreader-catalogfix/copyright")
    (debroot / "DEBIAN/control").write_text(
        "Package: wxreader-catalogfix\nVersion: " + VERSION + "\nArchitecture: " + deb_arch +
        "\nSection: utils\nPriority: optional\nMaintainer: WxReader CatalogFix contributors\nDepends: " +
        DEB_DEPENDS + "\nDescription: WeRead desktop reader with a virtualized chapter list\n", encoding="utf8")
    deb = out / ("wxreader-catalogfix_" + VERSION + "_" + deb_arch + ".deb")
    command("dpkg-deb", "--root-owner-group", "-Zgzip", "-z5", "--build", debroot, deb)
    if subprocess.check_output(["dpkg-deb", "-f", str(deb), "Architecture"], text=True).strip() != deb_arch:
        raise RuntimeError("Debian architecture mismatch")
    extracted = work / "installed-deb"
    command("dpkg-deb", "-x", deb, extracted)
    installed = extracted / "opt/wxreader-catalogfix"
    validate_bins(installed, installed / "WxReader", False, arch)
    if install_test:
        install = test_linux_install(deb, installed/"WxReader", work, arch)
        result = install.pop("runtime")
        result["deb"] = install
    else:
        result = smoke(installed / "WxReader", work / "gui-smoke.json")
    # Both archives contain the exact same native build. Compare the portable entry point too.
    with tarfile.open(archive) as tf, tf.extractfile("WxReader-CatalogFix/WxReader") as entry:
        if hashlib.file_digest(entry, "sha256").hexdigest() != sha(installed / "WxReader"):
            raise RuntimeError("DEB and tar launchers differ")
    unpacked = work / "tar-check"
    with tarfile.open(archive) as tf:
        tf.extractall(unpacked, filter="data")
    portable = unpacked / "WxReader-CatalogFix"
    result["tar"] = smoke(portable / "WxReader", work / "tar-smoke.json")
    result["tar_smoke"] = result["tar"]["ok"]
    return [archive, deb], result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=("x86_64","arm64"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--install-test", action="store_true",help="Exercise installer in a clean CI job")
    args = parser.parse_args()
    if args.install_test and (os.environ.get("GITHUB_ACTIONS")!="true" or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted"):
        raise SystemExit("Use a disposable GitHub-hosted runner for installation tests.")
    arch = platform.machine().lower()
    arch = {"aarch64":"arm64","amd64":"x86_64"}.get(arch, arch)
    if sys.platform not in ("darwin","linux") or arch != args.arch:
        raise SystemExit("Build this package on its target OS and CPU")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    mac = sys.platform == "darwin"
    with tempfile.TemporaryDirectory(prefix="wxreader-native-") as tmp:
        work = Path(tmp)
        ico, bundle = build(work, mac, arch)
        exe = bundle / ("Contents/MacOS/WxReader" if mac else "WxReader")
        validate_bins(bundle, exe, mac, arch)
        files, result = macos(work, bundle, out, arch, args.install_test) if mac else linux(work, bundle, out, arch, ico, args.install_test)
        report = {"platform":platform.system(), "arch":arch, "os":platform.platform(),
                  "python":platform.python_version(), "smoke":result,
                  "assets":{p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in files}}
        (out / "verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    main()
