"""A two-paw workstation composited with the existing 240 px seated GIFs."""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen

from .activity import LEFT, RIGHT, UP, DOWN

INK = "#502D24"


def ease(t):
    t = max(0., min(1., t))
    return t * t * (3 - 2*t)


@dataclass
class Motion:
    taps: list = field(default_factory=lambda: [-10., -10.])
    side: int = 1
    button: int = 0
    pressed: float = -10.
    release: float = -10.
    held: int = 0

    def input(self, now, pulse, click, held):
        if self.held and self.held != held:
            self.button = held or self.held
            self.release = max(now, self.release)
        if click:
            self.button = click
            if not self.held and now >= self.release:
                self.pressed = now
            self.release = now + .18
        self.held = held if self.button else 0
        if pulse:
            self.side = 0 if self.held or now < self.release + .1 else 1 - self.side
            self.taps[self.side] = now

    def moving(self, now):
        return (now < max(self.taps) + .2 or now < self.pressed + .2 or
                (not self.held and now < self.release + .14))

    def levels(self, now):
        strikes = [ease((now-t)/.05) * ease((t+.19-now)/.1) for t in self.taps]
        reach = ease((now-self.pressed)/.075)
        if not self.held:
            reach *= ease((self.release+.13-now)/.13)
        return *strikes, reach


def outline(color=INK, width=3.5):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin)


def keyboard(p, white, a, b):
    p.setPen(outline())
    p.setBrush(QColor("#D88177" if white else "#61A58A"))
    p.drawRoundedRect(QRectF(4, 186, 168, 47), 10, 10)
    p.setBrush(QColor("#FFB9B5" if white else "#ACE1C7"))
    p.drawRoundedRect(QRectF(4, 181, 168, 45), 10, 10)
    p.setPen(Qt.PenStyle.NoPen)
    for row in range(3):
        for col in range(9):
            if row == 2 and 3 <= col <= 6:
                continue
            level = (a if col == 2 else b if col == 6 else 0) if row == 1 else 0
            key = QRectF(11 + col*17.4, 186 + row*12, 84 if (row,col)==(2,2) else 14.5, 9)
            p.setBrush(QColor("#CC8974" if white else "#65A583"))
            p.drawRoundedRect(key.translated(0, 2), 3, 3)
            p.setBrush(QColor("#FF9731" if level > .3 else "#FFFBF1"))
            p.drawRoundedRect(key.translated(0, 2*level), 3, 3)
            if level > .45:
                p.setPen(outline("#FFB133", 3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(key.adjusted(-1, 0, 1, 3), 4, 4)
                p.setPen(Qt.PenStyle.NoPen)


def mouse(p, white, button, reach):
    p.setPen(outline())
    p.setBrush(QColor("#ECA096" if white else "#7EC3A4"))
    p.drawRoundedRect(QRectF(184, 181, 50, 52), 23, 23)
    p.setBrush(QColor("#FFF7E6"))
    p.drawRoundedRect(QRectF(184, 175, 50, 52), 23, 23)
    if reach > .4:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFAC53"))
        for bit, x in ((LEFT, 188), (RIGHT, 211)):
            if button & bit:
                p.drawRoundedRect(QRectF(x, 181, 19, 27), 9, 9)
    p.setPen(outline(width=2.4))
    p.drawLine(209, 176, 209, 205)
    p.setBrush(QColor("#FF9D38" if reach > .4 else "#F2A395" if white else "#7DC6AB"))
    p.drawRoundedRect(QRectF(205, 191, 8, 14), 4, 4)
    if reach > .4 and button & (UP | DOWN):
        dy = -7 if button & UP else 7
        p.setPen(outline("#C15B24", 4))
        p.drawLine(201, 215, 209, 215+dy)
        p.drawLine(217, 215, 209, 215+dy)


def paw(p, fur, shoulder, x, y, depth):
    # Rounded end follows the contact; the shoulder stays attached to the torso.
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(76, 33, 19, 35))
    p.drawEllipse(QPointF(x, 194), 17 + 3*depth, 5)
    arm = QPainterPath(QPointF(shoulder, 165))
    arm.quadTo((shoulder+x)*.5, y-2, x, y)
    p.setPen(outline(INK, 40))
    p.drawPath(arm)
    p.setPen(outline(fur, 33))
    p.drawPath(arm)
    p.setPen(outline(width=2.3))
    for dx in (-6, 4):
        p.drawLine(QPointF(x+dx, y+12), QPointF(x+dx+1, y+16))


def draw_desk(p, target, image, role, motion=None, now=0., tilt=(0., 0.)):
    """Use the seated source's native coordinates so the head stays registered."""
    white = role == "yier"
    fur = "#FFFFFF" if white else "#DCA68B"
    a, b, reach = motion.levels(now) if motion else (0., 0., 0.)
    button = motion.button if motion else 0
    if motion and motion.held and now > motion.release:
        button = motion.held
    dx, dy = tilt
    p.save()
    p.translate(target.topLeft())
    p.scale(target.width()/240, target.height()/240)
    p.save()
    p.translate(120, 166)
    p.rotate(6*dx)
    p.scale(1., 1.-.055*dy)
    p.translate(-120, -166)
    p.setClipRect(QRectF(0, 0, 240, 176), Qt.ClipOperation.IntersectClip)
    p.drawPixmap(QRectF(0, 0, 240, 240), image, QRectF(image.rect()))
    p.restore()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(fur))
    p.drawRoundedRect(QRectF(69, 168 if white else 145, 102, 48), 14, 14)
    if white:
        p.setBrush(QColor("#49251E"))
        p.drawEllipse(QPointF(122, 171), 8, 11)
        p.drawEllipse(QPointF(139, 171), 8, 11)
    keyboard(p, white, a, b*(1-reach))
    mouse(p, white, button, reach)
    paw(p, fur, 70, 56-3*a, 162+19*a, a)
    to_x = 199 if button == LEFT else 219 if button == RIGHT else 209
    paw(p, fur, 164, 131+(to_x-131)*reach, 162+19*b*(1-reach)+14*reach, max(b,reach))
    if reach > .45:
        p.setPen(outline("#FF9C32", 5))
        p.drawLine(207, 145, 209, 134)
        p.drawLine(220, 149, 229, 140)
    p.restore()
