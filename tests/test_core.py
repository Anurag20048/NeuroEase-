import tempfile
from pathlib import Path
from unittest import TestCase

from neuroease.core import ControlGate, Settings, load_settings, save_settings


class ControlTests(TestCase):
    def setUp(self):
        self.time = 10.0
        self.calls = []
        self.gate = ControlGate(self.calls.append, lambda: self.time)

    def test_starts_paused_and_stops(self):
        self.assertFalse(self.gate.dispatch("Open Notepad", self.time))
        self.gate.arm()
        self.assertTrue(self.gate.dispatch("Open Notepad", self.time))
        self.gate.stop()
        self.time += 2
        self.assertFalse(self.gate.dispatch("Open Notepad", self.time))
        self.assertEqual(self.calls, ["notepad.exe"])

    def test_drops_invalid_and_stale_events(self):
        self.gate.arm()
        self.time += 2
        for timestamp in (9.99, 10.1, 13, float("nan")):
            self.assertFalse(self.gate.dispatch("Open Notepad", timestamp))
        self.assertFalse(self.gate.dispatch("cmd.exe", self.time))
        self.assertEqual(self.calls, [])

    def test_cooldown_applies_across_commands(self):
        self.gate.arm()
        self.assertTrue(self.gate.dispatch("Open Notepad", self.time))
        self.assertFalse(self.gate.dispatch("Open Calculator", self.time))
        self.time += 1
        self.assertTrue(self.gate.dispatch("Open Calculator", self.time))

    def test_rearm_rejects_pending_event(self):
        self.gate.arm()
        event_time = self.time
        self.gate.stop()
        self.time += .1
        self.gate.arm()
        self.assertFalse(self.gate.dispatch("Open Notepad", event_time))


class SettingsTests(TestCase):
    def test_roundtrip_and_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile" / "settings.json"
            self.assertEqual(load_settings(path), Settings())
            save_settings(path, Settings(800))
            save_settings(path, Settings(1800))
            self.assertEqual(load_settings(path), Settings(1800))
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_invalid_settings_are_rejected(self):
        for invalid in (599, 3001, True, "1200"):
            with self.assertRaises(ValueError):
                Settings(invalid)

    def test_corrupted_settings_are_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text("{broken", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_settings(path)
