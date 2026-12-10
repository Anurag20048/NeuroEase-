from unittest import TestCase
from unittest.mock import Mock

from neuroease.core import ControlGate
from neuroease.decision import DecisionManager, VisualPointer


class DecisionTests(TestCase):
    def setUp(self):
        self.now = 10.
        self.gate = ControlGate(Mock(), lambda: self.now)
        self.gate.arm()
        self.manager = DecisionManager(self.gate, lambda: self.now)
        self.operation = Mock()

    def test_voice_preempts_visual_input_then_expires(self):
        self.assertTrue(self.manager.execute("voice", "switch window", self.now,
                                             self.operation, confidence=.9))
        self.assertFalse(self.manager.execute("vision", "move", self.now, self.operation))
        self.now += .26
        self.assertTrue(self.manager.execute("vision", "move", self.now, self.operation))
        self.assertEqual(self.operation.call_count, 2)

    def test_clicks_are_debounced_across_modalities(self):
        self.manager.execute("vision", "click", self.now, self.operation)
        self.assertFalse(self.manager.execute("voice", "click", self.now, self.operation,
                                              confidence=.95))
        self.operation.assert_called_once()

    def test_pause_staleness_and_voice_confidence_block_actions(self):
        self.assertFalse(self.manager.execute("voice", "click", self.now, self.operation,
                                              confidence=float("nan")))
        self.assertFalse(self.manager.execute("vision", "move", self.now-1, self.operation))
        self.gate.stop()
        self.assertFalse(self.manager.execute("visual", "move", self.now, self.operation))
        self.operation.assert_not_called()

    def test_pointer_release_works_after_pause(self):
        pointer = Mock(dragging=True)
        self.gate.stop()
        visual = VisualPointer(pointer, self.manager)
        visual.set_drag(False)
        pointer.set_drag.assert_called_once_with(False)
        self.assertFalse(visual.click())
        pointer.click.assert_not_called()


class CalibrationValidationTests(TestCase):
    def test_independent_error_in_pixel_coordinates(self):
        from neuroease.interaction import GazeMapping
        mapping = GazeMapping(((1, 0), (0, 1), (0, 0)), 0.)
        rms, maximum = mapping.validation_error(
            [(0., 0.), (.5, .5)], [(0., 0.), (.6, .6)], 1000, 500
        )
        self.assertAlmostEqual(rms, (6250)**.5)
        self.assertAlmostEqual(maximum, (12500)**.5)
