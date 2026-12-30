"""Central arbitration for desktop input on the application event thread."""
from collections import deque
from dataclasses import dataclass
import math
import time
from threading import RLock
from neuroease.fusion import infer_action_quality


@dataclass(frozen=True)
class Decision:
    source: str
    action: str
    outcome: str
    reason: str = ""


class DecisionManager:
    """Validate once at the OS boundary and suppress visual input during voice actions."""

    def __init__(self, gate, clock=time.monotonic):
        self.gate = gate
        self.clock = clock
        self.history = deque(maxlen=200)
        self.lock = RLock()
        self.emergency_latched = False
        self.voice_priority_until = float("-inf")
        self.last_click = float("-inf")

    def execute(self, source, action, observed_at, operation, *, confidence=None, quality=None):
        with self.lock:
            return self._execute(source, action, observed_at, operation, confidence, quality)
    
    def _execute(self, source, action, observed_at, operation, confidence, quality):
        now = self.clock()
        reason=""
        if self.emergency_latched or not self.gate.accepts(observed_at):
            outcome,reason="reject","paused, emergency latch or stale event"
        elif source == "voice" and (
            confidence is None or not math.isfinite(confidence) or not (.55 if action=="text" else .72) <= confidence <= 1
        ):
            outcome,reason="reject","insufficient speech confidence"
        elif source=="vision" and quality is not None and (not math.isfinite(quality) or
                (action in ("click","drag") and infer_action_quality(quality,quality)<.40)):
            outcome,reason="wait","poor visual quality; hold or use voice"
        elif source == "vision" and now < self.voice_priority_until:
            outcome,reason="wait","voice action has temporary priority"
        elif action in ("click","double click") and now-self.last_click<.25:
            outcome,reason="wait","duplicate click cooldown"
        else:
            result=operation()
            if result is not False:
                if source=="voice":
                    self.voice_priority_until=now+.25
                if action in ("click","double click"):
                    self.last_click=now
                self.history.append(Decision(source,action,"execute","validated by safety and modality rules"))
                return True
            outcome,reason="reject","operation unavailable"
        self.history.append(Decision(source,action,outcome,reason))
        return False

    def emergency_stop(self, pointer):
        self.emergency_latched = True
        self.gate.stop()
        # Release immediately, even if the GUI thread is stuck inside an OS action.
        if pointer.dragging:
            pointer.set_drag(False)

    def arm(self, allow_emergency_reset=False):
        with self.lock:
            if self.emergency_latched and not allow_emergency_reset:
                return False
            self.emergency_latched = False
            self.gate.arm()
            return True

    def release_pointer(self, pointer):
        # Releasing an already-held button is cleanup and must work even after stop.
        with self.lock:
            if pointer.dragging:
                pointer.set_drag(False)


class VisualPointer:
    """Translate visual output to validated actions while preserving native cleanup."""

    def __init__(self, backend, decisions):
        self.backend = backend
        self.decisions = decisions
        self.observed_at = float("-inf")
        self.quality = None

    @property
    def dragging(self):
        return self.backend.dragging

    def position(self):
        return self.backend.position()

    def move(self, x, y):
        return self.decisions.execute("vision", "move", self.observed_at,
                                      lambda: self.backend.move(x, y), quality=self.quality)

    def click(self, right=False):
        return self.decisions.execute("vision", "click", self.observed_at,
                                      lambda: self.backend.click(right=right), quality=self.quality)

    def scroll(self, amount):
        return self.decisions.execute("vision", "scroll", self.observed_at,
                                      lambda: self.backend.scroll(amount), quality=self.quality)

    def set_drag(self, active):
        if not active:
            self.decisions.release_pointer(self.backend)
            return True
        return self.decisions.execute("vision", "drag", self.observed_at,
                                      lambda: self.backend.set_drag(True), quality=self.quality)
