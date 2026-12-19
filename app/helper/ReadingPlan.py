"""Local, wall-clock plan and progress. No service/account data is accessed here."""
import json
import math
import os
import re
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

SITE = "https://weread.qq.com"
HISTORIES = SITE + "/web/reader/1d4328e072a6d3131d4e066"
WEEK = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
MODES = ("每周 5 小时", "每日固定", "按星期自定义")
PRESET = (55, 55, 55, 55, 55, 55, 10)
CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
STATES = ("running", "done", "stopped", "failed", "complete_book")


def clean_book(url, origin=SITE):
    """Keep only reader paths. Never store a login redirect, query, or fragment."""
    if not isinstance(url, str) or len(url) > 2048:
        return ""
    try:
        parsed = urlsplit(url)
    except ValueError:
        return ""
    if (parsed.scheme + "://" + parsed.netloc).lower() != origin:
        return ""
    if not re.fullmatch(r"/web/reader/[A-Za-z0-9_-]{3,240}", parsed.path):
        return ""
    return origin + parsed.path


def book_key(url):
    # WeRead appends a k-separated location to the hexadecimal book id.
    value = url.rsplit("/", 1)[-1]
    match = re.fullmatch(r"([0-9a-fA-F]{12,})(?:k.*)?", value)
    return match[1] if match else value


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix="." + path.name, suffix=".tmp",
                                     mode="w", encoding="utf8", delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


@dataclass
class Plan:
    enabled: bool = False
    startup: bool = False
    tray: bool = True
    quit_after: bool = True
    catch_up: bool = True
    loop: bool = True
    mode: int = 0
    at: str = "20:00"
    minutes: int = 55
    days: list = field(default_factory=lambda: [[True, "20:00", n] for n in PRESET])
    book: str = ""
    title: str = ""
    speed: int = 1
    step: int = 1
    since: str = ""
    task_path: str = ""

    def validate(self, origin=SITE):
        for k in ("enabled", "startup", "tray", "quit_after", "catch_up", "loop"):
            if type(getattr(self, k)) is not bool:
                raise ValueError("计划开关无效")
        for n, low, high in ((self.mode, 0, 2), (self.speed, 1, 100),
                             (self.step, 1, 10), (self.minutes, 1, 1440)):
            if type(n) is not int or not low <= n <= high:
                raise ValueError("计划数值超出范围")
        if not CLOCK.fullmatch(self.at) or not isinstance(self.days, list) or len(self.days) != 7:
            raise ValueError("计划时间无效")
        for row in self.days:
            enabled, at, minutes = row
            if (type(enabled) is not bool or not CLOCK.fullmatch(at)
                    or type(minutes) is not int or not 1 <= minutes <= 1440):
                raise ValueError("请检查自定义计划")
        for k in ("book", "title", "since", "task_path"):
            if not isinstance(getattr(self, k), str):
                raise ValueError("计划内容无效")
        if self.since:
            date.fromisoformat(self.since)
        if self.book and self.book != clean_book(self.book, origin):
            raise ValueError("请使用微信读书的书籍阅读页")
        if self.enabled and not self.week_minutes():
            raise ValueError("请至少选择一天")
        if self.enabled and not self.book:
            raise ValueError("请先打开一本书并选择「使用当前书」，或选择《二十四史》")
        if self.startup and not self.enabled:
            raise ValueError("请先启用定时阅读")
        return self

    @classmethod
    def load(cls, path, origin=SITE):
        if not path.exists():
            return cls()
        return cls(**json.loads(path.read_text(encoding="utf-8-sig"))).validate(origin)

    def save(self, path):
        atomic_json(path, asdict(self))

    def slot(self, weekday):
        if self.mode == 2:
            enabled, at, minutes = self.days[weekday]
            return at, minutes if enabled else 0
        return self.at, PRESET[weekday] if self.mode == 0 else self.minutes

    def week_minutes(self):
        return sum(self.slot(i)[1] for i in range(7))

    def target(self, today, journal):
        """Redistribute earlier missed preset time in 5-minute increments through Saturday."""
        day = today.weekday()
        minutes = self.slot(day)[1]
        if self.mode != 0 or not self.catch_up or day == 6 or not self.since:
            return minutes
        first = max(today - timedelta(days=day), date.fromisoformat(self.since))
        missed = sum(55 * 60 - journal.seconds(first + timedelta(days=i))
                     for i in range((today - first).days))
        extra = max(0, math.ceil((missed - .001) / ((6 - day) * 300))) * 5
        return min(90, minutes + extra)

    def due(self, now, journal):
        today = now.date()
        if not self.enabled or (self.since and self.since > today.isoformat()):
            return False
        at, minutes = self.slot(today.weekday())
        clock = now.strftime("%H:%M")
        if not minutes or clock < at or (not self.catch_up and clock != at):
            return False
        if journal.blocked(today):
            return False
        return journal.seconds(today) < self.target(today, journal) * 60

    def next_time(self, now, journal):
        if not self.enabled:
            return "未启用"
        if self.due(now, journal):
            return "今天 · 现在"
        for i in range(8):
            day = now.date() + timedelta(days=i)
            at, minutes = self.slot(day.weekday())
            stamp = datetime.fromisoformat(day.isoformat() + "T" + at)
            if minutes and stamp > now and not journal.blocked(day) and (
                    journal.seconds(day) < self.target(day, journal) * 60):
                return ("今天" if i == 0 else "明天" if i == 1 else day.strftime("%m/%d")) + " " + at
        return "本周无计划"


class Journal:
    def __init__(self, path):
        self.path = Path(path)
        self.data = {"days": {}, "events": [], "last": ""}
        if self.path.exists():
            content = json.loads(self.path.read_text(encoding="utf8"))
            if (not isinstance(content, dict) or not isinstance(content.get("days"), dict)
                    or not isinstance(content.get("events"), list)):
                raise ValueError("阅读记录受损")
            for key, record in content["days"].items():
                date.fromisoformat(key)
                if (not isinstance(record, dict) or record.get("state", "") not in ("", *STATES)
                        or not isinstance(record.get("seconds", 0), (int, float))
                        or not 0 <= record.get("seconds", 0) <= 86400):
                    raise ValueError("阅读记录无效")
            self.data.update(content)
        self.dirty = False

    def seconds(self, day):
        return self.data["days"].get(day.isoformat(), {}).get("seconds", 0)

    def weekly(self, day):
        return sum(self.seconds(day - timedelta(days=i)) for i in range(day.weekday() + 1))

    def blocked(self, day):
        state = self.data["days"].get(day.isoformat(), {}).get("state", "")
        return state not in ("", "running")

    def add(self, day, seconds):
        if 0 < seconds <= 3:
            self.data["days"].setdefault(day.isoformat(), {})["seconds"] = min(
                86400, self.seconds(day) + seconds)
            self.dirty = True

    def event(self, now, message, state=None):
        if state is not None:
            if state not in ("", *STATES):
                raise ValueError("计划状态无效")
            self.data["days"].setdefault(now.date().isoformat(), {})["state"] = state
        events = self.data["events"]
        events.append(now.strftime("%m-%d %H:%M:%S  ") + message)
        self.data["events"] = events[-80:]
        self.dirty = True

    def save(self):
        if self.dirty:
            for k in sorted(self.data["days"])[:-90]:
                del self.data["days"][k]
            atomic_json(self.path, self.data)
            self.dirty = False


class Progress:
    """Count consecutive moving samples only. Never credit a suspend or clock jump."""
    def __init__(self):
        self.last = None

    def reset(self):
        self.last = None

    def sample(self, now, ticks, page, pos, moving):
        prev = self.last
        self.last = (now, ticks, page, pos) if moving else None
        if not moving or not prev:
            return 0
        wall = (now - prev[0]).total_seconds()
        dt = ticks - prev[1]
        if (now.date() != prev[0].date() or not 0 < dt <= 3 or abs(wall - dt) > .75
                or page != prev[2] or pos <= prev[3]):
            return 0
        return dt
