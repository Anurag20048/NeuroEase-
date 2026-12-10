from dataclasses import replace
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from neuroease.core import ControlGate
from neuroease.interaction import GazeMapping, VisionControl, calibration_targets
from neuroease.platform_io import Display
from neuroease.vision import Frame, VisionConfig, VisionWorker


class MockPointer:
    def __init__(self):
        self.dragging = False
        self.clicks = []
        self.moves = []
        self.wheel = []

    def set_drag(self, active):
        self.dragging = active

    def click(self, right=False):
        self.clicks.append(right)

    def move(self, x, y):
        self.moves.append((x, y))

    def scroll(self, amount):
        self.wheel.append(amount)


class TrackingTests(TestCase):
    def setUp(self):
        self.now = 10.
        self.gate = ControlGate(self.fail, lambda: self.now)
        self.gate.arm()
        self.pointer = MockPointer()
        self.control = VisionControl(self.pointer, self.gate)
        self.display = Display(1920, 1080, 96)
        self.mapping = GazeMapping(((1, 0), (0, 1), (0, 0)), 0.)
        self.frame = Frame(self.now, None, (.5, .5), ((.3, .4),) * 21, 4/3, .95, 100., 24., 20.)

    def feed(self, mode, **changes):
        frame = replace(self.frame, at=self.now, **changes)
        self.control.consume(frame, mode, self.mapping, self.display, 800)

    def test_dwell_click_once_and_stop(self):
        for _ in range(20):
            self.feed("Eye")
            self.now += .1
        self.assertEqual(self.pointer.clicks, [False])
        old_moves = len(self.pointer.moves)
        self.gate.stop()
        self.feed("Eye")
        self.assertEqual(len(self.pointer.moves), old_moves)

    def test_pointer_moves_with_valid_pose_and_low_handedness_confidence(self):
        hand = [(0.4, 0.6)] * 21
        hand[4], hand[8], hand[9] = (0.25, 0.52), (0.44, 0.35), (0.4, 0.49)
        self.feed("Hand", hand=tuple(hand), handedness_score=.2)
        self.assertEqual(len(self.pointer.moves), 1)
        self.assertEqual(self.pointer.clicks, [])

    def test_tracking_loss_releases_drag(self):
        with patch("neuroease.interaction.hand_pose", return_value="fist"):
            self.feed("Hand")
            self.now += .6
            self.feed("Hand")
            self.assertTrue(self.pointer.dragging)
            self.feed("Hand", hand=())
            self.assertFalse(self.pointer.dragging)

    def test_held_right_pinch_fires_once(self):
        with patch("neuroease.interaction.hand_pose", return_value="right"):
            for _ in range(10):
                self.feed("Hand")
                self.now += .1
        self.assertEqual(self.pointer.clicks, [True])

    def test_dark_frame_and_stale_frame_release_drag(self):
        self.pointer.set_drag(True)
        self.feed("Hand", luminance=10)
        self.assertFalse(self.pointer.dragging)
        self.pointer.set_drag(True)
        self.now += 1
        self.control.consume(self.frame, "Hand", self.mapping, self.display, 800)
        self.assertFalse(self.pointer.dragging)

    def test_calibration_fit_and_identity(self):
        for count in (5, 9):
            targets = calibration_targets(count)
            features = [(x * .13 - .05, y * .09 - .04) for x, y in targets]
            mapping = GazeMapping.fit(features, targets)
            self.assertLess(math.dist(mapping.point(features[0]), targets[0]), 1e-10)
            with TemporaryDirectory() as folder:
                path = Path(folder) / "calibration.json"
                mapping.save(path, [1920, 1080, 96])
                self.assertEqual(mapping, GazeMapping.load(path, [1920, 1080, 96]))
                self.assertIsNone(GazeMapping.load(path, [1366, 768, 96]))

    def test_degenerate_calibration_is_rejected(self):
        with self.assertRaises(ValueError):
            GazeMapping.fit([(0., 0.)] * 5, calibration_targets(5))

    def test_worker_queue_retains_only_latest(self):
        worker = VisionWorker(VisionConfig())
        worker.publish("older")
        worker.publish("newer")
        self.assertEqual(worker.latest.get_nowait(), "newer")
        self.assertTrue(worker.latest.empty())


@skipUnless(os.getenv("NEUROEASE_TEST_IMAGES"), "Set NEUROEASE_TEST_IMAGES to run real model inference.")
class RealVisionTests(TestCase):
    def test_shared_worker_runs_both_native_video_tasks(self):
        import cv2

        directory = Path(os.environ["NEUROEASE_TEST_IMAGES"])
        portrait = cv2.imread(str(directory / "portrait.jpg"))
        hand = cv2.imread(str(directory / "hand.jpg"))
        self.assertIsNotNone(portrait)
        self.assertIsNotNone(hand)
        images = [cv2.resize(image, (640, 480)) for image in (portrait, hand)]
        camera = MockCamera([images[0], *([images[1]] * 4)])
        worker = VisionWorker(VisionConfig())
        frames = []
        publish = worker.publish

        def record(frame):
            frames.append(frame)
            publish(frame)
            if len(frames) == 5:
                worker.stop_requested.set()

        worker.publish = record
        with patch.object(cv2, "VideoCapture", return_value=camera) as constructor:
            worker.start()
            worker.thread.join(15)
        self.assertFalse(worker.thread.is_alive())
        constructor.assert_called_once_with(0)
        self.assertTrue(camera.released)
        self.assertEqual(len(frames), 5)
        self.assertIsInstance(frames[0], Frame, frames[0])
        self.assertIsNotNone(frames[0].gaze)
        self.assertEqual(len(frames[-1].hand), 21)
        self.assertIsNotNone(frames[-1].handedness_score)


class MockCamera:
    def __init__(self, frames):
        self.frames = iter(frames)
        self.released = False

    def isOpened(self):
        return True

    def set(self, property_id, value):
        return True

    def read(self):
        return True, next(self.frames)

    def release(self):
        self.released = True
