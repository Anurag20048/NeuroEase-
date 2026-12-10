"""Calibration and guarded vision-to-pointer state machine."""
import json
import math
from dataclasses import dataclass

from neuroease.core import write_json
from neuroease.fusion import infer_visual


def calibration_targets(count):
    if count == 5:
        return ((.12, .12), (.88, .12), (.5, .5), (.12, .88), (.88, .88))
    if count == 9:
        return tuple((x, y) for y in (.12, .5, .88) for x in (.12, .5, .88))
    raise ValueError("Calibration requires five or nine targets.")


@dataclass(frozen=True)
class GazeMapping:
    coefficients: tuple
    error: float

    @classmethod
    def fit(cls, features, targets):
        import numpy as np
        design = np.column_stack((features, np.ones(len(features))))
        expected = np.array(targets)
        factors, _, rank, singular = np.linalg.lstsq(design, expected, rcond=None)
        if rank != 3 or singular[-1] < .003:
            raise ValueError("Gaze variation was too small. Look directly at each target and retry.")
        error = float(np.sqrt(np.mean(np.sum((design @ factors - expected)**2, axis=1))))
        if error > .22:
            raise ValueError("Calibration error was too high. Improve lighting and retry.")
        return cls(tuple(tuple(row) for row in factors), error)

    def validation_error(self, observations, targets, width, height):
        if not observations or len(observations) != len(targets):
            raise ValueError("Each validation target requires a gaze observation.")
        errors = []
        for gaze, (expected_x, expected_y) in zip(observations, targets):
            x, y = self.point(gaze)
            errors.append(math.hypot((x - expected_x) * width, (y - expected_y) * height))
        return math.sqrt(sum(error**2 for error in errors) / len(errors)), max(errors)

    def save(self, path, identity):
        write_json(path, {"identity": identity, "coefficients": self.coefficients, "error": self.error})

    @classmethod
    def load(cls, path, identity):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        if payload["identity"] != identity:
            return None
        factors = payload["coefficients"]
        error = float(payload["error"])
        if (len(factors) != 3 or any(len(row) != 2 for row in factors)
                or any(not math.isfinite(value) for row in factors for value in row)
                or not 0 <= error <= .22):
            raise ValueError("Invalid saved gaze calibration.")
        return cls(tuple(tuple(row) for row in factors), error)

    def point(self, gaze):
        return tuple(sum(value * row[axis] for value, row in zip((*gaze, 1), self.coefficients))
                     for axis in (0, 1))


def hand_pose(hand, pinch_threshold=.30):
    palm = math.dist(hand[0], hand[9])
    if palm < .035:
        return None
    extended = [math.dist(hand[0], hand[tip]) > math.dist(hand[0], hand[tip-2]) + .18 * palm
                for tip in (8, 12, 16, 20)]
    if not any(extended):
        return "fist"
    if math.dist(hand[4], hand[8]) < pinch_threshold * palm:
        return "left"
    if math.dist(hand[4], hand[12]) < pinch_threshold * palm:
        return "right"
    if extended == [True, True, False, False]:
        return "scroll"
    if extended[0]:
        return "move"
    return None


class VisionControl:
    def __init__(self, pointer, gate):
        self.pointer = pointer
        self.gate = gate
        self.reset()

    def reset(self):
        self.pointer.set_drag(False)
        self.position = None
        self.anchor = None
        self.since = None
        self.dwell_fired = False
        self.pose = None
        self.pose_since = None
        self.pose_fired = False
        self.scroll_origin = None
        self.last_target = None
        self.tuning = None

    def move(self, x, y, display):
        x = min(max(x, 0), 1) * (display.width - 1)
        y = min(max(y, 0), 1) * (display.height - 1)
        if self.position is not None:
            old_x, old_y = self.position
            x, y = old_x + self.tuning.smoothing * (x-old_x), old_y + self.tuning.smoothing * (y-old_y)
        if self.pointer.move(x, y) is False:
            return False
        self.position = x, y
        return True

    def consume(self, frame, mode, mapping, display, dwell_ms):
        if not self.gate.accepts(frame.at) or frame.luminance < 32:
            self.reset()
            return
        target = None
        if mode in ("Eye", "Combined"):
            if frame.gaze is None or mapping is None:
                self.reset()
                return
            target = mapping.point(frame.gaze)
        elif len(frame.hand) == 21:
            target = ((frame.hand[8][0] / frame.aspect - .15) / .7,
                      (frame.hand[8][1] - .15) / .7)
        movement = math.dist(target, self.last_target) if target and self.last_target else 0.
        self.last_target = target
        self.tuning = infer_visual(frame.luminance, frame.processing_ms, movement)
        if mode in ("Eye", "Combined") and not self.move(*target, display):
            if mode == "Combined" and (len(frame.hand) != 21 or (frame.handedness_score or 0) < .65):
                self.pointer.set_drag(False)
                self.pose = None
            self.anchor = None
            return
        if mode == "Eye":
            if self.anchor is None or math.dist(self.anchor, self.position) > 36:
                self.anchor, self.since, self.dwell_fired = self.position, frame.at, False
            if not self.dwell_fired and frame.at - self.since >= dwell_ms / 1000 * self.tuning.dwell_scale:
                self.dwell_fired = self.pointer.click() is not False
            return
        if len(frame.hand) != 21:
            if mode == "Combined":
                self.pointer.set_drag(False)
                self.pose = None
                self.pose_fired = False
            else:
                self.reset()
            return
        pose = hand_pose(frame.hand, self.tuning.gesture_threshold)
        if pose is None:
            self.reset()
            return
        if pose != self.pose:
            self.pose, self.pose_since, self.pose_fired = pose, frame.at, False
            self.scroll_origin = frame.hand[8][1]
        if (frame.handedness_score or 0) < .65:
            self.pointer.set_drag(False)
            self.pose = None
            if pose == "move" and mode == "Hand":
                self.move(*target, display)
            return
        if pose == "move" and mode == "Hand":
            self.move(*target, display)
        elif pose == "scroll":
            y = frame.hand[8][1]
            if abs(y - self.scroll_origin) >= .055:
                if self.pointer.scroll(1 if y < self.scroll_origin else -1) is not False:
                    self.scroll_origin = y
        elif pose in ("fist", "left", "right") and not self.pose_fired and (
            frame.at - self.pose_since >= (.55 if pose == "fist" else self.tuning.gesture_hold)
        ):
            if pose == "fist":
                self.pose_fired = self.pointer.set_drag(not self.pointer.dragging) is not False
            elif not self.pointer.dragging:
                self.pose_fired = self.pointer.click(right=pose == "right") is not False
