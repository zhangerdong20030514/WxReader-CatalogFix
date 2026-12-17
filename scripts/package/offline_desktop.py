"""Assemble offline desktop kits using published, hash-pinned native interpreters and Qt wheels.
The build itself does not claim to have launched a foreign operating system.
"""
import argparse
from contextlib import ExitStack
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import plistlib
import posixpath
import shutil
import stat
import struct
import tarfile
import zipfile


def file_hash(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def checked_path(cache, record):
    name = record["name"]
    if Path(name).name != name:
        raise ValueError("Unexpected archive basename")
    file = cache / name
    if file.stat().st_size != record["size"] or file_hash(file) != record["sha256"]:
        raise ValueError("Input checksum mismatch: " + name)
    return file


def safe_parts(name):
    if "\\" in name or name.startswith("/") or ".." in PurePosixPath(name).parts:
        raise ValueError("Unexpected source archive path: " + name)
    return PurePosixPath(name).parts


def safe_link(container, name, target):
    dest = posixpath.normpath(posixpath.join(posixpath.dirname(name), target))
    if target.startswith("/") or not (dest == container or dest.startswith(container + "/")):
        raise ValueError("Source link leaves its package: " + name)
    return target


def architectures(head):
    if head[:4] == b"\x7fELF":
        order = "<" if head[5] == 1 else ">"
        code = struct.unpack_from(order + "H", head, 18)[0]
        return {62: {"x86_64"}, 183: {"arm64"}}.get(code, set()) if head[4] == 2 else set()
    endian = {b"\xcf\xfa\xed\xfe":"<", b"\xfe\xed\xfa\xcf":">"}
    cpu = {0x01000007:"x86_64", 0x0100000c:"arm64"}
    if head[:4] in endian:
        return {cpu.get(struct.unpack_from(endian[head[:4]] + "I", head, 4)[0], "unknown")}
    formats = {b"\xca\xfe\xba\xbe": (">",20), b"\xca\xfe\xba\xbf": (">",32),
               b"\xbe\xba\xfe\xca": ("<",20), b"\xbf\xba\xfe\xca": ("<",32)}
    if head[:4] in formats:
        order, stride = formats[head[:4]]
        n = struct.unpack_from(order + "I", head, 4)[0]
        return {cpu.get(struct.unpack_from(order + "I", head, 8 + i * stride)[0],"unknown") for i in range(n)}
    return set()


class Archive:
    def __init__(self, path, mac):
        self.mac = mac
        self.names = set()
        self.file = (zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5)
                     if mac else tarfile.open(path, "w:gz", compresslevel=4))

    def __enter__(self):
        return self

    def __exit__(self, *ignored):
        self.file.close()

    def put(self, name, body, size, mode=0o644, link=None, directory=False):
        name = name.rstrip("/")
        safe_parts(name)
        if name in self.names:
            if directory:
                return
            raise ValueError("Duplicate output member: " + name)
        self.names.add(name)
        if self.mac:
            item = zipfile.ZipInfo(name + ("/" if directory else ""), (2026,11,26,0,0,0))
            item.create_system = 3
            kind = stat.S_IFLNK if link is not None else (stat.S_IFDIR if directory else stat.S_IFREG)
            item.external_attr = ((kind | mode) << 16) | (0x10 if directory else 0)
            item.compress_type = zipfile.ZIP_STORED if directory or link is not None else zipfile.ZIP_DEFLATED
            item.file_size = size
            if link is not None or directory:
                self.file.writestr(item, link.encode() if link is not None else b"")
            else:
                with self.file.open(item, "w", force_zip64=size >= 2**31) as dest:
                    shutil.copyfileobj(body, dest, length=1024*1024)
        else:
            item = tarfile.TarInfo(name)
            item.uid = item.gid = 0
            item.uname = item.gname = "root"
            item.mode = mode
            item.type = tarfile.SYMTYPE if link is not None else (tarfile.DIRTYPE if directory else tarfile.REGTYPE)
            item.size = 0 if link is not None or directory else size
            if link is not None:
                item.linkname = link
            self.file.addfile(item, body if item.isfile() else None)

    def data(self,name,data,mode=0o644):
        if isinstance(data,str):data=data.encode("utf8")
        self.put(name,io.BytesIO(data),len(data),mode)


def put_runtime(out, native, prefix, cpu):
    found = False
    with tarfile.open(native, "r|gz") as tf:
        for item in tf:
            parts = safe_parts(item.name)
            if not parts or parts[0] != "python":
                raise ValueError("Unexpected Python distribution layout")
            name = "/".join((prefix, *parts[1:]))
            mode = item.mode & 0o777
            if item.isdir():
                out.put(name,None,0,mode,directory=True)
            elif item.issym() or item.islnk():
                target = item.linkname
                if item.islnk():
                    target_parts = safe_parts(target)
                    if not target_parts or target_parts[0] != "python":raise ValueError("Unexpected Python hard link")
                    mapped="/".join((prefix,*target_parts[1:]))
                    target=posixpath.relpath(mapped,posixpath.dirname(name))
                out.put(name,None,0,0o777,link=safe_link(prefix,name,target))
            elif item.isfile():
                with tf.extractfile(item) as src:
                    if name.endswith("/bin/python3.12"):
                        raw=src.read()
                        if cpu not in architectures(raw[:4096]):raise ValueError("Bad Python machine: "+name)
                        found=True;out.data(name,raw,mode)
                    else:
                        out.put(name,src,item.size,mode)
            else:raise ValueError("Unexpected entry type: "+item.name)
    if not found:raise ValueError("No native Python executable in "+str(native))


def wheel_path(name):
    parts = safe_parts(name)
    if not parts:return None
    if parts[0].endswith(".data"):
        if len(parts)>2 and parts[1] in ("purelib","platlib"):
            return "/".join(parts[2:])
        return None
    return "/".join(parts)


def put_site(out, wheels, prefix, required):
    selected = {}
    checked = {}
    with ExitStack() as stack:
        for file in wheels:
            wheel=stack.enter_context(zipfile.ZipFile(file))
            for member in wheel.infolist():
                if member.is_dir():continue
                dest=wheel_path(member.filename)
                if dest:
                    selected[dest]=(wheel,member)
        for rel,(wheel,member) in sorted(selected.items()):
            full=prefix+"/"+rel
            mode=member.external_attr>>16
            if stat.S_ISLNK(mode):
                target=wheel.read(member).decode("utf8")
                out.put(full,None,0,0o777,link=safe_link(prefix,full,target))
                continue
            key=None
            if rel.endswith(("/QtCore.abi3.so","/QtWebEngineWidgets.abi3.so","/QtWebEngineCore.abi3.so",
                             "/QtWebEngineProcess","/QtWebEngineCore")):
                key=rel.rsplit("/",1)[1]
            elif "/libQt6WebEngineCore.so" in rel and member.file_size>1024*1024:
                key="QtWebEngineCore"
            if key:
                with wheel.open(member) as probe:archs=architectures(probe.read(4096))
                if not required.issubset(archs):
                    raise ValueError("Bad native wheel payload: %s (%r)"%(rel,archs))
                checked[key]=sorted(archs)
            permissions=mode & 0o777
            if not permissions:permissions=0o755 if key else 0o644
            if key=="QtWebEngineProcess":permissions |= 0o111
            with wheel.open(member) as src:
                out.put(full,src,member.file_size,permissions)
    for key in ("QtCore.abi3.so","QtWebEngineWidgets.abi3.so","QtWebEngineCore.abi3.so","QtWebEngineProcess","QtWebEngineCore"):
        if key not in checked:
            raise ValueError("The wheel set lacks "+key)
    return checked


def mac_icon(repo):
    raw=(repo/"resources/icon/app.ico").read_bytes()
    for i in range(struct.unpack_from("<H",raw,4)[0]):
        pos=6+i*16
        size,index=struct.unpack_from("<II",raw,pos+8)
        data=raw[index:index+size]
        if (raw[pos] or 256)==256 and data.startswith(b"\x89PNG"):
            chunk=b"ic08"+struct.pack(">I",8+len(data))+data
            return b"icns"+struct.pack(">I",8+len(chunk))+chunk
    raise ValueError("Missing high-resolution icon")


def build(cache, manifest, app_wheel, outdir, target, repo):
    if manifest.get("qt") != "6.12.1" or manifest.get("pyside_webengine") != "6.12.1.140":
        raise ValueError("Please refresh the Qt and WebEngine wheels with fetch_desktop_components.py")
    mac=target=="macos-dual"
    if mac:
        cpu_set={"x86_64","arm64"}
        runtimes=[("x86_64","x86_64-apple-darwin"),("arm64","aarch64-apple-darwin")]
        item="WxReader-CatalogFix-2.0.2.5-macOS-Intel-and-AppleSilicon.app.zip"
        archive_root="WxReader.app"
        resources=archive_root+"/Contents/Resources"
        vendor=manifest["wheels"]["mac"]
    else:
        cpu=target.removeprefix("linux-")
        cpu_set={cpu}
        runtimes=[(cpu,("aarch64" if cpu=="arm64" else cpu)+"-unknown-linux-gnu")]
        item="WxReader-CatalogFix-2.0.2.5-Linux-"+cpu+"-offline.tar.gz"
        archive_root="WxReader-CatalogFix"
        resources=archive_root
        vendor=manifest["wheels"][target]
    outdir.mkdir(parents=True,exist_ok=True)
    final=outdir/item
    pending=outdir/(item+".part")
    inputs=[manifest["interpreters"][key] for _,key in runtimes]+vendor
    local={a["name"]:checked_path(cache,a) for a in inputs}
    source_note={"python":manifest["cpython"],"qt":manifest["qt"],"target":target,
                 "pyside_webengine":manifest["pyside_webengine"],
                 "inputs":inputs,"application_wheel_sha256":file_hash(app_wheel)}
    with Archive(pending,mac) as out:
        if mac:
            out.data(archive_root+"/Contents/Info.plist",plistlib.dumps({
                "CFBundleExecutable":"WxReader","CFBundleName":"WxReader","CFBundleDisplayName":"WxReader CatalogFix",
                "CFBundleIdentifier":"io.github.zhangerdong20030514.wxreader-catalogfix","CFBundleVersion":"2.0.2.5",
                "CFBundleShortVersionString":"2.0.2","CFBundlePackageType":"APPL",
                "CFBundleIconFile":"WxReader.icns","LSMinimumSystemVersion":"14.0","NSHighResolutionCapable":True}))
            out.data(resources+"/WxReader.icns",mac_icon(repo))
            launcher = '#!/bin/sh\nset -eu\nbase=$(CDPATH= cd -P "$(dirname "$0")/../Resources" && pwd)\ncase "$(uname -m)" in\n  arm64) cpu=arm64;;\n  x86_64) cpu=x86_64;;\n  *) echo "Unsupported macOS architecture" >&2; exit 2;;\nesac\nexec "$base/python-$cpu/bin/python3.12" -I -B "$base/launch.py" "$@"\n'
            out.data(archive_root+"/Contents/MacOS/WxReader",launcher,0o755)
        else:
            out.data(archive_root+"/WxReader",'#!/bin/sh\nset -eu\nbase=$(CDPATH= cd -P "$(dirname "$0")" && pwd)\nexec "$base/python/bin/python3.12" -I -B "$base/launch.py" "$@"\n',0o755)
        for cpu,key in runtimes:
            prefix=resources+("/python-"+cpu if mac else "/python")
            put_runtime(out,local[manifest["interpreters"][key]["name"]],prefix,cpu)
        checked=put_site(out,[local[a["name"]] for a in vendor]+[app_wheel],resources+"/site",cpu_set)
        out.data(resources+"/launch.py",'from pathlib import Path\nimport sys\nsys.path.insert(0,str(Path(__file__).resolve().parent/"site"))\nfrom wxreader_catalogfix.command import main\nraise SystemExit(main())\n')
        out.data(resources+"/runtime-sources.json",json.dumps(source_note,indent=2)+"\n")
        out.data(resources+"/LICENSE.md",(repo/"LICENSE.md").read_bytes())
        for f in (repo/"licenses").rglob("*"):
            if f.is_file():out.data(resources+"/licenses/"+f.relative_to(repo/"licenses").as_posix(),f.read_bytes())
    if mac:
        with zipfile.ZipFile(pending) as z:
            if z.testzip() is not None:raise ValueError("ZIP integrity failed")
            if not (z.getinfo("WxReader.app/Contents/MacOS/WxReader").external_attr>>16)&0o111:
                raise ValueError("Launcher is not executable")
            assert plistlib.loads(z.read("WxReader.app/Contents/Info.plist"))["CFBundleExecutable"]=="WxReader"
    else:
        seen=False
        with tarfile.open(pending,"r|gz") as t:
            for m in t:
                if m.name==archive_root+"/WxReader":seen=bool(m.mode&0o111)
        if not seen:raise ValueError("Missing executable launcher")
    pending.replace(final)
    report={"platform":"macOS" if mac else "Linux","architecture":sorted(cpu_set),"target":target,
            "validation":"archive integrity, launcher permissions and native binary headers; target OS execution not established by this cross-build",
            "qt_native_components":checked,"bytes":final.stat().st_size,"sha256":file_hash(final),"asset":item}
    (outdir/("verification-"+target+".json")).write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(json.dumps(report),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache",type=Path,required=True);ap.add_argument("--wheel",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--repo",type=Path,default=Path(__file__).resolve().parents[2])
    ap.add_argument("--target",choices=("macos-dual","linux-x86_64","linux-arm64"),required=True)
    args=ap.parse_args();build(args.cache,json.loads((args.cache/"manifest.json").read_text()),args.wheel,args.out,args.target,args.repo)
