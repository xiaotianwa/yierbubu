"""A small, non-modal companion panel with focus, play and preference pages."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractButton, QButtonGroup, QComboBox, QDialog, QFrame, QHBoxLayout,
    QLabel, QMenu, QPushButton, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from . import NAME, ROLES, SIZES
from .activity import UP, DOWN
from .art import DESK
from .desk import draw_desk
from .model import BREAK, BREAKS, DONE, FOCUS, INTERVALS, POSES, READY
from .style import ACCENT, INK, icon
from .surfaces import A, CENTER, FLAGS, W, fit_window, font, screen_at
from .windows import startup_enabled

BOLD = QFont.Weight.DemiBold
MID = Qt.AlignmentFlag.AlignVCenter
LEFT = MID | Qt.AlignmentFlag.AlignLeft
RIGHT = MID | Qt.AlignmentFlag.AlignRight
HAND = Qt.CursorShape.PointingHandCursor


def row(parent=None, gap=8, pad=0):
    box = QHBoxLayout(parent)
    box.setContentsMargins(pad, pad, pad, pad)
    box.setSpacing(gap)
    return box


def column(parent, gap=12, pad=0):
    box = QVBoxLayout(parent)
    box.setContentsMargins(pad, pad, pad, pad)
    box.setSpacing(gap)
    return box


def label(text, name=""):
    widget = QLabel(text)
    widget.setObjectName(name)
    return widget


def button(text, handler, name="", height=38, glyph="", color=INK):
    b = QPushButton(text)
    b.setAutoDefault(False)
    b.setObjectName(name)
    b.setMinimumWidth(0)
    b.setFixedHeight(height)
    b.setCursor(HAND)
    if glyph:
        b.setIcon(icon(glyph, color))
        b.setIconSize(QSize(18, 18))
    b.clicked.connect(lambda: handler())
    return b


class IntervalBox(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#866758"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.translate(self.width() - 15, self.height() // 2)
        p.drawLine(-4, -2, 0, 2)
        p.drawLine(0, 2, 4, -2)
        p.end()


class Switch(QAbstractButton):
    def __init__(self, title, handler):
        super().__init__()
        self.setCheckable(True)
        self.setText(title)
        self.setAccessibleName(title)
        self.setFixedHeight(32)
        self.setCursor(HAND)
        self.clicked.connect(handler)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(INK if self.isEnabled() else "#AF9D93"))
        p.drawText(self.rect(), LEFT, self.text())
        x = self.width() - 35
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#C95435" if self.isChecked() else "#D8CBC0"))
        p.drawRoundedRect(x, 6, 35, 20, 10, 10)
        p.setBrush(QColor("white"))
        p.drawEllipse(x + (18 if self.isChecked() else 3), 9, 14, 14)
        if self.hasFocus():
            p.setPen(QPen(QColor(ACCENT), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 6, 6)
        p.end()


class ActivityMeter(QWidget):
    """Illustrative keycaps alternate sides; no mapping to actual keys."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(114)
        self.x = self.y = self.click = self.side = 0
        self.key_light = QTimer(self, singleShot=True, interval=170)
        self.mouse_light = QTimer(self, singleShot=True, interval=200)
        self.key_light.timeout.connect(self.update)
        self.mouse_light.timeout.connect(self.update)

    def signal(self, pulse, click, x, y):
        self.x, self.y = x, y
        if pulse:
            self.side ^= 1
            self.key_light.start()
        if click:
            self.click = click
            self.mouse_light.start()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        sky = QLinearGradient(0, 0, 344, 114)
        sky.setColorAt(0, QColor("#FFE6CF"))
        sky.setColorAt(1, QColor("#F9D7C4"))
        p.setBrush(sky)
        p.drawRoundedRect(self.rect(), 18, 18)
        p.setBrush(QColor("#BC816B"))
        p.drawRoundedRect(25, 26, 203, 70, 13, 13)
        p.setBrush(QColor("#E9A991"))
        p.drawRoundedRect(25, 21, 203, 70, 13, 13)
        for r in range(3):
            for k in range(9):
                if r == 2 and 3 <= k <= 6:
                    continue
                active = self.key_light.isActive() and r == 1 and k == (2 if self.side else 6)
                p.setBrush(QColor("#CD4F2A" if active else "#FFFDF5"))
                p.drawRoundedRect(34+21*k, 30+r*18+2*int(active), 101 if (r,k)==(2,2) else 17, 14, 4, 4)
        p.translate(283+13*self.x, 56+10*self.y)
        p.setBrush(QColor("#BD8470"))
        p.drawRoundedRect(-23, -31, 46, 70, 22, 22)
        p.setBrush(QColor("#FFFCF1"))
        p.drawRoundedRect(-23, -35, 46, 70, 22, 22)
        if self.mouse_light.isActive():
            p.setBrush(QColor("#ED845A"))
            for bit, x in ((1, -19), (2, 2)):
                if self.click & bit:
                    p.drawRoundedRect(x, -27, 17, 24, 8, 8)
            if self.click & 4:
                p.drawRoundedRect(-7, -29, 14, 24, 7, 7)
            if self.click & (UP | DOWN):
                direction = -1 if self.click & UP else 1
                p.setPen(QPen(QColor("#A34527"), 3))
                p.drawLine(31, -8*direction, 31, 8*direction)
                for x in (26, 36):
                    p.drawLine(x, 2*direction, 31, 8*direction)
        p.setPen(QPen(QColor("#D8AA93"), 2))
        p.drawLine(0, -35, 0, -4)
        p.setBrush(QColor("#D46E4B"))
        p.drawRoundedRect(-3, -24, 6, 13, 3, 3)
        icon("paw", "#DF987A").paint(p, -8, 6, 16, 16)
        p.end()


class Scene(QWidget):
    """A landscape drawn behind the actual GIF, with a stable timer baseline."""
    def __init__(self, profile, library, companion=False):
        super().__init__()
        self.profile, self.library = profile, library
        self.companion = companion
        self.clip = None
        self.frame = 0
        self.anim = QTimer(self, singleShot=True)
        self.anim.timeout.connect(self.advance)
        self.setFixedHeight(128 if companion else 150)

    def refresh(self):
        prefs, timer = self.profile.prefs, self.profile.timer
        action = prefs.pose
        if prefs.sleeping:
            action = "sleep"
        elif timer.phase == DONE:
            action = "celebrate"
        elif timer.phase == BREAK or timer.paused:
            action = "rest"
        elif timer.phase == FOCUS:
            action = "working"
        self.desk = action in DESK
        current = self.library.get(prefs.role, action) or self.library.get(prefs.role, "idle")
        if current is not self.clip or prefs.reduced:
            self.frame = 0
            self.clip = current
            self.anim.stop()
        if current and not self.anim.isActive() and self.isVisible() and not prefs.reduced:
            self.anim.start(current.delays[self.frame] + (3300 if action == "stool" and not self.frame else 0))
        self.update()

    def showEvent(self, event):
        self.refresh()

    def hideEvent(self, event):
        self.anim.stop()

    def advance(self):
        self.frame = (self.frame+1) % len(self.clip.frames)
        self.refresh()

    def landscape(self, p, w, h, green):
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 20, 20)
        p.setClipPath(path)
        sky = QLinearGradient(0, 0, 0, h)
        sky.setColorAt(0, QColor("#DDF0DB" if green else "#FFE0C9"))
        sky.setColorAt(1, QColor("#F4F3DB" if green else "#FFF1D6"))
        p.fillPath(path, sky)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 253, 240, 170))
        for x, y, scale in [(w-153, 34, .8), (w-42, 50, .65)]:
            p.save()
            p.translate(x, y)
            p.scale(scale, scale)
            p.drawRoundedRect(0, 0, 54, 14, 7, 7)
            p.drawEllipse(10, -10, 20, 20)
            p.drawEllipse(23, -17, 26, 26)
            p.restore()
        p.setBrush(QColor("#FFBA55"))
        p.drawEllipse(QPointF(w-41, 26), 12, 12)
        p.setBrush(QColor("#BDDBAA" if green else "#F6C297"))
        p.drawEllipse(w-175, h-41, 246, 95)
        p.setBrush(QColor("#9AC48F" if green else "#EEA37F"))
        p.drawEllipse(w-240, h-23, 350, 66)
        p.setBrush(QColor(103, 57, 28, 40))
        p.drawEllipse(w-130, h-21, 97, 10)
        for x, y, size in ((w-26,h-34,4), (w-153,h-22,3), (w-17,h-18,2)):
            p.save()
            p.translate(x, y)
            p.setBrush(QColor("#FFFBE3"))
            for _ in range(5):
                p.drawEllipse(QPointF(0, -size), size*.64, size*.8)
                p.rotate(72)
            p.setBrush(QColor("#F69A43"))
            p.drawEllipse(QPointF(), size*.62, size*.62)
            p.restore()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        prefs, timer = self.profile.prefs, self.profile.timer
        role = ROLES[prefs.role]
        green = timer.phase == BREAK or self.companion
        self.landscape(p, w, h, green)
        if self.clip:
            size = self.clip.fitted(QSize(122, h-43))
            target = QRectF(w-83-size.width()/2, h-size.height()-16, size.width(), size.height())
            if self.desk:
                side = h - 36
                draw_desk(p, QRectF(w-83-side/2, h-side-13, side, side), self.clip.frames[self.frame], prefs.role)
            else:
                p.drawPixmap(target, self.clip.frames[self.frame], QRectF(self.clip.bounds))
        p.setPen(QColor("#425C39" if green else "#8C4428"))
        p.setFont(font(13, BOLD))
        if self.companion:
            status = "正在睡觉" if prefs.sleeping else "今天也在一起"
            p.drawText(QRect(20, 15, 180, 24), LEFT, status)
            p.setFont(font(31, QFont.Weight.Bold))
            p.setPen(QColor(INK))
            p.drawText(QRect(18, 38, 170, 47), LEFT, role)
            icon("heart", ACCENT).paint(p, 20, 96, 17, 17)
            p.setFont(font(13, BOLD))
            p.drawText(QRect(43, 92, 152, 24), LEFT, f"亲密度  {self.profile.journal.bond}")
        else:
            status = f"{role}陪你专注" if timer.phase == READY else timer.label
            p.drawText(QRect(21, 17, 185, 23), LEFT, status)
            p.setFont(font(53, BOLD, "Segoe UI"))
            p.setPen(QColor(INK))
            digits = f"{prefs.minutes:02}:00" if timer.phase == READY else timer.display
            p.drawText(QRect(17, 37, 185, 69), LEFT, digits)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 180))
            p.drawRoundedRect(22, 117, 131, 6, 3, 3)
            ratio = 1 - timer.remaining / max(1, timer.duration) if timer.phase != READY else 0
            p.setBrush(QColor("#699266" if green else "#D56743"))
            p.drawRoundedRect(22, 117, max(6, round(131*ratio)), 6, 3, 3)
        p.end()


class Panel(QDialog):
    command = Signal(str, object)

    def __init__(self, profile, library):
        super().__init__(None, FLAGS | W.WindowStaysOnTopHint)
        self.profile = profile
        self.keyboard_available = True
        self.wheel_available = True
        self.motion_paused = False
        self.demo = QTimer(self, interval=240)
        self.demo.timeout.connect(self.next_demo)
        self.setWindowTitle(NAME)
        self.setAttribute(A.WA_TranslucentBackground)
        self.setFixedSize(394, 538)
        self.focus_scene = Scene(profile, library)
        self.companion_scene = Scene(profile, library, True)
        self.custom = profile.prefs.minutes not in (25, 45, 60)
        self._drag = None
        outer = column(self, gap=14, pad=25)
        header = row()
        paw = QLabel()
        paw.setPixmap(icon("paw", ACCENT, 23).pixmap(QSize(23, 23), self.devicePixelRatioF()))
        header.addWidget(paw)
        header.addWidget(label(NAME, "title"))
        header.addStretch()
        close = button("", self.hide, "close", 28, "close")
        close.setFixedWidth(28)
        close.setToolTip("关闭面板  Esc")
        close.setAccessibleName("关闭面板")
        header.addWidget(close)
        outer.addLayout(header)
        tabs = QFrame(objectName="tabs")
        nav = row(tabs, gap=3, pad=4)
        self.pages = QStackedWidget()
        self.group = QButtonGroup(self)
        for i, (text, glyph) in enumerate([("专注", "focus"), ("陪伴", "heart"), ("键鼠", "keyboard"), ("设置", "settings")]):
            b = button(" " + text, lambda n=i: self.select(n), "tab", 35, glyph)
            b.setCheckable(True)
            self.group.addButton(b, (0, 1, 3, 2)[i])
            nav.addWidget(b, 1)
        outer.addWidget(tabs)
        self.make_focus()
        self.make_companion()
        self.make_settings()
        self.make_activity()
        outer.addWidget(self.pages, 1)
        self.select(0)

    def page(self, gap=12):
        page = QWidget()
        self.pages.addWidget(page)
        return column(page, gap=gap)

    def make_focus(self):
        body = self.page(13)
        body.addWidget(self.focus_scene)
        title = row()
        self.heading = label("专注时长", "section")
        self.detail = label("完成后可休息 5 分钟", "muted")
        title.addWidget(self.heading)
        title.addStretch()
        title.addWidget(self.detail)
        body.addLayout(title)

        self.options = QStackedWidget()
        self.options.setFixedHeight(39)
        body.addWidget(self.options)
        presets = QWidget()
        choices = row(presets, gap=7)
        self.durations = {}
        for value in (25, 45, 60):
            b = button(f"{value} 分钟", lambda n=value: self.set_duration(n))
            b.setCheckable(True)
            self.durations[value] = b
            choices.addWidget(b, 1)
        choices.addWidget(button("自定义", self.edit_duration), 1)
        custom = QWidget()
        edit = row(custom)
        self.spin = QSpinBox()
        self.spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.spin.setRange(1, 180)
        self.spin.setAlignment(CENTER)
        self.spin.setSuffix(" 分钟")
        self.spin.setFixedHeight(37)
        self.spin.valueChanged.connect(lambda n: self.command.emit("minutes", n))
        self.spin.setAccessibleName("自定义专注分钟数")
        edit.addWidget(button("−", self.spin.stepDown), 1)
        edit.addWidget(self.spin, 3)
        edit.addWidget(button("＋", self.spin.stepUp), 1)
        edit.addWidget(button("预设", lambda: self.set_duration(25), "link"), 2)
        self.message = label("", "muted")
        self.message.setAlignment(CENTER)
        self.message.setStyleSheet("background:#F6EEE4; border-radius:10px; color:#725346;")
        for widget in (presets, custom, self.message):
            self.options.addWidget(widget)
        actions = row()
        self.main = button(" 开始专注", self.primary, "primary", 47, "start", "#FFFFFF")
        self.secondary = button("", self.secondary_action, height=47)
        self.later = button("稍后", lambda: self.command.emit("reset", None), height=47)
        actions.addWidget(self.main, 5)
        actions.addWidget(self.secondary, 3)
        actions.addWidget(self.later, 2)
        body.addLayout(actions)
        body.addStretch()
        stats = QFrame(objectName="card")
        stats.setFixedHeight(63)
        totals = row(stats, gap=12, pad=11)
        self.stats = []
        for i, (glyph, text) in enumerate([("focus", "今日完成"), ("clock", "专注时长")]):
            if i:
                line = QFrame(objectName="line")
                line.setFixedSize(1, 26)
                totals.addWidget(line)
            symbol = QLabel()
            symbol.setPixmap(icon(glyph, "#AC6952", 19).pixmap(QSize(19, 19), self.devicePixelRatioF()))
            totals.addWidget(symbol)
            totals.addWidget(label(text, "muted"))
            number = label("", "section")
            number.setAlignment(RIGHT)
            self.stats.append(number)
            totals.addWidget(number, 1)
        body.addWidget(stats)

    def edit_duration(self):
        self.custom = True
        self.sync()
        self.spin.setFocus()
        self.spin.selectAll()

    def set_duration(self, n):
        self.custom = False
        self.command.emit("minutes", n)

    def primary(self):
        self.spin.interpretText()
        phase = self.profile.timer.phase
        self.command.emit({READY: "focus", DONE: "break"}.get(phase, "pause"), None)

    def secondary_action(self):
        self.command.emit("focus" if self.profile.timer.phase == DONE else "reset", None)

    def make_companion(self):
        body = self.page(8)
        body.addWidget(self.companion_scene)
        pick = row()
        pick.addWidget(label("常驻角色", "section"))
        pick.addStretch()
        self.roles = {}
        for key, title in ROLES.items():
            b = button(title, lambda r=key: self.command.emit("role", r), height=34)
            b.setFixedWidth(91)
            b.setCheckable(True)
            pick.addWidget(b)
            self.roles[key] = b
        body.addLayout(pick)
        poses = row()
        poses.addWidget(label("待机姿势", "section"))
        poses.addStretch()
        self.poses = {}
        for key, text in POSES.items():
            b = button(text, lambda k=key: self.command.emit("pose", k), height=32)
            b.setFixedWidth(54)
            b.setCheckable(True)
            poses.addWidget(b)
            self.poses[key] = b
        body.addLayout(poses)
        body.addWidget(label("一起玩", "section"))
        self.play = []
        for group in ((("送爱心", "gift", "heart"), ("弹吉他", "music", "note")),
                      (("吃点心", "snack", "tea"), ("动作库", "gallery", "star"))):
            actions = row()
            for title, key, glyph in group:
                b = button(" " + title, self.gallery if key == "gallery" else lambda k=key: self.command.emit("play", k),
                           height=39, glyph=glyph, color=ACCENT)
                actions.addWidget(b, 1)
                self.play.append(b)
            body.addLayout(actions)
        body.addStretch()
        self.sleep = button("", lambda: self.command.emit("sleep", None), height=43)
        body.addWidget(self.sleep)

    def gallery(self):
        menu = QMenu(self)
        for title, action in [("随机播放一次", "random"), ("挥挥手", "wave"), ("跳个舞", "celebrate"),
                              ("荡秋千", "swing"), ("骑滑板车", "scooter"), ("送玫瑰", "flower"),
                              ("躲进胡萝卜", "play"), ("小牛蹦跳", "jump"), ("换背带裤", "overalls"),
                              ("穿上头套", "costume"), ("原地踏步", "exercise"), ("委屈一下", "sad"), ("特别才艺", "fun")]:
            menu.addAction(title).setData(action)
        pick = menu.exec(self.play[-1].mapToGlobal(self.play[-1].rect().bottomLeft()))
        if pick:
            self.command.emit("play", pick.data())
        menu.deleteLater()

    def make_activity(self):
        body = self.page(8)
        heading = row()
        heading.addWidget(label("键鼠同步", "section"))
        self.status = label("", "muted")
        heading.addWidget(self.status)
        heading.addStretch()
        self.show_demo = button("演示动作", self.toggle_demo, height=30)
        heading.addWidget(self.show_demo)
        body.addLayout(heading)
        self.meter = ActivityMeter()
        body.addWidget(self.meter)
        box = QFrame(objectName="card")
        controls = column(box, gap=6, pad=14)
        self.motion = {}
        for key, title in (("keyboard", "打字时，跟着敲键盘"), ("follow", "移动鼠标时，朝同一方向探身"),
                           ("clap", "点击拍爪，按住和滚轮也跟随")):
            switch = Switch(title, lambda enabled, k=key: self.command.emit(k, enabled))
            self.motion[key] = switch
            controls.addWidget(switch)
        body.addWidget(box)
        self.explain = label("", "muted")
        self.explain.setWordWrap(True)
        self.explain.setFixedHeight(44)
        body.addWidget(self.explain)
        body.addStretch()
        note = label("只感知键盘活动，不读取或保存按键内容。", "muted")
        note.setAlignment(CENTER)
        body.addWidget(note)

    def toggle_demo(self):
        if self.demo.isActive():
            self.stop_demo()
            return
        p = self.profile.prefs
        self.samples = []
        if p.keyboard:
            self.samples.extend([(True, 0, 0, 0)] * 4)
        if p.follow:
            self.samples.extend((False, 0, x, 0) for x in (-.55, -1., 0., .55, 1., 0.))
        if p.clap:
            self.samples.extend((False, n, 0, 0) for n in (1, 0, 2, 0, 4, 0, UP, 0, DOWN, 0))
        self.demo.start()
        self.sync_activity()
        self.next_demo()

    def next_demo(self):
        if not self.samples:
            self.stop_demo()
            return
        self.command.emit("demo", self.samples.pop(0))

    def stop_demo(self):
        if self.demo.isActive():
            self.demo.stop()
            self.command.emit("demo", None)
            self.sync_activity()

    def hideEvent(self, event):
        self.stop_demo()
        super().hideEvent(event)

    def sync_activity(self):
        p, timer = self.profile.prefs, self.profile.timer
        for name, switch in self.motion.items():
            switch.setChecked(getattr(p, name))
        if p.quiet or p.reduced:
            state, note = "已暂停", "关闭「勿扰模式」和「减少动画」后，键鼠联动会自动恢复。"
        elif self.motion_paused:
            state, note = "已暂停", "退出全屏或演示状态后，键鼠联动会自动恢复。"
        elif p.sleeping or timer.phase not in (READY, FOCUS) or timer.paused:
            state, note = "已暂停", "小熊休息中，恢复待机或专注后会继续联动。"
        elif not any(s.isChecked() for s in self.motion.values()):
            state, note = "已关闭", "打开上方任一开关，就能在这里试试联动。"
        elif self.demo.isActive():
            state, note = "演示中", "正在预览已开启的动作。演示结束后会恢复实时同步。"
        elif not self.keyboard_available:
            state, note = "键盘不可用", "没有收到系统的键盘通知，请重新开启键盘联动。"
        elif not self.wheel_available:
            state, note = "滚轮不可用", "鼠标按键仍可使用。请重新开启点击联动，再试试滚动。"
        else:
            state, note = "已开启", "打字、点击或滚动试试。想让键鼠一直显示，可在「陪伴 → 待机姿势」选「桌前」。"
        self.status.setText(state)
        self.explain.setText(note)
        self.show_demo.setText("停止演示" if self.demo.isActive() else "演示动作")
        self.show_demo.setEnabled(state not in ("已暂停", "已关闭"))

    def indicate(self, pulse, click, x, y):
        self.meter.signal(pulse, click, x, y)

    def make_settings(self):
        body = self.page(6)
        sizes = row()
        sizes.addWidget(label("桌宠大小", "section"))
        sizes.addStretch()
        self.sizes = {}
        for n, text in zip(SIZES, ("小", "中", "大")):
            b = button(text, lambda value=n: self.command.emit("size", value), height=34)
            b.setCheckable(True)
            b.setFixedWidth(60)
            b.setToolTip(f"{n} 像素")
            sizes.addWidget(b)
            self.sizes[n] = b
        body.addLayout(sizes)
        box = QFrame(objectName="card")
        controls = column(box, gap=2, pad=10)
        self.switches = {}
        for key1, title1, key2, title2 in [
            ("top", "保持置顶", "through", "鼠标穿透"),
            ("visits", "偶尔来访", "roam", "桌面漫步"),
            ("bubbles", "日常气泡", "quiet", "勿扰模式"),
            ("reduced", "减少动画", "startup", "开机启动"),
        ]:
            line = row(gap=23)
            for key, title in ((key1, title1), (key2, title2)):
                switch = Switch(title, lambda enabled, k=key: self.command.emit(k, enabled))
                self.switches[key] = switch
                line.addWidget(switch, 1)
            controls.addLayout(line)
        body.addWidget(box)
        options = row(gap=12)
        options.addWidget(label("休息时长"))
        self.breaks = IntervalBox()
        self.breaks.setFixedSize(100, 33)
        self.breaks.setAccessibleName("休息时长")
        for m in BREAKS:
            self.breaks.addItem(f"{m} 分钟")
        self.breaks.activated.connect(lambda i: self.command.emit("break_minutes", BREAKS[i]))
        options.addWidget(self.breaks)
        self.switches["antics"] = Switch("随机动作", lambda state: self.command.emit("antics", state))
        options.addWidget(self.switches["antics"], 1)
        body.addLayout(options)
        self.switches["through"].setToolTip("托盘左键或重新运行程序可恢复鼠标交互")
        self.switches["quiet"].setToolTip("关闭来访、漫步、提醒和自动气泡")
        self.switches["visits"].setToolTip("专注完成、轻抚三次或晚间哄睡时，伙伴有机会来访")
        self.switches["reduced"].setToolTip("只显示静态姿势，关闭漫步与来访")
        body.addWidget(label("定时提醒", "section"))
        self.intervals = {}
        line = row(gap=10)
        for key, title in (("water", "喝水"), ("stretch", "活动")):
            line.addWidget(label(title))
            cb = IntervalBox()
            cb.setAccessibleName(title + "间隔")
            cb.setFixedHeight(35)
            for m in INTERVALS:
                cb.addItem(f"{m} 分钟" if m else "关闭", m)
            cb.activated.connect(lambda i, k=key: self.command.emit(k, INTERVALS[i]))
            line.addWidget(cb, 1)
            self.intervals[key] = cb
        body.addLayout(line)
        body.addWidget(label("只在清醒、空闲时提醒，错过的提醒不补发。", "muted"))
        body.addStretch()
        body.addWidget(button(" 回到主屏右下角", lambda: self.command.emit("home", None),
                              height=38, glyph="home"))

    def select(self, page):
        if page != 3:
            self.stop_demo()
        self.pages.setCurrentIndex(page)
        for n, glyph in enumerate(("focus", "heart", "settings", "keyboard")):
            tab = self.group.button(n)
            tab.setChecked(n == page)
            tab.setIcon(icon(glyph, ACCENT if n == page else "#836E60"))
        self.sync()

    def sync(self, through=False, tray=True):
        prefs, timer, journal = self.profile.prefs, self.profile.timer, self.profile.journal
        if self.pages.currentIndex() == 0:
            self.focus_scene.refresh()
            self.stats[0].setText(f"{journal.rounds} 轮")
            self.stats[1].setText(f"{journal.minutes} 分")
            if self.spin.value() != prefs.minutes:
                self.spin.blockSignals(True)
                self.spin.setValue(prefs.minutes)
                self.spin.blockSignals(False)
            for n, b in self.durations.items():
                b.setChecked(n == prefs.minutes)
            self.secondary.setVisible(timer.phase != READY)
            self.later.setVisible(timer.phase == DONE)
            self.options.setCurrentIndex(int(self.custom) if timer.phase == READY else 2)
            if timer.phase == READY:
                title, sub, action, glyph = "专注时长", f"完成后可休息 {prefs.break_minutes} 分钟", "开始专注", "start"
            elif timer.phase == DONE:
                title, sub = "这一轮完成啦", f"已专注 {timer.duration//60} 分钟"
                action, glyph = f"休息 {prefs.break_minutes} 分钟", "tea"
                self.message.setText("起身走走，让眼睛也歇一会儿吧。")
                self.secondary.setText("新一轮")
            else:
                pause = timer.paused
                focus = timer.phase == FOCUS
                title = ("专注" if focus else "休息") + ("已暂停" if pause else "进行中")
                sub = f"共 {timer.duration//60} 分钟"
                action, glyph = ("继续", "start") if pause else ("暂停", "pause")
                self.secondary.setText("取消专注" if focus else "结束休息")
                message = "关掉面板，桌宠仍会为你计时。" if focus else "放松肩膀，看看窗外吧。"
                self.message.setText("计时停在这里，准备好再继续。" if pause else message)
            self.heading.setText(title)
            self.detail.setText(sub)
            self.main.setText(" " + action)
            self.main.setIcon(icon(glyph, "#FFFFFF"))
        elif self.pages.currentIndex() == 1:
            self.companion_scene.refresh()
            for role, b in self.roles.items():
                b.setChecked(prefs.role == role)
            for key, b in self.poses.items():
                b.setChecked(prefs.pose == key)
            for b in self.play:
                b.setEnabled(not prefs.sleeping and timer.phase == READY)
            self.sleep.setEnabled(timer.phase == READY)
            self.sleep.setText(" " + (("唤醒" if prefs.sleeping else "哄睡") + ROLES[prefs.role]
                                      if timer.phase == READY else "本轮结束后再哄睡"))
            self.sleep.setIcon(icon("sun" if prefs.sleeping else "moon", ACCENT))
        elif self.pages.currentIndex() == 3:
            self.sync_activity()
        else:
            self.breaks.setCurrentIndex(BREAKS.index(prefs.break_minutes))
            for n, b in self.sizes.items():
                b.setChecked(n == prefs.size)
            for key, switch in self.switches.items():
                if key == "through":
                    switch.setEnabled(tray or through)
                    switch.setChecked(through)
                elif key == "startup":
                    switch.setChecked(startup_enabled())
                else:
                    switch.setChecked(getattr(prefs, key))
            for name, cb in self.intervals.items():
                cb.setCurrentIndex(INTERVALS.index(getattr(prefs, name)))

    def reveal(self, page, pet):
        self.select(page)
        area = screen_at(pet.foot).availableGeometry()
        box = pet.geometry()
        x = box.left() - self.width()
        if x < area.left():
            x = box.right()
        pos = box.topLeft()
        pos.setX(x)
        pos.setY(box.bottom() - self.height() + 8)
        self.move(fit_window(pos, self.size(), area))
        self.show()
        self.raise_()
        self.activateWindow()
        self.group.button(page).setFocus(Qt.FocusReason.OtherFocusReason)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 62:
            self._drag = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            pt = event.globalPosition().toPoint()
            self.move(fit_window(pt-self._drag, self.size(), screen_at(pt).availableGeometry()))

    def mouseReleaseEvent(self, event):
        self._drag = None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        box = QRectF(self.rect()).adjusted(8, 6, -8, -10)
        for n in range(1, 9):
            p.setBrush(QColor(69, 40, 23, 10-n))
            p.drawRoundedRect(box.adjusted(-n, -n+2, n, n+2), 22+n, 22+n)
        p.setBrush(QColor("#FFFBF5"))
        p.setPen(QColor("#EFDFD1"))
        p.drawRoundedRect(box, 22, 22)
        p.end()
