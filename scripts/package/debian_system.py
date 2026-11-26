"""Build the architecture-independent Debian package using distro-provided Qt, without bundling Chromium."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import struct
import tarfile

ROOT = Path(__file__).resolve().parents[2]
VERSION = "2.0.2.2"
PACKAGE = "wxreader-catalogfix-system"


def png_icon():
    blob = (ROOT / "resources/icon/app.ico").read_bytes()
    count = struct.unpack_from("<H", blob, 4)[0]
    images = []
    for i in range(count):
        pos = 6 + 16 * i
        length, offset = struct.unpack_from("<II", blob, pos + 8)
        data = blob[offset:offset + length]
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            images.append((blob[pos] or 256, data))
    if not images:
        raise ValueError("The desktop icon has no embedded PNG")
    return max(images, key=lambda entry: entry[0])[1]


def compressed_tar(files):
    stream = io.BytesIO()
    with gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w|", format=tarfile.GNU_FORMAT) as archive:
            # dpkg creates directories from the archive's directory entries.
            # In particular, a slim Debian root may not yet have our doc folder.
            parents = {"."}
            for name, _, _ in files:
                parents.update(path.as_posix() for path in Path(name).parents)
            for parent in sorted(parents, key=lambda value: (value.count("/"), value)):
                directory = tarfile.TarInfo("./" if parent == "." else "./" + parent)
                directory.type = tarfile.DIRTYPE
                directory.mode = 0o755
                directory.uname = directory.gname = "root"
                archive.addfile(directory)
            for name, data, mode in sorted(files):
                info = tarfile.TarInfo("./" + name)
                info.size = len(data)
                info.mode = mode
                info.uname = info.gname = "root"
                archive.addfile(info, io.BytesIO(data))
    return stream.getvalue()


def ar_member(out, name, data):
    header = "%-16s%-12d%-6d%-6d%-8s%-10d" % (name + "/", 0, 0, 0, "100644", len(data))
    out.write(header.encode("ascii") + b"\x60\n")
    out.write(data)
    if len(data) % 2:
        out.write(b"\n")


def build(output):
    base = "usr/share/" + PACKAGE
    files = [(base + "/app/" + f.relative_to(ROOT / "app").as_posix(), f.read_bytes(), 0o644)
             for f in (ROOT / "app").rglob("*.py") if "__pycache__" not in f.parts]
    launcher = "#!/bin/sh\nexec /usr/bin/python3 -B -s /" + base + "/app/Application.py \"$@\"\n"
    desktop = ("[Desktop Entry]\nType=Application\nName=WxReader CatalogFix\n"
               "Exec=wxreader-catalogfix-system\nIcon=wxreader-catalogfix-system\n"
               "Terminal=false\nCategories=Office;Viewer;\n")
    files += [
        ("usr/bin/" + PACKAGE, launcher.encode(), 0o755),
        ("usr/share/applications/" + PACKAGE + ".desktop", desktop.encode(), 0o644),
        ("usr/share/icons/hicolor/256x256/apps/" + PACKAGE + ".png", png_icon(), 0o644),
        ("usr/share/doc/" + PACKAGE + "/copyright", (ROOT / "licenses/LICENSE.ME").read_bytes(), 0o644),
        ("usr/share/doc/" + PACKAGE + "/license-notes.md", (ROOT / "LICENSE.md").read_bytes(), 0o644),
    ]
    control = ("Package: " + PACKAGE + "\nVersion: " + VERSION + "\nArchitecture: all\n"
               "Section: utils\nPriority: optional\nMaintainer: WxReader CatalogFix contributors\n"
               "Depends: python3 (>= 3.10), python3-pyside6.qtwidgets (>= 6.4), "
               "python3-pyside6.qtwebenginewidgets (>= 6.4), python3-pyside6.qtwebchannel (>= 6.4)\n"
               "Homepage: https://github.com/zhangerdong20030514/WxReader-CatalogFix\n"
               "Description: WeRead desktop client using the distribution Qt WebEngine\n")
    sums = "".join(hashlib.md5(data).hexdigest() + "  " + name + "\n" for name, data, _ in sorted(files))
    output.mkdir(parents=True, exist_ok=True)
    deb = output / (PACKAGE + "_" + VERSION + "_all.deb")
    with deb.open("wb") as archive:
        archive.write(b"!<arch>\n")
        ar_member(archive, "debian-binary", b"2.0\n")
        ar_member(archive, "control.tar.gz", compressed_tar([("control", control.encode(), 0o644),
                                                             ("md5sums", sums.encode(), 0o644)]))
        ar_member(archive, "data.tar.gz", compressed_tar(files))
    return deb


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    print(build(p.parse_args().out))
