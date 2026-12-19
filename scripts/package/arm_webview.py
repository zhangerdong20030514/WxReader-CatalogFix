"""Stage the ARM64 WebView2 loader and a private .NET Desktop runtime for the native host."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request
import zipfile
from win32_webview import inputs
from assemble_catalogfix import pe_machine


def add_runtime(app, work):
    folder = Path(__file__).resolve().parent
    arch = "arm64"
    base = app/"_internal"/"WxEdge"
    base.mkdir(parents=True)
    legal = app/"licenses"/"WebView2"
    legal.mkdir(parents=True)
    sdk = inputs(work/"sdk",["webview2"])["webview2"]
    with zipfile.ZipFile(sdk) as z:
        core="Microsoft.Web.WebView2.Core.dll"
        (work/core).write_bytes(z.read("lib/net462/"+core))
        (base/core).write_bytes(z.read("lib_manual/netcoreapp3.0/"+core))
        (base/"WebView2Loader.dll").write_bytes(z.read(f"runtimes/win-{arch}/native/WebView2Loader.dll"))
        for key in ("LICENSE.txt","NOTICE.txt"):
            (legal/key).write_bytes(z.read(key))
    csc = Path(os.environ["WINDIR"])/"Microsoft.NET/Framework/v4.0.30319/csc.exe"
    subprocess.run([str(csc),"/nologo","/optimize+","/codepage:65001","/platform:anycpu","/target:library",
                    "/reference:System.Drawing.dll","/reference:System.Windows.Forms.dll",
                    "/reference:"+str(work/core),"/out:"+str(base/"WxReader.EdgeHost.dll"),
                    str(folder/"EdgeHost.cs")],check=True)
    manifest=json.loads((folder/"dotnet-arm64.json").read_text(encoding="utf8"))
    for key,entry in manifest.items():
        path=work/(key+".zip")
        for attempt in range(3):
            try:
                with urllib.request.urlopen(entry["url"], timeout=120) as response, path.open("wb") as dst:
                    shutil.copyfileobj(response,dst)
                with path.open("rb") as src:
                    if hashlib.file_digest(src,"sha512").hexdigest()!=entry["sha512"]:
                        raise ValueError("Unexpected .NET distribution")
                break
            except (OSError,ValueError):
                if attempt == 2:
                    raise
        with zipfile.ZipFile(path) as payload:
            payload.extractall(base/"dotnet")
            for name in ("LICENSE.txt","ThirdPartyNotices.txt"):
                if name in payload.namelist():
                    (legal/(key+"-"+name)).write_bytes(payload.read(name))
    config={"runtimeOptions":{"tfm":"net10.0","framework":{"name":"Microsoft.WindowsDesktop.App","version":"10.0.0"}}}
    (base/"WxReader.runtimeconfig.json").write_text(json.dumps(config),encoding="utf8")
    for binary in (base/"WebView2Loader.dll",base/"dotnet/dotnet.exe",
                   next((base/"dotnet/host/fxr").glob("*/hostfxr.dll"))):
        if pe_machine(binary)!=0xaa64:
            raise RuntimeError("Expected ARM64 "+binary.name)
