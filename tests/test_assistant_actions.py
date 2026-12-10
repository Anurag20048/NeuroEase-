from datetime import datetime
from unittest import TestCase
from unittest.mock import Mock, patch

from neuroease.assistant_actions import run_action
from neuroease.voice import Utterance, VoiceRouter


class AssistantTests(TestCase):
    def test_jarvis_requires_wake_and_confidence(self):
        router = VoiceRouter()
        self.assertIsNone(router.route(Utterance(1, "check battery", .95)))
        self.assertIsNone(router.route(Utterance(2, "hey jarvis check battery", .10)))
        self.assertEqual(router.route(Utterance(3, "hey jarvis check battery", .95)),
                         ("assistant:battery", ""))

    def test_battery_and_time_feedback(self):
        self.assertEqual(run_action("battery", Mock(), lambda: (63, False)),
                         "Battery is at 63 percent. Running on battery.")
        self.assertEqual(run_action("time", Mock(), Mock(),
                                    lambda: datetime(2026, 12, 10, 15, 35)),
                         "It is 03:35 PM.")

    @patch("neuroease.assistant_actions.os.startfile", create=True)
    def test_study_mode_uses_approved_targets(self, open_target):
        launch = Mock(return_value=True)
        self.assertIn("Opening Notepad", run_action("study", launch, Mock()))
        launch.assert_called_once_with("Open Notepad")
        open_target.assert_called_once_with("shell:Personal")
        open_target.reset_mock()
        launch.return_value = False
        self.assertIn("couldn't start", run_action("study", launch, Mock()))
        open_target.assert_not_called()
