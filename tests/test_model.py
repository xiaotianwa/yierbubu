import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from yierbubu.model import BREAK, DONE, FOCUS, READY, Journal, PatSequence, Profile, Timer


class ClockTests(unittest.TestCase):
    def test_pause_wait_and_single_completion(self):
        t = Timer()
        t.start(FOCUS, 25, 0)
        t.toggle(1200.5)
        t.advance(3000)
        self.assertEqual(t.display, "05:00")
        t.toggle(3000)
        self.assertIsNone(t.advance(3299.49))
        self.assertEqual(t.advance(3299.5), FOCUS)
        self.assertEqual(t.phase, DONE)
        self.assertIsNone(t.advance(9999))
        t.start(BREAK, 5, 10000)
        self.assertEqual(t.toggle(10300), BREAK)
        self.assertEqual(t.phase, READY)

    def test_restart_freezes_seconds_and_keeps_visit_quota(self):
        state = Profile()
        state.prefs.role = "bubu"
        state.timer.start(FOCUS, 45, 100)
        state.timer.advance(126)
        state.journal.complete(1500, datetime.now())
        state.journal.mark("dance", datetime.now())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            state.save(path)
            other = Profile.load(path)
        self.assertEqual(other.prefs.role, "bubu")
        self.assertTrue(other.timer.paused)
        self.assertEqual(other.timer.remaining, 2674)
        self.assertEqual(other.journal.shown, ["dance"])
        self.assertTrue(other.journal.qualified)

    def test_damaged_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            path.write_text("{")
            self.assertEqual(Profile.load(path).prefs.role, "yier")
            path.write_text('{"prefs":{"size":12,"role":"both","minutes":-20},"timer":{"phase":"oops"}}')
            p = Profile.load(path)
            self.assertEqual((p.prefs.size, p.prefs.role, p.prefs.minutes, p.timer.phase),
                             (160, "yier", 25, READY))


class Visits(unittest.TestCase):
    def test_first_eligible_and_bedtime(self):
        j = Journal()
        t = datetime(2026, 12, 17, 21, 29, 59)
        self.assertIsNone(j.goodnight(t))
        self.assertEqual(j.goodnight(t + timedelta(seconds=1)), "night")
        self.assertIsNone(j.goodnight(t + timedelta(minutes=5)))
        self.assertIsNone(j.complete(1440, t))
        self.assertEqual(j.complete(1500, t), "dance")
        self.assertIsNone(j.complete(3600, t))
        self.assertEqual((j.rounds, j.minutes), (3, 109))

    def test_cooldown_survives_midnight_and_daily_cap(self):
        j = Journal()
        t = datetime(2026, 12, 17, 22, 40)
        j.today(t)
        j.mark("hug", t)
        self.assertFalse(j.allows("dance", t + timedelta(seconds=3599)))
        t += timedelta(hours=1)
        self.assertFalse(j.allows("hug", t))
        self.assertTrue(j.allows("night", t))
        j.mark("night", t)
        self.assertFalse(j.allows("dance", t + timedelta(minutes=5)))
        self.assertFalse(j.allows("dance", t + timedelta(minutes=40)))
        self.assertTrue(j.allows("night", t + timedelta(hours=1)))
        t += timedelta(hours=10)
        j.today(t)
        j.mark("night", t)
        j.mark("hug", t + timedelta(hours=1))
        self.assertFalse(j.allows("dance", t + timedelta(hours=2)))

    def test_gentle_pats(self):
        for times, expected in [([0, 2, 5], True), ([0, 1, 8], True),
                                ([0, .9, 5], False), ([0, 4, 8.01], False)]:
            sequence = PatSequence()
            self.assertEqual([sequence.add(t) for t in times], [False, False, expected])
