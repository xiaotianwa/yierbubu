"""Transparent pet window, its pointer gestures and non-interactive speech balloon."""
from __future__ import annotations

from time import monotonic

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget

from .art import DESK, HEIGHT, VISITOR_ART
from .desk import Motion, draw_desk

W = Qt.WindowType
A = Qt.WidgetAttribute
LEFT = Qt.MouseButton.LeftButton
FLAGS = W.Tool | W.FramelessWindowHint | W.NoDropShadowWindowHint
CENTER = Qt.AlignmentFlag.AlignCenter


def font(size, weight=QFont.Weight.Normal, family="Microsoft YaHei UI"):
    f = QFont(family)
    f.setPixelSize(size)
    f.setWeight(weight)
    return f


def bounded(value, lower, upper):
    return max(lower, min(upper, value))


def screen_at(point):
    return QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()


def fit_window(point, size, area):
    return QPoint(bounded(point.x(), area.left(), area.right() - size.width() + 1),
                  bounded(point.y(), area.top(), area.bottom() - size.height() + 1))


class Balloon(QWidget):
    def __init__(self):
        super().__init__(None, FLAGS | W.WindowStaysOnTopHint | W.WindowTransparentForInput
                         | W.WindowDoesNotAcceptFocus)
        self.setAttribute(A.WA_TranslucentBackground)
        self.setAttribute(A.WA_ShowWithoutActivating)
        self.setFont(font(13, QFont.Weight.Medium))
        self.timeout = QTimer(self, singleShot=True)
        self.timeout.timeout.connect(self.hide)
        self.text = ""

    def say(self, text, pet):
        self.text = text
        lines = text.splitlines()[:2]
        self.resize(min(296, max(self.fontMetrics().horizontalAdvance(s) for s in lines) + 36),
                    23 + 20 * len(lines))
        area = screen_at(pet.foot).availableGeometry()
        box = pet.geometry()
        y = box.top() - self.height() + (24 if not pet.badge else 0)
        if y < area.top():
            y = box.bottom() + 6
        self.move(fit_window(QPoint(pet.foot.x() - self.width() // 2, y), self.size(), area))
        self.show()
        self.raise_()
        self.update()
        self.timeout.start(4000)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -4)
        painter.setBrush(QColor(69, 43, 30, 28))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect.translated(0, 2), 15, 15)
        painter.setPen(QColor("#E5D8C9"))
        painter.setBrush(QColor("#FFFCF6"))
        painter.drawRoundedRect(rect, 15, 15)
        painter.setPen(QColor("#593A31"))
        painter.drawText(rect, CENTER, self.text)
        painter.end()


class Pet(QWidget):
    tapped = Signal()
    double = Signal()
    menu = Signal(QPoint)
    lifted = Signal()
    dropped = Signal()
    skip = Signal()
    zoom = Signal(int)

    def __init__(self, prefs):
        super().__init__(None, FLAGS)
        self.prefs = prefs
        self.foot = QPoint()
        self.clip = None
        self.action = ""
        self.frame = 0
        self.mirror = False
        self.badge = ""
        self.badge_rect = QRect()
        self.dragging = False
        self.press_point = None
        self.ignore_release = False
        self.landed = 0
        self.through = False
        self.wheel_delta = 0
        self.tilt = (0., 0.)
        self.motion = Motion()
        self.paws = QTimer(self, interval=16)
        self.paws.timeout.connect(self.advance_paws)
        self.setAttribute(A.WA_TranslucentBackground)
        self.setAttribute(A.WA_ShowWithoutActivating)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setWindowTitle("一二与布布")
        self.click = QTimer(self, singleShot=True)
        self.click.timeout.connect(self.tapped.emit)
        self.animation = QTimer(self, singleShot=True)
        self.animation.timeout.connect(self.next_frame)
        self.bounce = QTimer(self, interval=16)
        self.bounce.timeout.connect(self.update)
        self.apply_flags()
        self.reposition()

    @property
    def visiting(self):
        return self.action in VISITOR_ART

    def apply_flags(self):
        visible = self.isVisible()
        flags = FLAGS
        if self.prefs.top:
            flags |= W.WindowStaysOnTopHint
        if self.through:
            flags |= W.WindowTransparentForInput | W.WindowDoesNotAcceptFocus
        self.setWindowFlags(flags)
        if visible:
            self.show()
            self.layout_at(self.foot)

    def limits(self, screen):
        # Relative positions use the single-bear footprint, including during a visit.
        area = screen.availableGeometry()
        height = self.prefs.size
        return area.adjusted(round(height * .58) + 20, height + 46, -round(height * .58) - 19, -19)

    def reposition(self):
        selected = next((s for s in QGuiApplication.screens() if s.name() == self.prefs.screen),
                        QGuiApplication.primaryScreen())
        rect = self.limits(selected)
        self.layout_at(QPoint(rect.left() + round((rect.width()-1) * self.prefs.x),
                              rect.top() + round((rect.height()-1) * self.prefs.y)), selected)

    def remember(self):
        screen = screen_at(self.foot)
        rect = self.limits(screen)
        self.prefs.screen = screen.name()
        self.prefs.x = (self.foot.x() - rect.left()) / max(1, rect.width() - 1)
        self.prefs.y = (self.foot.y() - rect.top()) / max(1, rect.height() - 1)

    def layout_at(self, foot, screen=None):
        screen = screen or screen_at(foot)
        rect = self.limits(screen)
        self.foot = QPoint(bounded(foot.x(), rect.left(), rect.right()),
                           bounded(foot.y(), rect.top(), rect.bottom()))
        h = self.prefs.size
        w = round(h * (1.9 if self.visiting else 1.35))
        height = round(h * (1.1 if self.visiting else 1)) + 50
        size = QSize(w, height)
        pos = self.foot - QPoint(w // 2, height - 7)
        self.setGeometry(QRect(fit_window(pos, size, screen.availableGeometry()), size))

    def play(self, action, clip, *, mirror=False, force=False):
        if not force and (action, clip, mirror) == (self.action, self.clip, self.mirror):
            return
        same_base = not force and clip is self.clip and action in DESK | {"idle"} and self.action in DESK | {"idle"}
        self.action, self.clip, self.mirror = action, clip, mirror
        if same_base:
            self.update()
            return
        self.animation.stop()
        self.frame = 0
        self.layout_at(self.foot)
        self.schedule()
        self.update()

    def schedule(self):
        if self.clip and self.isVisible() and not self.prefs.reduced and len(self.clip.frames) > 1:
            delay = self.clip.delays[self.frame]
            if self.frame == 0 and self.action == "stool":
                delay += 3800 if self.prefs.role == "yier" else 4400
            self.animation.start(delay)

    def lean(self, x=0., y=0.):
        if self.tilt != (x, y):
            self.tilt = x, y
            self.update()

    def advance_paws(self):
        if not self.motion.moving(monotonic()):
            self.paws.stop()
        self.update()

    def reset_paws(self):
        self.paws.stop()
        self.motion = Motion()
        self.update()

    def next_frame(self):
        self.frame = (self.frame + 1) % len(self.clip.frames)
        self.update()
        self.schedule()

    def showEvent(self, event):
        self.schedule()

    def hideEvent(self, event):
        self.animation.stop()
        self.click.stop()
        self.bounce.stop()
        self.press_point = None
        self.dragging = False

    def set_badge(self, text):
        if self.badge != text:
            self.badge = text
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.setPen(Qt.PenStyle.NoPen)
        h = self.prefs.size
        center = self.width() // 2 if self.visiting else self.foot.x() - self.x()
        base = self.foot.y() - self.y()
        if self.visiting:
            base = self.height() - 7
        if self.clip:
            size = self.clip.fitted(QSize(self.width()-4, round(h * HEIGHT.get(self.action, 1))))
            width, height = size.width(), size.height()
            if self.bounce.isActive():
                t = min(1, (monotonic() - self.landed) / .3)
                height *= 1 - .12 * (1 - abs(2*t - 1)) ** 2
                if t == 1:
                    self.bounce.stop()
            if self.action != "picked":
                p.save()
                p.translate(center, base-1)
                p.scale(width*.48, h*.045)
                shade = QRadialGradient(0, 0, 1)
                shade.setColorAt(0, QColor(67, 42, 28, 57))
                shade.setColorAt(1, QColor(67, 42, 28, 0))
                p.setBrush(shade)
                p.drawEllipse(QRectF(-1, -1, 2, 2))
                p.restore()
            p.save()
            p.translate(center, base - (h * .08 if self.action == "picked" else 0))
            dx, dy = self.tilt
            if self.action in DESK:
                bounds = self.clip.bounds
                picture = self.clip.frames[self.frame]
                sx, sy = width/bounds.width(), height/bounds.height()
                target = QRectF(-width/2-bounds.x()*sx, -height-bounds.y()*sy,
                                picture.width()*sx, picture.height()*sy)
                draw_desk(p, target, picture, self.prefs.role, self.motion, monotonic(), self.tilt)
            else:
                p.rotate(8 * dx)
                p.scale(-1 if self.mirror else 1, 1. - .065 * dy)
                p.drawPixmap(QRectF(-width/2, -height, width, height), self.clip.frames[self.frame],
                             QRectF(self.clip.bounds))
            p.restore()
        else:
            p.setBrush(QColor("#FFF5E6"))
            p.drawRoundedRect(self.rect().adjusted(10, 45, -10, -10), 18, 18)
            p.setPen(QColor("#663C30"))
            p.drawText(self.rect(), CENTER, "缺少待机素材\n右键打开菜单")
        self.badge_rect = QRect()
        if self.badge and not self.visiting:
            p.setFont(font(12, QFont.Weight.DemiBold))
            w = p.fontMetrics().horizontalAdvance(self.badge) + 26
            left = bounded(center - w//2, 2, self.width()-w-2)
            self.badge_rect = QRect(left, 7, w, 28)
            p.setBrush(QColor(65, 48, 42, 238))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(self.badge_rect, 14, 14)
            p.setPen(QColor("#FFF7E9"))
            p.drawText(self.badge_rect, CENTER, self.badge)
        p.end()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and not self.dragging:
            self.wheel_delta += event.angleDelta().y()
            if abs(self.wheel_delta) >= 120:
                self.zoom.emit(1 if self.wheel_delta > 0 else -1)
                self.wheel_delta = 0
            event.accept()
        else:
            event.ignore()

    def mousePressEvent(self, event):
        self.ignore_release = False
        pt = event.globalPosition().toPoint()
        if event.button() == Qt.MouseButton.RightButton:
            self.click.stop()
            self.menu.emit(pt)
        elif event.button() == LEFT:
            self.press_point = pt
            self.offset = self.foot - pt

    def mouseMoveEvent(self, event):
        if self.press_point is None or not event.buttons() & LEFT:
            return
        pt = event.globalPosition().toPoint()
        if not self.dragging and (pt - self.press_point).manhattanLength() > 6:
            self.dragging = True
            self.click.stop()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.lifted.emit()
        if self.dragging:
            self.layout_at(pt + self.offset, screen_at(pt))

    def mouseReleaseEvent(self, event):
        if event.button() != LEFT:
            return
        self.press_point = None
        if self.dragging:
            self.dragging = False
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.remember()
            self.dropped.emit()
            if not self.prefs.reduced:
                self.landed = monotonic()
                self.bounce.start()
        elif not self.ignore_release:
            if self.visiting:
                self.skip.emit()
            elif self.badge_rect.contains(event.position().toPoint()):
                self.double.emit()
            else:
                self.click.start(QApplication.doubleClickInterval())
        self.ignore_release = False

    def mouseDoubleClickEvent(self, event):
        if event.button() == LEFT:
            self.ignore_release = True
            self.click.stop()
            if self.visiting:
                self.skip.emit()
            else:
                self.double.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.skip.emit()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        event.accept()
        QApplication.quit()
