"""Build and verify a Windows portable archive for a single target architecture."""
import argparse
import json
import platform
from pathlib import Path
import sys
import tempfile
import zipfile

from assemble_catalogfix import pe_machine
from native_desktop import PRODUCT, VERSION, sha
from verify_runtime import suite


MACHINES = {"x86":0x14c, "x64":0x8664, "arm64":0xaa64}


def verify_app(app, arch, work):
    if pe_machine(app/"WxReader.exe") != MACHINES[arch]:
        raise RuntimeError("Wrong Windows launcher architecture.")
    if arch == "x86":
        if any(pe_machine(app/name) != 0x14c for name in (
                "runtime/pythonw.exe", "runtime/WxReader.EdgeHost.dll", "runtime/WebView2Loader.dll")):
            raise RuntimeError("The Win32 WebView2 adapter must be x86.")
        return suite([app/"WxReader.exe"], work, 32, "WebView2")
    if arch == "arm64":
        for module in ("WebView2Loader.dll","dotnet/dotnet.exe"):
            if pe_machine(app/"_internal"/"WxEdge"/module)!=0xaa64:
                raise RuntimeError("Unexpected ARM runtime")
        return suite([app/"WxReader.exe"], work, 64, "WebView2")
    for name in ("Qt6WebEngineCore.dll","QtWebEngineProcess.exe"):
        binary, = app.rglob(name)
        if pe_machine(binary) != MACHINES[arch]:
            raise RuntimeError("Wrong Qt browser architecture.")
    return suite([app/"WxReader.exe"], work)


def build(arch, temp, cache):
    if arch=="x86":
        from win32_webview import build_x86
        return build_x86(temp/"WxReader", cache).parent
    from windows_webengine import build as webengine
    return webengine(temp, arch).parent


def package(arch, output, cache, existing=None):
    output.mkdir(parents=True, exist_ok=True)
    name = f"{PRODUCT}-Windows-{arch}.zip"
    if (output/name).exists():
        raise FileExistsError(output/name)
    with tempfile.TemporaryDirectory(prefix="wxr-win-",ignore_cleanup_errors=True) as td:
        tmp = Path(td)
        app = existing or build(arch, tmp, cache)
        if (app/"profile").exists() or (app/"installed.arch").exists():
            raise ValueError("Only a fresh portable distribution can be packaged.")
        engine = ("32位版使用系统的Microsoft Edge WebView2运行时和.NET Framework 4.6.2或以上版本。\n"
                  "如缺少运行时，请从 https://developer.microsoft.com/microsoft-edge/webview2/ 安装。\n"
                  if arch=="x86" else "内置Qt WebEngine 6.140.0，基于Chromium 140。\n")
        if arch=="arm64":
            engine="原生Windows ARM64版使用Microsoft Edge WebView2运行时，内置.NET Desktop运行库。\n"
        guide = (f"WxReader CatalogFix {VERSION} · Windows {arch}\n\n"+engine+
                 "便携版请完整解压到新的可写文件夹再运行 WxReader.exe。首次使用请扫码登录。\n"
                 "便携版的资料位于程序旁的 profile 目录，安装版位于 %LOCALAPPDATA%\\WxReader-CatalogFix\\Profiles。\n"
                 "请勿分享含个人资料的目录。升级、移动或删除便携目录前，请先在旧版里取消系统定时启动并保存。\n\n"
                 "选择上下滚动阅读模式。打开书籍，点「自动」或按F10开始，支持同一章的下一页及跨章。\n"
                 "点击「定时」→「使用当前书」或选择《二十四史》。点「试读1分钟」可先测试，不会改变计划。\n"
                 "勾选「启用定时阅读」后按本机时间运行，另勾选「允许系统定时启动」才会注册Windows计划任务。\n"
                 "请保持系统已登录且电脑唤醒。手动打开的窗口到点只停读，系统启动的窗口可自动退出。\n"
                 "微信读书实际记录以官方客户端为准。F1默认留给其他程序，可在「选项」中调整快捷键。\n")
        archive = tmp/name
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as z:
            z.writestr("WxReader-CatalogFix/使用说明.txt",guide.encode("utf-8-sig"))
            allowed = {"WxReader.exe","licenses","_internal","runtime","app"}
            for file in sorted(app.rglob("*")):
                rel = file.relative_to(app)
                if file.is_symlink() or rel.parts[0] not in allowed or "profile" in rel.parts:
                    raise ValueError(f"Unexpected distribution path: {rel}")
                if file.is_file() and "__pycache__" not in rel.parts and file.suffix.lower() not in (".log",".pyc"):
                    z.write(file,"WxReader-CatalogFix/"+rel.as_posix())
        extracted=tmp/"extracted"
        with zipfile.ZipFile(archive) as z:
            if z.testzip() is not None:
                raise ValueError("ZIP integrity check failed")
            z.extractall(extracted)
        packed = extracted/"WxReader-CatalogFix"
        tests = verify_app(packed,arch,tmp/"evidence")
        if (packed/"profile").exists():
            raise RuntimeError("A smoke test used the normal app profile")
        report = dict(platform="Windows",arch=arch,host=platform.machine(),python="3.10.11" if arch=="x86" else platform.python_version(),
                      assets={name:dict(bytes=archive.stat().st_size,sha256=sha(archive))}, **tests)
        import shutil
        shutil.copyfile(archive,output/name)
        if sha(output/name)!=report["assets"][name]["sha256"]:
            raise ValueError("Copied archive digest mismatch")
        (output/("verification-windows-"+arch+".json")).write_text(
            json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        print(name,report["assets"][name],flush=True)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arch",choices=tuple(MACHINES),required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cache",type=Path,default=Path("build/vendor-win32"))
    p.add_argument("--existing",type=Path)
    args=p.parse_args()
    package(args.arch,args.out.resolve(),args.cache.resolve(),args.existing.resolve() if args.existing else None)
