"""Central arbitration for desktop input on the application event thread."""
from collections import deque
from dataclasses import dataclass
import math
import time


@dataclass(frozen=True)
class Decision:
    source: str
    action: str
    outcome: str


class DecisionManager:
    """Validate once at the OS boundary and suppress visual input during voice actions."""

    def __init__(self, gate, clock=time.monotonic):
        self.gate = gate
        self.clock = clock
        self.history = deque(maxlen=200)
        self.voice_priority_until = float("-inf")
        self.last_click = float("-inf")

    def execute(self, source, action, observed_at, operation, *, confidence=None):
        now = self.clock()
        if not self.gate.accepts(observed_at):
            outcome = "reject"
        elif source == "voice" and (
            confidence is None or not math.isfinite(confidence) or not .72 <= confidence <= 1
        ):
            outcome = "reject"
        elif source == "vision" and now < self.voice_priority_until:
            outcome = "wait"
        elif action == "click" and now - self.last_click < .25:
            outcome = "wait"
        else:
            result = operation()
            if result is not False:
                if source == "voice":
                    self.voice_priority_until = now + .25
                if action == "click":
                    self.last_click = now
                self.history.append(Decision(source, action, "execute"))
                return True
            outcome = "reject"
        self.history.append(Decision(source, action, outcome))
        return False

    def release_pointer(self, pointer):
        # Releasing an already-held button is cleanup and must work even after stop.
        if pointer.dragging:
            pointer.set_drag(False)


class VisualPointer:
    """Translate visual output to validated actions while preserving native cleanup."""

    def __init__(self, backend, decisions):
        self.backend = backend
        self.decisions = decisions
        self.observed_at = float("-inf")

    @property
    def dragging(self):
        return self.backend.dragging

    def move(self, x, y):
        return self.decisions.execute("vision", "move", self.observed_at,
                                      lambda: self.backend.move(x, y))

    def click(self, right=False):
        return self.decisions.execute("vision", "click", self.observed_at,
                                      lambda: self.backend.click(right=right))

    def scroll(self, amount):
        return self.decisions.execute("vision", "scroll", self.observed_at,
                                      lambda: self.backend.scroll(amount))

    def set_drag(self, active):
        if not active:
            self.decisions.release_pointer(self.backend)
            return True
        return self.decisions.execute("vision", "drag", self.observed_at,
                                      lambda: self.backend.set_drag(True))
