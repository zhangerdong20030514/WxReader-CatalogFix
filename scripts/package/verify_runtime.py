"""Exercise the built executable and its isolated timer UI. Does not enable a user job."""
import json
import os
from pathlib import Path
import subprocess
import sys


def probe(command, option, report):
    report = Path(report).resolve()
    report.parent.mkdir(parents=True, exist_ok=True)
    report.unlink(missing_ok=True)
    env = dict(os.environ, WXREADER_SMOKE_REPORT=str(report))
    if sys.platform.startswith("linux"):
        env["LIBGL_ALWAYS_SOFTWARE"] = "1"
    startup = None
    if sys.platform == "win32":
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = subprocess.SW_HIDE
    result = subprocess.run([*map(str, command), option], env=env, timeout=165, startupinfo=startup)
    if not report.is_file():
        raise RuntimeError(f"{option} returned {result.returncode} without a report")
    data = json.loads(report.read_text(encoding="utf8"))
    if result.returncode or not data.get("ok"):
        raise RuntimeError(f"{option} failed (exit {result.returncode}): {data}")
    return data


def suite(command, folder, expected_bits=64, expected_backend="QtWebEngine", pinned=True):
    folder = Path(folder)
    smoke = probe(command, "--smoke-test", folder/"reader.json")
    if not (0 < smoke["before_load"] < 35 and smoke["reverse"] and smoke["clean"]
            and smoke["rows"] == 3338 and smoke["picked"] == "卷一·五帝本纪第一"
            and smoke["pointer_bits"] == expected_bits and smoke["backend"] == expected_backend
            and smoke["window_minimized"] and smoke["document_visibility"] == "hidden"
            and smoke["background_chapter"] == 2 and smoke["turn_clicks"] == 1 and smoke["turn_keys"] == 2
            and max(abs(smoke["bottom_gap_px"]), abs(smoke["page_gap_px"])) <= 1
            and min(smoke["background_scroll_px"], smoke["same_url_second_page_px"],
                    smoke["background_second_chapter_px"]) > 0):
        raise RuntimeError(f"Reader verification failed: {smoke}")
    if expected_backend == "WebView2":
        if not smoke.get("webview2", "")[:1].isdigit():
            raise RuntimeError("WebView2 runtime is missing")
    elif pinned and (smoke["qt"], smoke["webengine"], smoke["chromium"]) != (
            "6.12.1", "6.140.0", "140.0.7339.264"):
        raise RuntimeError(f"Unexpected engine: {smoke}")
    plan = probe(command, "--plan-check", folder/"plan.json")
    if not (plan["default_off"] and plan["current_book_disabled_on_shelf"] and not plan["registered"]
            and plan["preset_minutes"] == 340 and plan["fixed_minutes"] == 119
            and plan["custom_minutes"] == 38):
        raise RuntimeError(f"Plan verification failed: {plan}")
    timer = probe(command, "--timer-smoke-test", folder/"timer.json")
    if not (all(timer[k] for k in ("hidden","login_held","loading_held","pause_held","next_page",
                                   "next_chapter","reopened"))
            and timer["final"] == "done" and timer["seconds"] >= 59.999
            and timer["turns"]["keys"] == 2 and timer["turns"]["clicks"] == 0):
        raise RuntimeError(f"Timer verification failed: {timer}")
    # The full local report contains time samples only needed when a test fails.
    trimmed = {key: val for key,val in timer.items() if key not in ("events","frames","url")}
    return {"smoke":smoke, "plan":plan, "timer":trimmed}
