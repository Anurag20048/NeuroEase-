from unittest import TestCase

from neuroease.fusion import infer_visual


class FusionTests(TestCase):
    def test_measured_conditions_change_tuning_within_bounds(self):
        stable = infer_visual(150, 22, 0)
        moving = infer_visual(150, 22, .2)
        dark = infer_visual(35, 22, 0)
        slow = infer_visual(150, 160, 0)
        for less_reliable in (moving, dark, slow):
            self.assertLess(less_reliable.reliability, stable.reliability)
            self.assertGreater(less_reliable.dwell_scale, stable.dwell_scale)
            self.assertGreater(less_reliable.gesture_hold, stable.gesture_hold)
            self.assertLess(less_reliable.gesture_threshold, stable.gesture_threshold)
        for tuning in (stable, moving, dark, slow):
            self.assertTrue(.18 <= tuning.smoothing <= .37)
            self.assertTrue(1 <= tuning.dwell_scale <= 1.35)
