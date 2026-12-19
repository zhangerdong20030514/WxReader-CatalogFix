"""Append verified builds from one complete macOS/Linux matrix to a published tag."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from native_desktop import PRODUCT, VERSION, sha


def api(repo, path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{repo}/{path}"]))


def release_files(repo, tag):
    release = api(repo, "releases/tags/" + tag)
    if release["draft"] or release["prerelease"] or release.get("immutable"):
        raise RuntimeError("Expected a published, editable stable release")
    return {asset["name"]: asset for asset in release["assets"]}


def check_source(repo, tag):
    if tag != "v" + VERSION:
        raise ValueError("The release tag does not match the package version")
    # A packaging-only update may follow a Windows release. The application and
    # embedded assets must still match the tagged version byte for byte.
    commit = api(repo, "commits/" + tag)
    tree = api(repo, "git/trees/" + commit["commit"]["tree"]["sha"])
    entries = {entry["path"]: entry["sha"] for entry in tree["tree"]}
    for name in ("app", "resources"):
        local = subprocess.check_output(["git", "rev-parse", "HEAD:" + name], text=True).strip()
        if entries[name] != local:
            raise ValueError(f"{name} differs from the release tag")


def checked_files(directory):
    files = {}
    for arch, deb_arch in (("arm64", "arm64"), ("x86_64", "amd64")):
        for system, platform in (("macos", "Darwin"), ("linux", "Linux")):
            target = system + "-" + arch
            folder = directory / ("WxReader-" + target)
            report = json.loads((folder / "verification.json").read_text(encoding="utf8"))
            if report["platform"] != platform or report["arch"] != arch:
                raise ValueError("Mismatched build report for " + target)
            if system == "macos":
                names = {f"{PRODUCT}-macOS-{arch}.{ext}" for ext in ("dmg", "app.zip", "pkg")}
                other = "app_zip"
            else:
                names = {f"{PRODUCT}-Linux-{arch}.tar.gz", f"wxreader-catalogfix_{VERSION}_{deb_arch}.deb"}
                other = "tar"
            if set(report["assets"]) != names:
                raise ValueError("Unexpected package names for " + target)
            results = [report["smoke"], report["smoke"][other]]
            install = report["smoke"]["pkg" if system=="macos" else "deb"]
            if not (install["installed"] and install["removed"]):
                raise ValueError("Installer verification missing for "+target)
            if system == "macos":
                results.append(install["runtime"])
            for result in results:
                if not (result["ok"] and result["system"] == platform and result["chromium"] == "140.0.7339.264"
                        and result["timer"]["next_page"] and result["timer"]["next_chapter"]
                        and result["timer"]["final"]=="done" and result["plan"]["default_off"]
                        and result["window_minimized"] and result["background_chapter"] == 2):
                    raise ValueError("Missing package test for " + target)
            for name in sorted(names):
                file = folder / name
                record = report["assets"][name]
                if file.is_symlink() or file.stat().st_size != record["bytes"] or sha(file) != record["sha256"]:
                    raise ValueError("Download differs from the tested package: " + name)
                files[file] = record
    return files


def publish(repo, tag, directory):
    check_source(repo, tag)
    files = checked_files(directory)
    assets = release_files(repo, tag)
    pending = []
    for file, record in files.items():
        existing = assets.get(file.name)
        if not existing:
            pending.append(str(file))
        elif existing["digest"] != "sha256:" + record["sha256"] or existing["size"] != record["bytes"]:
            raise RuntimeError("A different asset already exists: " + file.name)
    if pending:
        subprocess.run(["gh", "release", "upload", tag, "--repo", repo, *pending], check=True)
    assets = release_files(repo, tag)
    for file, record in files.items():
        asset = assets[file.name]
        if asset["state"] != "uploaded" or asset["digest"] != "sha256:" + record["sha256"]:
            raise RuntimeError("Remote verification failed for " + file.name)
        print(file.name, asset["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    publish(os.environ["GITHUB_REPOSITORY"], args.tag, args.directory)
