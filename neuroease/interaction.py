"""Calibration and guarded vision-to-pointer state machine."""
import json
from neuroease.touchpad import AirPad
import math
from dataclasses import dataclass

from neuroease.core import write_json
from neuroease.fusion import infer_visual
from neuroease.gestures import classify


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


def hand_pose(hand, pinch_threshold=.34, previous=None):
    return classify(hand, pinch_threshold, previous).name


class VisionControl:
    """Mode-aware recognition and temporal gesture state, independent of the OS."""
    def __init__(self, pointer, gate):
        self.pointer = pointer
        self.gate = gate
        self.pad=AirPad()
        self.gain=1.0
        self.pinch_scale = 1.0
        self.dwell_enabled = True
        self.reset()

    def reset(self):
        self.pad.clear()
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
        self.last_at = None
        self.mode = None
        self.latched = None
        self.neutral_since = None
        self.message = "Waiting for a valid input"

    def move(self, x, y, display):
        if not all(math.isfinite(v) for v in (x,y)):
            return False
        x = min(max(x, 0), 1) * (display.width - 1)
        y = min(max(y, 0), 1) * (display.height - 1)
        if self.position is not None:
            old_x, old_y = self.position
            # Faster for long moves, stronger smoothing near fixation.
            alpha = max(self.tuning.smoothing, .58 if math.hypot(x-old_x,y-old_y)>120 else .27)
            x, y = old_x + alpha * (x-old_x), old_y + alpha * (y-old_y)
        if self.pointer.move(x, y) is False:
            self.message = "Pointer movement blocked by arbitration"
            return False
        self.position = x, y
        return True

    def consume(self, frame, mode, mapping, display, dwell_ms):
        # Loss of a fresh frame, poor lighting, or a mode transition cancels timers.
        if (not self.gate.accepts(frame.at) or frame.luminance < 32
                or not math.isfinite(frame.processing_ms)):
            active=self.gate.armed
            self.reset()
            if active:
                self.latched="lost"
            self.message = "Paused, stale frame, or insufficient light"
            return
        if self.mode != mode:
            lost=self.latched=="lost"
            self.reset()
            self.mode=mode
            if lost:
                self.latched="lost"
        if self.last_at is not None and (frame.at <= self.last_at or frame.at-self.last_at > .4):
            if frame.at <= self.last_at:
                return
            self.reset()
            self.mode = mode
            # A lost frame must not complete a gesture hold.
            self.latched = "lost"
        self.last_at = frame.at
        gaze_target = mapping.point(frame.gaze) if mapping and frame.gaze is not None else None
        hand_target = None
        if len(frame.hand) == 21 and frame.aspect > 0:
            hand_target = ((frame.hand[8][0]/frame.aspect-.08)/.84,
                           (frame.hand[8][1]-.08)/.84)
        # Combined mode preserves gaze pointing and falls back to hand pointing if gaze is lost.
        target = gaze_target if mode in ("Eye", "Combined") and gaze_target is not None else (
            hand_target if mode in ("Hand","Touchpad","Combined","Auto") else None)
        if mode == "Auto" and hand_target is None:
            target = gaze_target
        if target is None or not all(math.isfinite(x) for x in target):
            self.pointer.set_drag(False)
            self.pad.clear()
            self.anchor = self.pose = self.position = self.last_target = None
            self.latched = "lost"
            self.message = "No reliable pointer target; show your hand or recalibrate gaze"
            return
        movement = math.dist(target,self.last_target) if self.last_target is not None else 0.
        self.last_target = target
        self.tuning = infer_visual(frame.luminance,frame.processing_ms,movement)
        if hasattr(self.pointer,"quality"):
            self.pointer.quality=self.tuning.reliability
        use_gaze = mode=="Eye" or (mode=="Combined" and gaze_target is not None) or (mode=="Auto" and hand_target is None)
        # Eye mode only: intentional dwell; normal blinks never count as clicks.
        if mode=="Auto" and use_gaze:
            self.pointer.set_drag(False)
            self.pose=None
            self.latched="lost"
            self.anchor=None
            self.move(*target,display)
            self.message="Auto: gaze pointer; use voice or hand to click"
            return
        if mode == "Eye":
            if not self.move(*target,display):
                self.anchor = None
                return
            if self.anchor is None or math.dist(self.anchor,self.position)>max(24,display.width*.018):
                self.anchor,self.since,self.dwell_fired = self.position,frame.at,False
            elapsed = frame.at-self.since
            required = dwell_ms/1000*self.tuning.dwell_scale
            self.message = f"Gaze dwell {min(100,round(elapsed/max(required,.1)*100))}%" if self.dwell_enabled else "Gaze pointer; dwell disabled"
            if self.dwell_enabled and not self.dwell_fired and elapsed>=required:
                accepted=self.pointer.click() is not False
                self.dwell_fired=True
                self.message = "Dwell click executed; look elsewhere to rearm" if accepted else "Dwell blocked; look elsewhere to retry"
            return
        if hand_target is None:
            self.pointer.set_drag(False)
            self.pose = None
            self.latched = "lost"
            if use_gaze:
                self.move(*target, display)
            self.message = "Gaze active; show hand to click or scroll"
            return
        threshold = min(.60, max(.18, self.tuning.gesture_threshold*1.35*self.pinch_scale))
        pose = hand_pose(frame.hand,threshold,self.pose)
        if pose != self.pose:
            self.pose,self.pose_since,self.pose_fired = pose,frame.at,False
            self.scroll_origin = frame.hand[8][1]
        # Click/fist requires a neutral release before the next action.
        if pose in (None,"move","scroll","open"):
            if self.neutral_since is None:
                self.neutral_since = frame.at
            if frame.at-self.neutral_since >= .10:
                self.latched = None
        else:
            self.neutral_since = None
        if pose == "open":
            self.pointer.set_drag(False)
        pointing=pose=="move" or (mode=="Touchpad" and pose=="open")
        if mode in ("Hand","Touchpad") and pointing:
            if mode=="Touchpad":
                cursor=self.pointer.position()
                sample=frame.hand[9] if pose=="open" else frame.hand[8]
                dest=self.pad.step(pose,sample,cursor,display,self.gain)
                if dest!=cursor and self.pointer.move(*dest) is False:
                    self.pad.clear()
                    self.message="Pointer temporarily blocked"
                    return
                self.position=dest
            elif not self.move(*target,display):
                self.pad.clear()
                return
            self.message=self.pad.dwell(self.position,frame.at,dwell_ms/1000,
                self.dwell_enabled and not self.pointer.dragging,self.pointer.click)
            return
        self.pad.clear()
        if pose == "move" or (use_gaze and pose in (None,"open")):
            self.move(*target,display)
        elif pose=="scroll" and self.scroll_origin is not None:
            y=frame.hand[8][1]
            if abs(y-self.scroll_origin)>=.038 and frame.at-self.pose_since>=.12:
                if self.pointer.scroll(1 if y<self.scroll_origin else -1) is not False:
                    self.scroll_origin=y
        elif pose in ("fist","left","right") and not self.pose_fired and self.latched is None:
            hold=.40 if pose=="fist" else self.tuning.gesture_hold
            if frame.at-self.pose_since>=hold:
                if pose=="fist":
                    self.pose_fired=self.pointer.set_drag(not self.pointer.dragging) is not False
                elif not self.pointer.dragging:
                    self.pose_fired=self.pointer.click(right=pose=="right") is not False
                    if self.position is not None:
                        self.pad.locked_at=self.position
                self.latched=pose
        if pose is None and self.pointer.dragging:
            self.pointer.set_drag(False)
        self.message = f"Gesture: {pose or 'neutral / ambiguous'}" + (
            " | executed, release to rearm" if self.pose_fired else
            " | release first" if self.latched and pose in ("fist","left","right") else "")
