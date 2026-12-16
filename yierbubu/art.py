"""Read source GIFs once per cached clip. One shared crop keeps every frame anchored."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageSequence
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QImage, QPixmap

ROOT = Path(__file__).resolve().parents[1] / "图片资源" / "assets"
# Each column names a single-bear source. Only VISITOR_ART can resolve a pair.
ACTIONS = {
    "idle": ("B064", "C023"), "stand": ("A282", "A281"),
    "stool": ("A308", "A307"), "happy": ("B064", "C023"),
    "costume": ("A352", "A351"), "picked": ("A282", "A281"),
    "rest": ("B051", "C030"), "sleep": ("A326", "A325"),
    "goodnight": ("A330", "A329"), "wake": ("B071", "C023"),
    "wave": ("B025", "C023"), "celebrate": ("A362", "A361"),
    "heart": ("B065", "A408"), "gift": ("A407", "A408"),
    "walk": ("A272", "A271"), "music": ("A179", "A180"),
    "play": ("A318", "A317"), "scooter": ("A405", "A406"),
    "flower": ("A280", "A279"), "snack": ("A218", "A217"),
    "stretch": ("B063", "C020"), "notice": ("yier通知", "bubu通知"),
    "jump": ("A344", "A343"), "overalls": ("A001", "A002"),
    "run": ("A323", "A324"), "exercise": ("B079", "C009"),
    "fun": ("yier玩耍1", "C010"), "swing": ("A306", "A305"),
    "sad": ("A173", "A174"),
}
VISITOR_ART = {"dance": ("B083", "B083"), "hug": ("A360", "A359"), "night": ("A350", "A349")}
DESK = {"desk", "typing", "clap", "working"}
HEIGHT = {"sleep": .77, "picked": .91, "happy": .96, "rest": .92,
          "hug": 1.1, "night": 1.05, "dance": 1.0}


@dataclass
class Clip:
    frames: list[QPixmap]
    delays: list[int]
    bounds: QRect

    @property
    def duration(self):
        return sum(self.delays) / 1000

    def fitted(self, area: QSize):
        return self.bounds.size().scaled(area, Qt.AspectRatioMode.KeepAspectRatio)

    def preview(self, side):
        return self.frames[0].copy(self.bounds).scaled(
            side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


class Library:
    def __init__(self, root=ROOT):
        self.files = {(p.parent.name, p.stem.rsplit("_", 1)[-1]): p for p in root.glob("*/*.gif")}

    def get(self, role, action):
        if action in DESK:
            action = "idle"
        visitor = action in VISITOR_ART
        keys = (VISITOR_ART if visitor else ACTIONS)[action]
        path = self.files.get(("pair" if visitor else role, keys[int(role == "bubu")]))
        if not path:
            return None
        if action in ("idle", "stand"):
            return self._pose(path, role, action)
        return self._read(path)

    @staticmethod
    @lru_cache(maxsize=4)
    def _pose(path, role, action):
        # Hold a calm sitting frame between blinks instead of applauding all day.
        original = Library._read(path)
        if not original:
            return None
        if action == "stand":
            sequence = [(0, 4200), (1, 145), (2, 160), (1, 145)]
        elif role == "bubu":
            sequence = [(0, 4750), (9, 110), (10, 120), (11, 120)]
        else:
            sequence = [(0, 4080), (12, 110), (13, 90), (14, 145), (13, 95), (12, 110)]
        return Clip([original.frames[i % len(original.frames)] for i, _ in sequence],
                    [ms for _, ms in sequence], original.bounds)

    @staticmethod
    @lru_cache(maxsize=7)
    def _read(path):
        frames, delays = [], []
        bounds = QRect()
        try:
            with Image.open(path, formats=["GIF"]) as gif:
                for frame in ImageSequence.Iterator(gif):
                    rgba = frame.convert("RGBA")
                    box = rgba.getbbox()
                    if box:
                        x, y, right, bottom = box
                        bounds = bounds.united(QRect(x, y, right - x, bottom - y))
                    raw = rgba.tobytes()
                    image = QImage(raw, rgba.width, rgba.height, rgba.width * 4,
                                   QImage.Format.Format_RGBA8888)
                    frames.append(QPixmap.fromImage(image.convertToFormat(
                        QImage.Format.Format_ARGB32_Premultiplied)))
                    delays.append(max(30, frame.info.get("duration", 100)))
        except (OSError, ValueError, Image.DecompressionBombError):
            logging.exception("无法读取 %s", path)
            return None
        if frames and bounds.isValid():
            return Clip(frames, delays, bounds)
