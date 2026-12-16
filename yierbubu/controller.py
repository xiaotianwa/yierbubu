"""Coordinate the single pet, timer, short reactions, visits and desktop controls."""
from __future__ import annotations

import logging
import random
from datetime import datetime
from time import monotonic

from PySide6.QtCore import QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon, QWidget

from . import NAME, ROLES, SIZES
from . import windows
from .activity import Activity
from .art import Library
from .model import ACTIVE, BREAK, BREAKS, DONE, FOCUS, POSES, READY, VISITS, PatSequence, Profile
from .panel import Panel
from .style import icon
from .surfaces import Balloon, Pet, screen_at

PLAYFUL = ("play", "scooter", "jump", "overalls", "exercise", "run", "fun", "music",
           "flower", "heart", "wave")
GREETINGS = ("慢慢来，我陪着你。", "今天也要记得喝水呀。", "慢慢摸我三下试试看。",
             "把肩膀放松一点吧。", "忙完这一小步，就歇一歇。")


class Controller(QObject):
    def __init__(self, app: QApplication, path, library=None, with_tray=True):
        super().__init__(app)
        self.app, self.path = app, path
        self.profile = Profile.load(path)
        self.prefs, self.timer, self.journal = self.profile.prefs, self.profile.timer, self.profile.journal
        self.library = library or Library()
        if not self.library.get(self.prefs.role, "idle"):
            self.prefs.role = next((r for r in ROLES if self.library.get(r, "idle")), "yier")
        self.pet = Pet(self.prefs)
        self.balloon = Balloon()
        self.panel = Panel(self.profile, self.library)
        self.activity = Activity(app, self)
        self.activity.changed.connect(self.respond)
        self.feedback = None
        self.feedback_timeout = QTimer(self, singleShot=True)
        self.feedback_timeout.timeout.connect(self.end_feedback)
        self.allow_motion = True
        self.pats = PatSequence()
        self.effect = None
        self.until = 0
        self.locked = False
        self.walk_dir = 0
        self.walk_timer = QTimer(self, interval=33)
        self.walk_timer.timeout.connect(self.step)
        self.last_save = self.last_interaction = monotonic()
        self.next_idle = monotonic() + random.uniform(50, 90)
        self.next_chat = monotonic() + random.uniform(450, 750)
        self.reminders = {}
        for key in ("water", "stretch"):
            self.schedule(key)
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self.make_menu)
        self.tray = QSystemTrayIcon(self)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.tray_click)
        self.tray.messageClicked.connect(self.restore)
        self.update_icon()
        if with_tray and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.pet.tapped.connect(self.tap)
        self.pet.double.connect(lambda: self.open_panel(0))
        self.pet.menu.connect(self.open_menu)
        self.pet.skip.connect(self.stop_effect)
        self.pet.lifted.connect(self.lift)
        self.pet.dropped.connect(self.drop)
        self.pet.zoom.connect(self.zoom)
        self.panel.command.connect(self.command)
        self.panel.group.idClicked.connect(lambda _: self.sync_panel())
        self.tick_timer = QTimer(self, interval=250)
        self.tick_timer.timeout.connect(self.tick)
        self.session_window = QWidget()
        self.session = windows.SessionFilter(app, self.session_window, self.session_changed)
        self.app.aboutToQuit.connect(self.shutdown)
        self.app.commitDataRequest.connect(lambda _: self.save())
        self.app.screenAdded.connect(self.watch_screen)
        self.app.screenRemoved.connect(self.screen_changed)
        for screen in QGuiApplication.screens():
            self.watch_screen(screen)
        self.refresh()
        self.pet.show()
        self.sync_activity()
        self.tick_timer.start()
        if self.timer.paused:
            self.say("还留着上次的计时，双击可继续。")
        elif not path.exists() and self.library.get(self.prefs.role, "idle"):
            self.say("你好，我是" + ROLES[self.prefs.role] + "！\n双击专注，右键打开菜单。")

    @property
    def has_tray(self):
        return self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable()

    def watch_screen(self, screen):
        screen.availableGeometryChanged.connect(self.screen_changed)
        screen.geometryChanged.connect(self.screen_changed)

    def screen_changed(self, *_):
        self.stop_effect()
        self.balloon.hide()
        self.pet.reposition()
        if self.panel.isVisible():
            self.open_panel(self.panel.pages.currentIndex())

    def update_icon(self):
        clip = self.library.get(self.prefs.role, self.prefs.pose) or self.library.get(self.prefs.role, "idle")
        result = QIcon(clip.preview(128)) if clip else icon("paw")
        self.tray.setIcon(result)
        self.app.setWindowIcon(result)
        self.tray.setToolTip(f"{NAME}  ·  {ROLES[self.prefs.role]}")

    def save(self):
        try:
            self.profile.save(self.path)
            self.last_save = monotonic()
        except OSError:
            logging.exception("无法保存设置")
            self.last_save = monotonic()
            self.balloon.say("本次设置没能保存，请检查磁盘。", self.pet)

    def shutdown(self):
        self.activity.close()
        self.feedback_timeout.stop()
        self.tick_timer.stop()
        self.walk_timer.stop()
        self.tray.hide()
        self.save()

    def say(self, text):
        if (not self.prefs.quiet and not self.locked and self.pet.isVisible()
                and not self.pet.through and not windows.busy()):
            self.balloon.say(text, self.pet)

    def sync_panel(self):
        if self.panel.isVisible():
            self.panel.sync(self.pet.through, self.has_tray)

    def gesture_reset(self):
        self.pats.reset()
        self.pet.click.stop()
        self.last_interaction = monotonic()

    def base_action(self):
        if self.prefs.sleeping:
            return "sleep"
        if self.timer.paused or self.timer.phase == BREAK:
            return "rest"
        return "working" if self.timer.phase == FOCUS else self.prefs.pose

    def sync_activity(self):
        p = self.prefs
        on = (self.pet.isVisible() and self.allow_motion and not self.locked and not p.sleeping
              and not p.quiet and not p.reduced and not self.timer.paused
              and self.timer.phase in (READY, FOCUS))
        self.activity.configure(on and p.keyboard, on and p.follow, on and p.clap)
        if not on or self.effect or self.pet.dragging or self.menu.isVisible():
            self.panel.stop_demo()
            self.pet.lean()
            self.end_feedback()
        self.panel.keyboard_available = not on or not p.keyboard or self.activity.keys.registered
        self.panel.wheel_available = not on or not p.clap or self.activity.mouse.registered
        self.panel.motion_paused = self.locked or not self.allow_motion
        if self.panel.isVisible() and self.panel.pages.currentIndex() == 3:
            self.panel.sync_activity()

    def respond(self, pulse, click, x, y, *, demo=False):
        # Manual interactions always own the sprite. Activity never counts as a pat.
        if self.panel.demo.isActive() and not demo:
            return
        if self.pet.motion.held and self.pet.motion.held != self.activity.buttons:
            self.pet.motion.input(monotonic(), False, 0, self.activity.buttons)
            self.pet.paws.start()
            if not self.activity.buttons:
                self.feedback_timeout.start(1250)
        if (not any(self.activity.enabled) or self.effect or self.pet.dragging or self.menu.isVisible()
                or self.pet.press_point is not None or self.pet.click.isActive()):
            return
        if self.panel.isVisible() and self.panel.pages.currentIndex() == 3:
            self.panel.indicate(pulse, click, x, y)
        self.pet.lean(x, y)
        if click and not demo and not self.pet.through and self.pet.geometry().contains(QCursor.pos()):
            click = 0
        if not pulse and not click:
            return
        held = 0 if demo else self.activity.buttons
        self.feedback = "clap" if click or held else "typing"
        self.render_pet()
        self.pet.motion.input(monotonic(), pulse, click, held)
        self.pet.paws.start()
        if self.pet.motion.held:
            self.feedback_timeout.stop()
        else:
            self.feedback_timeout.start(1250)

    def end_feedback(self):
        if self.feedback:
            self.feedback_timeout.stop()
            self.feedback = None
            self.pet.reset_paws()
            self.render_pet()

    def badge(self):
        t = self.timer
        if t.phase == DONE:
            return "已完成 · 去休息"
        if t.phase in ACTIVE:
            return f"{t.label}  {t.display}"
        return ""

    def render_pet(self, force=False):
        action = "picked" if self.pet.dragging else (self.effect or self.feedback or self.base_action())
        clip = self.library.get(self.prefs.role, action)
        if not clip:
            action = "idle"
            clip = self.library.get(self.prefs.role, action)
        self.pet.play(action, clip, mirror=self.walk_dir > 0, force=force)
        self.pet.set_badge(self.badge())

    def refresh(self, force=False):
        self.sync_activity()
        self.render_pet(force)
        self.sync_panel()

    def react(self, action, seconds=None):
        clip = self.library.get(self.prefs.role, action)
        if not clip or self.pet.dragging:
            return False
        self.stop_walk()
        self.effect = action
        self.until = monotonic() + (seconds or clip.duration)
        self.refresh(force=True)
        return True

    def stop_effect(self):
        self.stop_walk()
        self.effect = None
        self.refresh()

    def clear(self):
        self.panel.stop_demo()
        self.end_feedback()
        self.pet.lean()
        self.gesture_reset()
        self.balloon.hide()
        self.stop_effect()

    def available(self):
        return (self.pet.isVisible() and not self.pet.through and not self.pet.dragging
                and not self.locked and not self.prefs.quiet and not self.panel.isVisible()
                and not self.menu.isVisible() and not windows.busy())

    def visit(self, kind, stamp):
        if (not kind or not self.prefs.visits or self.prefs.reduced or self.pet.visiting
                or not self.journal.allows(kind, stamp) or not self.available()):
            return False
        area = screen_at(self.pet.foot).availableGeometry()
        h = self.prefs.size
        if (area.width() < h*1.9 or area.height() < h*1.1 + 50
                or not all(self.library.get(role, "idle") for role in ROLES)):
            return False
        self.balloon.hide()
        if not self.react(kind, VISITS[kind]):
            return False
        self.pet.repaint()
        self.journal.mark(kind, stamp)
        self.save()
        return True

    def tap(self):
        stamp = datetime.now()
        if self.pet.visiting:
            self.stop_effect()
            return
        if self.prefs.sleeping:
            self.sleep()
            return
        self.last_interaction = monotonic()
        self.balloon.hide()
        self.journal.pat(stamp)
        eligible = self.timer.phase == READY and self.pats.add(self.last_interaction)
        if not eligible or not self.visit("hug", stamp):
            self.react("happy")
        self.save()

    def lift(self):
        self.clear()

    def drop(self):
        self.refresh()
        self.save()

    def zoom(self, delta):
        index = SIZES.index(self.prefs.size) + delta
        if 0 <= index < len(SIZES):
            self.command("size", SIZES[index])

    def sleep(self):
        if self.timer.phase != READY:
            return
        self.panel.hide()
        self.clear()
        self.prefs.sleeping = not self.prefs.sleeping
        if self.prefs.sleeping:
            stamp = datetime.now()
            event = self.journal.goodnight(stamp)
            self.save()
            if not self.visit(event, stamp) and not self.react("goodnight"):
                self.refresh()
        else:
            self.save()
            if not self.react("wake"):
                self.refresh()

    def switch(self, role):
        if role == self.prefs.role:
            self.sync_panel()
            return
        if role not in ROLES or not self.library.get(role, "idle"):
            self.say("缺少这只熊的待机图，暂时不能切换。")
            self.sync_panel()
            return
        self.library.get(role, self.base_action())
        self.clear()
        self.prefs.role = role
        self.refresh(force=True)
        self.update_icon()
        self.save()

    def start(self, phase):
        if self.timer.phase in ACTIVE or (phase == BREAK and self.timer.phase != DONE):
            return
        self.panel.hide()
        self.clear()
        self.prefs.sleeping = False
        self.timer.start(phase, self.prefs.minutes if phase == FOCUS else self.prefs.break_minutes, monotonic())
        self.refresh()
        self.save()

    def finish(self, phase):
        self.pats.reset()
        stamp = datetime.now()
        if phase == FOCUS:
            event = self.journal.complete(self.timer.duration, stamp)
            self.save()
            if self.visit(event, stamp):
                return
            if self.available() and not self.prefs.reduced:
                self.react("celebrate")
            message = "专注完成啦，休息一下吧。"
        else:
            message = "休息结束，准备好再出发。"
            self.save()
        self.refresh()
        if not self.pet.isVisible() and self.has_tray and not self.locked and not self.prefs.quiet:
            if not windows.busy():
                self.tray.showMessage(NAME, message, self.tray.icon(), 4000)
        elif not self.panel.isVisible() and not self.pet.dragging:
            self.say(message)

    def session_changed(self, blocked):
        self.locked = blocked
        self.clear()
        if blocked and self.timer.running:
            event = self.timer.toggle(monotonic())
            if event:
                self.finish(event)
            self.refresh()
            self.save()
        if not blocked:
            for name in self.reminders:
                self.schedule(name)
            if self.timer.paused:
                self.say("计时已暂停，双击可以继续。")

    def tick(self):
        now = monotonic()
        if self.pet.isVisible() and not self.locked:
            allowed = not windows.busy()
            if allowed != self.allow_motion:
                self.allow_motion = allowed
                self.sync_activity()
        if self.effect and now >= self.until:
            self.stop_effect()
        if self.timer.running:
            finished = self.timer.advance(now)
            if finished:
                self.finish(finished)
            else:
                before = self.pet.badge
                self.pet.set_badge(self.badge())
                if before != self.pet.badge and self.panel.isVisible() and self.panel.pages.currentIndex() == 0:
                    self.panel.focus_scene.update()
                if now - self.last_save >= 10:
                    self.save()
        stamp = datetime.now()
        if stamp.date().isoformat() != self.journal.day:
            self.journal.today(stamp)
            self.sync_panel()
            self.save()
        if self.pet.through and not self.has_tray:
            self.restore()
        if now >= min(self.next_idle, self.next_chat, *self.reminders.values()):
            self.idle(now, stamp)

    def schedule(self, key):
        interval = getattr(self.prefs, key)
        self.reminders[key] = monotonic() + interval*60 if interval else float("inf")

    def idle(self, now, stamp):
        idle = (self.timer.phase == READY and not self.prefs.sleeping and not self.effect and not self.feedback
                and now-self.last_interaction > 8 and self.available())
        for key, due in self.reminders.items():
            if now >= due:
                self.schedule(key)
                if idle:
                    water = key == "water"
                    self.react("notice" if water else "stretch", 4)
                    self.say("喝口水，润润嗓子吧。" if water else "起来走走，伸个懒腰吧。")
                    idle = False
        if now >= self.next_idle:
            self.next_idle = now + random.uniform(65, 135)
            if idle and not self.prefs.reduced:
                if self.prefs.roam and random.random() < .6:
                    self.walk()
                elif self.prefs.antics:
                    festive = (stamp.month, stamp.day) in {(1, 1), (2, 14), (5, 20), (12, 25)}
                    self.react("flower" if festive else random.choice(("heart", "wave", "play", "music")), 3)
                idle = False
        if now >= self.next_chat:
            self.next_chat = now + random.uniform(450, 750)
            if idle and self.prefs.bubbles:
                self.say(random.choice(GREETINGS))

    def walk(self):
        if self.react("walk", random.uniform(4, 8)):
            rect = self.pet.limits(screen_at(self.pet.foot))
            self.walk_dir = 1 if self.pet.foot.x() < rect.center().x() else -1
            self.refresh()
            self.walk_timer.start()

    def step(self):
        if self.pet.press_point is not None:
            return
        screen = screen_at(self.pet.foot)
        dest = self.pet.foot + QPoint(2*self.walk_dir, 0)
        if not self.pet.limits(screen).contains(dest):
            self.stop_effect()
            return
        self.pet.layout_at(dest, screen)

    def stop_walk(self):
        if self.walk_dir:
            self.walk_timer.stop()
            self.walk_dir = 0
            self.pet.remember()

    def command(self, key, value=None):
        if key == "demo":
            if value is None:
                self.end_feedback()
                self.pet.lean()
                self.panel.indicate(False, 0, 0, 0)
            else:
                self.respond(*value, demo=True)
            return
        self.gesture_reset()
        if key in ACTIVE:
            self.start(key)
            return
        if key == "role":
            self.switch(value)
            return
        if key == "sleep":
            self.sleep()
            return
        if key == "play":
            if not self.prefs.sleeping and self.timer.phase == READY:
                self.panel.hide()
                self.restore()
                self.react(random.choice(PLAYFUL) if value == "random" else value, 3)
            return
        if key == "pause":
            event = self.timer.toggle(monotonic())
            if event:
                self.finish(event)
                return
            self.stop_effect()
        elif key == "reset":
            self.timer.reset()
            self.clear()
        elif key == "through":
            if value and not self.has_tray:
                self.sync_panel()
                return
            self.clear()
            self.pet.through = bool(value)
            self.pet.apply_flags()
            if value:
                self.balloon.say("左击托盘小熊可恢复鼠标交互。", self.pet)
        elif key == "home":
            self.clear()
            self.prefs.x = self.prefs.y = 1.0
            self.prefs.screen = ""
            self.pet.reposition()
            self.restore()
        elif key == "startup":
            if not windows.set_startup(value):
                QMessageBox.warning(self.panel, NAME, "开机启动未能更改，请检查当前用户的启动设置。")
        elif key in ("top", "size", "bubbles", "quiet", "visits", "reduced", "roam",
                     "water", "stretch", "minutes", "keyboard", "clap", "follow", "pose",
                     "antics", "break_minutes"):
            if key == "pose" and (value not in POSES or not self.library.get(self.prefs.role, value)):
                self.say("没有找到这个待机动作。")
                self.sync_panel()
                return
            if key == "break_minutes" and value not in BREAKS:
                return
            if key != "minutes":
                self.clear()
            setattr(self.prefs, key, value)
            if key == "pose":
                self.update_icon()
            elif key == "size":
                self.pet.layout_at(self.pet.foot)
                self.pet.remember()
            elif key == "top":
                self.pet.apply_flags()
            elif key in self.reminders:
                self.schedule(key)
        self.refresh(force=key in ("reduced", "keyboard"))
        self.save()

    def open_panel(self, page):
        self.clear()
        if not self.pet.isVisible():
            self.pet.show()
            self.sync_activity()
        self.panel.reveal(page, self.pet)
        self.sync_panel()

    def open_menu(self, point):
        self.clear()
        self.menu.popup(point)

    def hide(self):
        if self.has_tray:
            self.clear()
            self.panel.hide()
            self.pet.hide()
            self.sync_activity()

    def restore(self):
        self.clear()
        self.pet.through = False
        self.pet.apply_flags()
        self.pet.show()
        self.pet.layout_at(self.pet.foot)
        self.pet.raise_()
        self.sync_activity()
        self.sync_panel()

    def tray_click(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.restore()

    def make_menu(self):
        self.clear()
        menu = self.menu
        menu.clear()

        def add(title, callback, glyph="", *, parent=menu, checked=None, enabled=True):
            item = QAction(title, parent)
            if glyph:
                item.setIcon(icon(glyph))
            if checked is not None:
                item.setCheckable(True)
                item.setChecked(checked)
            item.setEnabled(enabled)
            item.triggered.connect(lambda: callback())
            parent.addAction(item)
            return item

        if not self.pet.isVisible() or self.pet.through:
            add("显示并恢复交互", self.restore, "eye")
            menu.addSeparator()
        add("专注计时" if not self.pet.badge else self.pet.badge, lambda: self.open_panel(0), "focus")
        if self.timer.phase in ACTIVE:
            add("继续计时" if self.timer.paused else "暂停计时", lambda: self.command("pause"),
                "start" if self.timer.paused else "pause")
            add("取消专注" if self.timer.phase == FOCUS else "结束休息", lambda: self.command("reset"))
        elif self.timer.phase == DONE:
            add(f"休息 {self.prefs.break_minutes} 分钟", lambda: self.start(BREAK), "tea")
            add("稍后再说", lambda: self.command("reset"))
        elif self.timer.phase == READY:
            add(f"直接专注 {self.prefs.minutes} 分钟", lambda: self.start(FOCUS), "start")
        add("陪伴与互动", lambda: self.open_panel(1), "heart")
        add("键鼠同步", lambda: self.open_panel(3), "keyboard")
        switch = menu.addMenu(icon("paw"), "切换角色")
        for key, name in ROLES.items():
            add(name, lambda r=key: self.switch(r), parent=switch, checked=self.prefs.role == key)
        poses = menu.addMenu(icon("star"), "待机姿势")
        for key, name in POSES.items():
            add(name, lambda k=key: self.command("pose", k), parent=poses, checked=self.prefs.pose == key)
        add("唤醒" if self.prefs.sleeping else "睡觉", self.sleep,
            "sun" if self.prefs.sleeping else "moon", enabled=self.timer.phase == READY)
        menu.addSeparator()
        sizes = menu.addMenu(icon("size"), "桌宠大小")
        for n, name in zip(SIZES, ("小", "中", "大")):
            add(f"{name}    {n} px", lambda v=n: self.command("size", v), parent=sizes,
                checked=self.prefs.size == n)
        for name, key, state in [("保持置顶", "top", self.prefs.top),
                                 ("鼠标穿透", "through", self.pet.through),
                                 ("勿扰模式", "quiet", self.prefs.quiet)]:
            add(name, lambda k=key, v=state: self.command(k, not v), checked=state,
                enabled=key != "through" or self.has_tray or state)
        menu.addSeparator()
        add("设置", lambda: self.open_panel(2), "settings")
        add("回到主屏右下角", lambda: self.command("home"), "home")
        if self.pet.isVisible():
            add("隐藏到托盘", self.hide, "hide", enabled=self.has_tray)
        add("退出", self.app.quit, "power")
