"""Package a native 32- or 64-bit Windows archive and verify the delivered launcher."""
import argparse
import json
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

from assemble_catalogfix import assemble, pe_machine
from native_desktop import PRODUCT, VERSION, sha


def publishable(runtime, arch, out):
    webengine = runtime is None
    if webengine and arch != "x64":
        raise ValueError("The x86 package requires a 32-bit CEF runtime.")
    out.mkdir(parents=True, exist_ok=True)
    product = PRODUCT + "-Windows-" + arch
    with tempfile.TemporaryDirectory(prefix="wxreader-win-", dir=out) as temporary:
        folder = Path(temporary)
        app = folder / "WxReader"
        if webengine:
            from windows_webengine import build
            build(folder)
        else:
            assemble(runtime, app, arch)
        profile_note = (
            "首次使用请扫码登录。登录状态、缓存和设置保存在 WxReader.exe 同目录的 profile 文件夹。\n"
            "从旧版升级时请解压到新的可写目录。分享时请使用原始 ZIP，避免带上个人资料。\n\n"
            if webengine else ""
        )
        (app / "使用说明.txt").write_text(
            f"WxReader CatalogFix {VERSION} · Windows {arch}\n\n"
            f"完整解压后运行 WxReader.exe。{profile_note}"
            "打开书后点「自动」开始或暂停阅读，默认也可按F10。\n"
            "默认保留F1给其他应用，可在「选项 → 阅读器快捷键」关闭或恢复快捷键。\n"
            "在长目录中点“定位开篇”，再点高亮的章节名。\n"
            "https://github.com/zhangerdong20030514/WxReader-CatalogFix\n", encoding="utf-8-sig")
        archive = folder / (product + ".zip")
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for source in sorted(app.rglob("*")):
                if source.is_symlink() or source.relative_to(app).parts[0].casefold() == "profile":
                    raise RuntimeError("Refusing to publish linked files or a personal reader profile")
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
        expected_backend = "QtWebEngine" if webengine else "CEF"
        if not (report["ok"] and 0 < report["before_load"] < 35 and
                report["pointer_bits"] == {"x86":32, "x64":64}[arch] and report["backend"] == expected_backend):
            raise RuntimeError("Extracted build failed its early catalogue or runtime check")
        if webengine and not (report["window_minimized"] and report["document_visibility"] == "hidden"
                              and report["background_chapter"] == 2 and report["background_second_chapter_px"] > 0):
            raise RuntimeError("Extracted WebEngine build did not advance chapters while minimized")
        data = {"platform":"Windows", "arch":arch, "smoke":report,
                "assets":{archive.name:{"sha256":sha(archive), "bytes":archive.stat().st_size}}}
        archive.replace(out / archive.name)
        (out / ("verification-windows-" + arch + ".json")).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        print(json.dumps(data, ensure_ascii=True))


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--runtime", type=Path, help="Embedded runtime for the legacy CEF build (required for x86)")
    arg.add_argument("--arch", choices=("x86", "x64"), required=True)
    arg.add_argument("--out", type=Path, required=True)
    args = arg.parse_args()
    if args.arch == "x86" and not args.runtime:
        arg.error("--arch x86 requires --runtime")
    publishable(args.runtime.resolve() if args.runtime else None, args.arch, args.out.resolve())
