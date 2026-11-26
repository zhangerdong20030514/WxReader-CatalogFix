"""Download the pinned offline-kit inputs from their public distributors and verify SHA-256."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time
import urllib.request

MANIFEST = Path(__file__).with_name("native-components-2.0.2.2.json")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(cache, asset):
    name = asset["name"]
    if Path(name).name != name or not asset["url"].startswith(("https://files.pythonhosted.org/",
            "https://github.com/astral-sh/python-build-standalone/releases/download/")):
        raise ValueError("Unexpected distribution source")
    out = cache / name
    if out.is_file() and out.stat().st_size == asset["size"] and sha(out) == asset["sha256"]:
        return
    temporary = out.with_suffix(out.suffix + ".partial")
    for attempt in range(3):
        try:
            req = urllib.request.Request(asset["url"], headers={"User-Agent":"WxReader-CatalogFix-packager"})
            with urllib.request.urlopen(req, timeout=60) as resp, temporary.open("wb") as dst:
                shutil.copyfileobj(resp, dst, length=1024*1024)
            if temporary.stat().st_size != asset["size"] or sha(temporary) != asset["sha256"]:
                raise ValueError("Distribution checksum mismatch: " + name)
            temporary.replace(out)
            return
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(1+attempt)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--target",choices=("macos-dual","linux-x86_64","linux-arm64"),required=True)
    args=p.parse_args()
    data=json.loads(MANIFEST.read_text(encoding="utf8"))
    if args.target=="macos-dual":
        keys=("x86_64-apple-darwin","aarch64-apple-darwin"); group="mac"
    else:
        keys=(("aarch64" if args.target=="linux-arm64" else "x86_64")+"-unknown-linux-gnu",)
        group=args.target
    cache=args.cache.resolve()
    cache.mkdir(parents=True,exist_ok=True)
    for asset in [data["interpreters"][k] for k in keys] + data["wheels"][group]:
        fetch(cache,asset)
    shutil.copyfile(MANIFEST,cache/"manifest.json")


if __name__=="__main__":main()
