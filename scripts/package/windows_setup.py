"""Create a per-user Windows installer from a tested portable archive using NSIS."""
import argparse
from pathlib import Path
import json
import shutil
import tempfile
import zipfile

from native_desktop import command, PRODUCT, VERSION, ROOT, sha


def build(arch, folder, out):
    stem = PRODUCT+"-Windows-"+arch
    bundle=folder/(stem+".zip")
    tests=json.loads((folder/("verification-windows-"+arch+".json")).read_text(encoding="utf8"))
    if (tests["arch"]!=arch or tests["assets"][bundle.name]["sha256"]!=sha(bundle) or
            not tests["timer"]["ok"] or not tests["plan"]["ok"] or not tests["smoke"]["ok"]):
        raise RuntimeError("The input is not a matching verified portable distribution.")
    out.mkdir(parents=True, exist_ok=True)
    setup=out/(stem+"-Setup.exe")
    with tempfile.TemporaryDirectory(prefix="wxr-nsis-") as name:
        tmp=Path(name)
        with zipfile.ZipFile(bundle) as archive:
            for item in archive.namelist():
                if (not item.startswith("WxReader-CatalogFix/") or ".." in item.split("/")
                        or any(ch in item for ch in ('\\','"',"$",":","\r","\n"))):
                    raise ValueError("Unexpected file in archive")
            archive.extractall(tmp)
        src=tmp/"payload"
        (tmp/"WxReader-CatalogFix").rename(src)
        paths=sorted((p.relative_to(src) for p in src.rglob("*")),key=lambda p:(-len(p.parts),str(p)))
        removals=[]
        for p in paths:
            token = "RMDir" if (src/p).is_dir() else "Delete"
            removals.append(token+' "$INSTDIR\\'+str(p).replace("/","\\")+'"')
        (tmp/"remove-files.nsh").write_text("\n".join(removals)+"\n",encoding="utf-8-sig")
        shutil.copyfile(ROOT/"resources/icon/app.ico",tmp/"reader.ico")
        source=Path(__file__).with_name("WxReaderSetup.nsi").read_text(encoding="utf8")
        script=source.replace("@VERSION@",VERSION).replace("@ARCH@",arch).replace("@OUTPUT@",setup.name)
        (tmp/"setup.nsi").write_text(script,encoding="utf-8-sig")
        command("makensis","-V2","setup.nsi",cwd=tmp)
        shutil.copyfile(tmp/setup.name,setup)
        tests["assets"][setup.name]=dict(bytes=setup.stat().st_size,sha256=sha(setup))
        tests["payload_files"]=sum(1 for p in paths if (src/p).is_file())
        (out/"installer-input.json").write_text(json.dumps(tests,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arch",choices=("x86","x64","arm64"),required=True)
    p.add_argument("--folder",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    build(args.arch,args.folder.resolve(),args.out.resolve())
