"""Package a native 32- or 64-bit Windows archive and verify the delivered launcher."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from assemble_catalogfix import assemble, pe_machine


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def publishable(runtime, arch, out):
    out.mkdir(parents=True, exist_ok=True)
    product = "WxReader-CatalogFix-2.0.2.3-Windows-" + arch
    with tempfile.TemporaryDirectory(prefix="wxreader-win-") as temporary:
        folder = Path(temporary)
        app = folder / "WxReader"
        assemble(runtime, app, arch)
        (app / "使用说明.txt").write_text(
            "WxReader CatalogFix Windows " + arch + "\n\n"
            "完整解压文件夹后运行 WxReader.exe。打开书后点「自动」开始或暂停阅读，默认也可按F10。\n"
            "默认保留F1给其他应用，可在「选项 → 阅读器快捷键」关闭或恢复快捷键。\n"
            "在长目录中点“定位开篇”，再点高亮的章节名。\n"
            "https://github.com/zhangerdong20030514/WxReader-CatalogFix\n", encoding="utf-8-sig")
        archive = out / (product + ".zip")
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for source in sorted(app.rglob("*")):
                if source.is_file() and "__pycache__" not in source.parts and source.suffix.lower() not in (".pyc", ".log"):
                    z.write(source, "WxReader-CatalogFix/" + source.relative_to(app).as_posix())
        checked = folder / "extracted"
        with zipfile.ZipFile(archive) as z:
            if z.testzip() is not None:
                raise RuntimeError("Archive failed CRC validation")
            z.extractall(checked)
        packaged = checked / "WxReader-CatalogFix"
        if pe_machine(packaged / "WxReader.exe") != {"x86": 0x14c, "x64": 0x8664}[arch]:
            raise RuntimeError("Extracted launcher has the wrong PE machine type")
        smoke_report = folder / "smoke.json"
        env = dict(os.environ, WXREADER_SMOKE_REPORT=str(smoke_report))
        subprocess.run([str(packaged / "WxReader.exe"), "--smoke-test"], env=env, check=True, timeout=100)
        report = json.loads(smoke_report.read_text(encoding="utf8"))
        if not (report["ok"] and 0 < report["before_load"] < 35 and
                report["pointer_bits"] == {"x86":32, "x64":64}[arch] and report["backend"] == "CEF"):
            raise RuntimeError("Extracted build failed its early catalogue or runtime check")
        data = {"platform":"Windows", "arch":arch, "smoke":report,
                "assets":{archive.name:{"sha256":sha(archive), "bytes":archive.stat().st_size}}}
        (out / ("verification-windows-" + arch + ".json")).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        print(json.dumps(data, ensure_ascii=True))


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--runtime", type=Path, required=True)
    arg.add_argument("--arch", choices=("x86", "x64"), required=True)
    arg.add_argument("--out", type=Path, required=True)
    args = arg.parse_args()
    publishable(args.runtime.resolve(), args.arch, args.out.resolve())
