"""Run the real widgets and bundled GIFs on Windows with a disposable profile."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from yierbubu.art import ACTIONS, VISITOR_ART, Library
from yierbubu.controller import Controller
from yierbubu.activity import LEFT, RIGHT, MIDDLE, UP, DOWN
from yierbubu.model import BREAK, DONE, FOCUS, READY, Journal, Profile
from yierbubu.style import STYLE


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLE)
        cls.app.setQuitOnLastWindowClosed(False)
        cls.folder = TemporaryDirectory()
        cls.c = Controller(cls.app, Path(cls.folder.name) / "profile.json", with_tray=False)
        cls.c.tick_timer.stop()
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.c.shutdown()
        cls.c.pet.hide()
        cls.c.session.unregister()
        cls.app.removeNativeEventFilter(cls.c.session)
        cls.folder.cleanup()

    def setUp(self):
        self.enterContext(patch("yierbubu.windows.busy", return_value=False))
        c = self.c
        c.panel.hide()
        c.menu.close()
        c.timer.reset()
        c.allow_motion = True
        c.prefs.pose, c.prefs.break_minutes = "idle", 5
        c.prefs.keyboard = c.prefs.follow = c.prefs.clap = True
        c.prefs.sleeping = c.prefs.quiet = c.prefs.reduced = False
        c.prefs.visits = True
        c.prefs.minutes = 25
        c.journal = c.profile.journal = Journal()
        c.journal.today(datetime.now())
        c.restore()
        c.switch("yier")
        c.command("size", 160)
        c.command("home")
        self.app.processEvents()

    def test_art_decodes_and_never_routes_pair_as_solo(self):
        lib = Library()
        self.assertEqual(len(lib.files), 63)
        for path in lib.files.values():
            clip = lib._read(path)
            self.assertGreater(len(clip.frames), 1)
            self.assertTrue(clip.frames[0].hasAlphaChannel())
        for name in ACTIONS.keys() | VISITOR_ART.keys():
            for role in ("yier", "bubu"):
                self.assertIsNotNone(lib.get(role, name), (role, name))
        self.assertFalse(ACTIONS.keys() & VISITOR_ART.keys())

    def test_motion_returns_to_pose_without_moving_or_counting_a_pat(self):
        c = self.c
        for role in ("yier", "bubu"):
            c.switch(role)
            c.command("pose", "stand")
            foot = c.pet.foot
            c.respond(False, 0, -.7, .35)
            self.assertEqual(c.pet.tilt, (-.7, .35))
            c.respond(True, 0, 0, 0)
            self.assertEqual(c.pet.action, "typing")
            first = c.pet.motion.side
            face = c.pet.clip
            c.respond(True, 0, 0, 0)
            self.assertNotEqual(c.pet.motion.side, first)
            with patch("yierbubu.controller.QCursor.pos", return_value=QPoint(1, 1)):
                c.respond(False, 2, 0, 0)
            self.assertEqual(c.pet.action, "clap")
            self.assertIs(c.pet.clip, face)
            self.assertFalse(c.pet.mirror)
            self.assertEqual(c.pet.motion.button, RIGHT)
            c.end_feedback()
            self.assertEqual(c.pet.action, "stand")
            self.assertEqual(c.pet.foot, foot)
            self.assertEqual(c.journal.bond, 0)
            self.assertEqual(c.pats.times, [])
            self.assertEqual(Profile.load(c.path).prefs.pose, "stand")

    def test_desk_hold_and_type_then_release(self):
        c = self.c
        c.command("pose", "desk")
        self.assertEqual(Profile.load(c.path).prefs.pose, "desk")
        self.assertIs(c.pet.clip, c.library.get("yier", "idle"))
        with patch("yierbubu.controller.QCursor.pos", return_value=QPoint(1, 1)):
            c.activity.buttons = LEFT
            c.respond(False, LEFT, 0, 0)
            self.assertFalse(c.feedback_timeout.isActive())
            c.respond(True, 0, 0, 0)
            self.assertEqual(c.pet.motion.levels(monotonic()+.085), (1., 0., 1.))
            c.activity.buttons = 0
            c.respond(False, 0, 0, 0)
            self.assertTrue(c.feedback_timeout.isActive())
            self.assertEqual(c.pet.motion.levels(monotonic()+.4), (0., 0., 0.))
            for event in (MIDDLE, UP, DOWN):
                c.respond(False, event, 0, 0)
                self.assertEqual(c.pet.motion.button, event)
            c.end_feedback()
            self.assertEqual(c.pet.action, "desk")
            self.assertFalse(c.pet.paws.isActive())
            c.start(FOCUS)
            c.respond(True, LEFT, 0, 0)
            c.end_feedback()
            self.assertEqual(c.pet.action, "working")
            self.assertTrue(c.timer.running)

    def test_demo_is_local_and_interruptible(self):
        c = self.c
        c.open_panel(3)
        c.panel.show_demo.click()
        self.assertTrue(c.panel.demo.isActive())
        self.assertEqual(c.pet.action, "typing")
        c.respond(False, RIGHT, .8, 0)
        self.assertEqual(c.pet.action, "typing")
        c.panel.select(1)
        self.assertFalse(c.panel.demo.isActive())
        self.assertEqual(c.pet.action, "idle")
        c.panel.select(3)
        c.panel.show_demo.click()
        c.command("quiet", True)
        self.assertFalse(c.panel.demo.isActive())
        self.assertFalse(c.panel.show_demo.isEnabled())
        self.assertEqual(c.journal.bond, 0)
        self.assertFalse(c.journal.shown)

    def test_motion_suspension_and_interaction_priority(self):
        c = self.c
        c.command("keyboard", False)
        self.assertEqual(c.activity.enabled, (False, True, True))
        self.assertFalse(c.activity.keys.registered)
        c.command("keyboard", True)
        c.command("clap", False)
        self.assertFalse(c.activity.mouse.registered)
        c.command("clap", True)
        c.start(FOCUS)
        c.respond(True, 0, 0, 0)
        c.command("pause")
        self.assertFalse(c.activity.timer.isActive())
        self.assertEqual(c.pet.action, "rest")
        c.command("reset")
        for option in ("quiet", "reduced"):
            c.command(option, True)
            self.assertFalse(c.activity.timer.isActive())
            c.command(option, False)
        c.sleep()
        self.assertFalse(c.activity.timer.isActive())
        c.sleep()
        c.stop_effect()
        self.assertTrue(c.visit("hug", datetime.now()))
        c.respond(True, 1, .6, 0)
        self.assertEqual(c.pet.action, "hug")
        c.stop_effect()
        c.tap()
        c.respond(True, 0, 0, 0)
        self.assertEqual(c.pet.action, "happy")

    def test_settings_custom_break_and_bounds(self):
        c = self.c
        c.open_panel(2)
        c.panel.breaks.activated.emit(c.panel.breaks.findText("15 分钟"))
        c.start(FOCUS)
        c.timer._anchor -= 1501
        c.tick()
        c.start(BREAK)
        self.assertEqual(c.timer.duration, 900)
        c.zoom(1)
        c.zoom(1)
        self.assertEqual(c.prefs.size, 220)
        self.assertEqual(c.pet.action, "rest")
        self.assertEqual(Profile.load(c.path).prefs.break_minutes, 15)

    def test_switch_20_times_and_drag_preserves_focus(self):
        c = self.c
        initial = c.pet.foot
        self.assertEqual(c.pet.action, "idle")
        c.start(FOCUS)
        c.timer._anchor -= 312
        c.tick()
        seconds = c.timer.remaining
        for role in ("bubu", "yier") * 10:
            c.switch(role)
            self.assertEqual(c.pet.foot, initial)
            self.assertEqual(c.pet.action, "working")
            self.assertEqual(c.timer.remaining, seconds)
        c.switch("bubu")
        self.assertEqual(Profile.load(c.path).prefs.role, "bubu")
        point = c.pet.rect().center()
        QTest.mousePress(c.pet, Qt.MouseButton.LeftButton, pos=point)
        QTest.mouseMove(c.pet, point - QPoint(35, 45))
        self.assertEqual(c.pet.action, "picked")
        QTest.mouseRelease(c.pet, Qt.MouseButton.LeftButton, pos=point)
        self.assertNotEqual(c.pet.foot, initial)
        self.assertEqual(c.pet.action, "working")
        c.command("pause")
        self.assertTrue(c.timer.paused)
        c.tap()
        c.until = 0
        c.tick()
        self.assertEqual(c.pet.action, "rest")
        c.command("reset")
        self.assertEqual(c.journal.rounds, 0)

    def test_double_click_means_focus_not_pet(self):
        c = self.c
        QTest.mouseClick(c.pet, Qt.MouseButton.LeftButton)
        QTest.mouseDClick(c.pet, Qt.MouseButton.LeftButton)
        QTest.qWait(self.app.doubleClickInterval() + 50)
        self.assertTrue(c.panel.isVisible())
        self.assertEqual(c.journal.bond, 0)
        c.panel.edit_duration()
        c.panel.spin.setValue(37)
        c.panel.main.click()
        self.assertEqual(c.timer.duration, 37 * 60)
        self.assertFalse(c.panel.isVisible())

    def test_six_visits_restore_owner_and_task(self):
        c = self.c
        for role in ("yier", "bubu"):
            c.switch(role)
            for kind in VISITOR_ART:
                c.journal = c.profile.journal = Journal()
                foot = c.pet.foot
                if kind == "dance":
                    c.start(FOCUS)
                    c.timer._anchor -= 1500
                    c.tick()
                    self.assertEqual(c.timer.phase, DONE)
                    self.assertEqual(c.journal.rounds, 1)
                elif kind == "hug":
                    now = monotonic()
                    c.pats.add(now - 5)
                    c.pats.add(now - 2)
                    c.tap()
                else:
                    with patch("yierbubu.controller.datetime") as clock:
                        clock.now.return_value = datetime.now().replace(hour=22)
                        c.sleep()
                self.assertEqual(c.pet.action, kind)
                self.assertEqual(c.journal.shown, [kind])
                self.assertTrue(c.pet.screen().availableGeometry().contains(c.pet.geometry()))
                if kind == "dance":
                    c.until = 0
                    c.tick()
                else:
                    QTest.mouseClick(c.pet, Qt.MouseButton.LeftButton)
                self.assertFalse(c.pet.visiting)
                self.assertEqual(c.pet.foot, foot)
                self.assertEqual(c.prefs.role, role)
                self.assertEqual(c.pet.action, "sleep" if kind == "night" else "idle")
                if kind == "dance":
                    c.start(BREAK)
                    c.timer._anchor -= 300
                    c.tick()
                    self.assertEqual(c.timer.phase, READY)
                    self.assertEqual(c.journal.rounds, 1)
                if c.prefs.sleeping:
                    c.sleep()
                    c.stop_effect()

    def test_panel_hidden_quiet_and_missing_art_do_not_consume_slots(self):
        c = self.c
        now = datetime.now()
        c.open_panel(1)
        self.assertFalse(c.visit("hug", now))
        c.panel.hide()
        c.prefs.quiet = True
        self.assertFalse(c.visit("hug", now))
        c.prefs.quiet = False
        c.prefs.reduced = True
        self.assertFalse(c.visit("hug", now))
        c.prefs.reduced = False
        with patch.dict(c.library.files):
            del c.library.files[("pair", "A360")]
            self.assertFalse(c.visit("hug", now))
            del c.library.files[("bubu", "C023")]
            c.switch("bubu")
            self.assertEqual(c.prefs.role, "yier")
        c.start(FOCUS)
        c.pet.hide()
        c.timer._anchor -= 1501
        c.tick()
        self.assertEqual(c.timer.phase, DONE)
        self.assertEqual(c.journal.shown, [])
        self.assertTrue(c.journal.qualified)
        c.restore()
        c.start(FOCUS)
        c.timer._anchor -= 1501
        c.tick()
        self.assertFalse(c.pet.visiting)
        self.assertEqual(c.journal.rounds, 2)
        self.assertTrue(c.visit("hug", now))
        c.open_menu(QPoint(180, 100))
        self.assertFalse(c.pet.visiting)
        c.menu.close()

    def test_time_is_frozen_while_locked_and_while_paused_on_break(self):
        c = self.c
        c.start(FOCUS)
        c.session_changed(True)
        seconds = c.timer.remaining
        c.timer._anchor -= 1900
        c.tick()
        c.session_changed(False)
        self.assertTrue(c.timer.paused)
        self.assertEqual(c.timer.remaining, seconds)
        c.command("pause")
        c.timer._anchor -= 1500
        c.tick()
        c.start(BREAK)
        c.command("pause")
        c.timer._anchor -= 999
        c.tick()
        self.assertEqual(c.timer.phase, BREAK)
        self.assertTrue(c.timer.paused)
        c.command("reset")
        self.assertEqual(c.timer.phase, READY)

    def test_settings_and_reminders(self):
        c = self.c
        c.open_panel(2)
        self.app.processEvents()
        self.assertFalse(c.panel.switches["through"].isEnabled())
        c.command("through", True)
        self.assertFalse(c.pet.through)
        c.command("water", 30)
        c.command("size", 220)
        c.panel.hide()
        c.last_interaction = monotonic() - 20
        c.reminders["water"] = 0
        c.tick()
        self.assertEqual(c.pet.action, "notice")
        self.assertGreater(c.reminders["water"], monotonic() + 1790)
        c.stop_effect()
        c.start(FOCUS)
        c.reminders["water"] = 0
        c.tick()
        self.assertEqual(c.pet.action, "working")
        self.assertGreater(c.reminders["water"], monotonic())
        c.command("water", 0)
