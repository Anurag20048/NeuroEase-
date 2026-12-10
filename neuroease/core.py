"""Local profiles and a control gate shared by input adapters."""
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import tempfile
import time
from typing import Callable

COMMANDS = {
    "Open Notepad": "notepad.exe",
    "Open Calculator": "calc.exe",
    "Open File Explorer": "explorer.exe",
}


def data_directory() -> Path:
    return Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local" / "share") / "NeuroEase"


@dataclass(frozen=True)
class Settings:
    dwell_ms: int = 1200

    def __post_init__(self):
        if type(self.dwell_ms) is not int or not 600 <= self.dwell_ms <= 3000:
            raise ValueError("Dwell duration must be between 600 and 3000 ms.")


def load_settings(path: Path) -> Settings:
    try:
        return Settings(**json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return Settings()


def save_settings(path: Path, settings: Settings) -> None:
    write_json(path, asdict(settings))


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, mode="w", encoding="utf-8", delete=False
    ) as temporary:
        temporary_path = Path(temporary.name)
        try:
            json.dump(payload, temporary, allow_nan=False)
            temporary.flush()
            os.fsync(temporary.fileno())
        except (OSError, ValueError):
            temporary.close()
            temporary_path.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


class ControlGate:
    """Run on the GUI thread so an action and a stop cannot interleave."""
    def __init__(self, launch: Callable[[str], None], clock=time.monotonic):
        self._launch = launch
        self._clock = clock
        self._armed_since = None
        self._last_action = float("-inf")

    @property
    def armed(self) -> bool:
        return self._armed_since is not None

    def arm(self) -> None:
        self._armed_since = self._clock()

    def stop(self) -> None:
        self._armed_since = None

    def accepts(self, observed_at: float) -> bool:
        now = self._clock()
        return (
            self._armed_since is not None
            and math.isfinite(observed_at)
            and self._armed_since <= observed_at <= now
            and now - observed_at <= 0.5
        )

    def dispatch(self, command: str, observed_at: float) -> bool:
        now = self._clock()
        if not self.accepts(observed_at) or now - self._last_action < 1 or command not in COMMANDS:
            return False
        self._last_action = now
        self._launch(COMMANDS[command])
        return True
