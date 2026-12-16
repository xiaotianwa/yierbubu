"""The clock, daily limits and user preferences are independent of the GUI."""
from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, time
from pathlib import Path

from . import ROLES, SIZES

FOCUS = "focus"
BREAK = "break"
READY = "ready"
DONE = "done"
ACTIVE = {FOCUS, BREAK}
VISITS = {"dance": 3.0, "hug": 4.0, "night": 5.0}
INTERVALS = (0, 15, 30, 45, 60, 90, 120)
BREAKS = (1, 3, 5, 10, 15, 20, 30)
POSES = {"idle": "坐姿", "stand": "站姿", "desk": "桌前", "stool": "趴凳"}


def number(value, low, high, default=0):
    if type(value) in (int, float) and low <= value <= high:
        return value
    return default


@dataclass
class Timer:
    phase: str = READY
    duration: int = 0
    remaining: float = 0
    paused: bool = False
    _anchor: float = field(default=0, repr=False)

    @property
    def running(self):
        return self.phase in ACTIVE and not self.paused

    @property
    def display(self):
        minutes, seconds = divmod(math.ceil(self.remaining), 60)
        return f"{minutes:02}:{seconds:02}"

    @property
    def label(self):
        if self.paused:
            return "专注暂停" if self.phase == FOCUS else "休息暂停"
        return {READY: "准备专注", FOCUS: "专注中", BREAK: "休息中", DONE: "专注完成"}[self.phase]

    def start(self, phase, minutes, now):
        if phase not in ACTIVE or not 1 <= minutes <= 180:
            raise ValueError("无效的计时设置")
        self.phase = phase
        self.duration = minutes * 60
        self.remaining = self.duration
        self.paused = False
        self._anchor = now

    def reset(self):
        self.phase = READY
        self.remaining = self.duration = 0
        self.paused = False

    def advance(self, now):
        """Emit a completion only on the transition that consumes the last second."""
        if not self.running:
            return None
        self.remaining = max(0, self.remaining - max(0, now - self._anchor))
        self._anchor = now
        if self.remaining > 0:
            return None
        finished = self.phase
        if finished == FOCUS:
            self.phase = DONE
        else:
            self.reset()
        return finished

    def toggle(self, now):
        if self.phase not in ACTIVE:
            return None
        if self.running:
            event = self.advance(now)
            if event:
                return event
        self.paused = not self.paused
        self._anchor = now
        return None

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict):
            return cls()
        duration = int(number(data.get("duration"), 1, 10800))
        remaining = number(data.get("remaining"), 0, duration)
        phase = data.get("phase")
        if phase == DONE:
            return cls(DONE, duration)
        if phase in (FOCUS, BREAK) and remaining > 0:
            # Restart never credits time spent away from the application.
            return cls(phase, duration, remaining, paused=True)
        return cls()


@dataclass
class Preferences:
    role: str = "yier"
    size: int = 160
    top: bool = True
    visits: bool = True
    quiet: bool = False
    reduced: bool = False
    roam: bool = False
    bubbles: bool = True
    pose: str = "idle"
    keyboard: bool = True
    follow: bool = True
    clap: bool = True
    antics: bool = True
    break_minutes: int = 5
    minutes: int = 25
    water: int = 0
    stretch: int = 0
    sleeping: bool = False
    screen: str = ""
    x: float = 1.0
    y: float = 1.0


@dataclass
class Journal:
    day: str = ""
    rounds: int = 0
    minutes: int = 0
    qualified: bool = False
    bedtime: bool = False
    shown: list[str] = field(default_factory=list)
    last_visit: float = 0
    bond: int = 0
    last_pat: float = 0

    def today(self, stamp):
        today = stamp.date().isoformat()
        if self.day != today:
            self.day = today
            self.rounds = self.minutes = 0
            self.qualified = self.bedtime = False
            self.shown.clear()

    def complete(self, seconds, stamp):
        self.today(stamp)
        self.rounds += 1
        self.minutes += seconds // 60
        self.bond += 3
        if not self.qualified and seconds >= 25 * 60:
            self.qualified = True
            return "dance"

    def goodnight(self, stamp):
        self.today(stamp)
        if stamp.time() >= time(21, 30) and not self.bedtime:
            self.bedtime = True
            return "night"

    def pat(self, stamp):
        if stamp.timestamp() - self.last_pat >= 60:
            self.bond += 1
            self.last_pat = stamp.timestamp()

    def allows(self, kind, stamp):
        self.today(stamp)
        return (kind in VISITS and len(self.shown) < 2 and kind not in self.shown
                and stamp.timestamp() - self.last_visit >= 3600)

    def mark(self, kind, stamp):
        self.shown.append(kind)
        self.last_visit = stamp.timestamp()


class PatSequence:
    def __init__(self):
        self.times = []

    def reset(self):
        self.times.clear()

    def add(self, now):
        self.times = [t for t in self.times if now - t <= 8]
        if self.times and now - self.times[-1] < 1:
            self.times = []
        self.times.append(now)
        if len(self.times) == 3:
            self.reset()
            return True
        return False


@dataclass
class Profile:
    prefs: Preferences = field(default_factory=Preferences)
    timer: Timer = field(default_factory=Timer)
    journal: Journal = field(default_factory=Journal)

    @classmethod
    def load(cls, path: Path):
        profile = cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return profile
        if not isinstance(raw, dict):
            return profile
        p, j = profile.prefs, profile.journal
        for key, obj in (("prefs", p), ("journal", j)):
            data = raw.get(key)
            if not isinstance(data, dict):
                continue
            for prop in fields(obj):
                name = prop.name
                value, default = data.get(name), getattr(obj, name)
                if type(default) in (int, float):
                    value = type(default)(number(value, 0, 1e12, default))
                if type(value) is type(default):
                    setattr(obj, name, value)
        if p.role not in ROLES:
            p.role = "yier"
        if p.size not in SIZES:
            p.size = 160
        if p.pose not in POSES:
            p.pose = "idle"
        if p.break_minutes not in BREAKS:
            p.break_minutes = 5
        p.x, p.y = min(p.x, 1), min(p.y, 1)
        p.minutes = int(number(p.minutes, 1, 180, 25))
        p.water = p.water if p.water in INTERVALS else 0
        p.stretch = p.stretch if p.stretch in INTERVALS else 0
        j.shown = [kind for kind in VISITS if kind in j.shown]
        j.today(datetime.now())
        profile.timer = Timer.restore(raw.get("timer"))
        if profile.timer.phase != READY:
            p.sleeping = False
        return profile

    def save(self, path: Path):
        data = asdict(self)
        data["version"] = 2
        del data["timer"]["_anchor"]
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, path)
