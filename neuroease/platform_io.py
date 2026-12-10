"""Windows pointer backend and emergency stop key state."""
import ctypes
from dataclasses import dataclass
import sys


@dataclass(frozen=True)
class Display:
    width: int
    height: int
    dpi: int


def enable_dpi_awareness():
    if sys.platform == "win32":
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


class WindowsPointer:
    def __init__(self):
        if sys.platform != "win32":
            raise OSError("System-wide pointer control requires Windows.")
        self.user32 = ctypes.windll.user32
        self.dragging = False

    def display(self):
        return Display(self.user32.GetSystemMetrics(0), self.user32.GetSystemMetrics(1),
                       self.user32.GetDpiForSystem())

    def emergency_pressed(self):
        return all(self.user32.GetAsyncKeyState(key) & 0x8000 for key in (0x11, 0x12, 0x1B))

    def move(self, x, y):
        if not self.user32.SetCursorPos(round(x), round(y)):
            raise OSError("Windows rejected cursor movement.")

    def click(self, right=False):
        down, up = (8, 16) if right else (2, 4)
        self.user32.mouse_event(down, 0, 0, 0, 0)
        self.user32.mouse_event(up, 0, 0, 0, 0)

    def scroll(self, amount):
        self.user32.mouse_event(0x800, 0, 0, ctypes.c_uint(amount * 120), 0)

    def set_drag(self, active):
        if self.dragging != active:
            self.user32.mouse_event(2 if active else 4, 0, 0, 0, 0)
            self.dragging = active


def microphones():
    import sounddevice
    return [(index, device["name"]) for index, device in enumerate(sounddevice.query_devices())
            if device["max_input_channels"] > 0]


def keyboard_input(values):
    """Send UTF-16 units or virtual-key events without using the clipboard."""
    from ctypes import wintypes

    class MouseInput(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("data", wintypes.DWORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    class KeyInput(ctypes.Structure):
        _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    class Payload(ctypes.Union):
        _fields_ = [("mouse", MouseInput), ("key", KeyInput)]

    class Input(ctypes.Structure):
        _fields_ = [("kind", wintypes.DWORD), ("payload", Payload)]

    def event(vk, scan, flags):
        return Input(1, Payload(key=KeyInput(vk, scan, flags, 0, 0)))

    events = (Input * len(values))(*(event(*value) for value in values))
    sent = ctypes.windll.user32.SendInput(len(events), events, ctypes.sizeof(Input))
    if sent != len(events):
        for vk, scan, flags in reversed(values[:sent]):
            if not flags & 2:
                release = (Input * 1)(event(vk, scan, flags | 2))
                ctypes.windll.user32.SendInput(1, release, ctypes.sizeof(Input))
        raise OSError("Windows blocked or interrupted keyboard input.")


def type_text(text):
    from struct import iter_unpack
    keyboard_input([(0, unit, 4 | transition)
                    for (unit,) in iter_unpack("<H", text.encode("utf-16-le"))
                    for transition in (0, 2)])


def shortcut(*keys):
    keyboard_input([(key, 0, 0) for key in keys] +
                   [(key, 0, 2) for key in reversed(keys)])


class SpokenFeedback:
    """Speak predefined status messages with Windows' installed offline voice."""
    PHRASES = {
        "dictation_on": "Dictation is on",
        "dictation_off": "Dictation is off",
        "paused": "Controls paused",
        "stopped": "Emergency stop",
        "resumed": "Controls resumed",
    }

    def __init__(self):
        self.process = None

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()

    def speak(self, status):
        from base64 import b64encode
        import os
        from pathlib import Path
        import subprocess

        self.stop()
        shell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        phrase = self.PHRASES.get(status, status)
        encoded = b64encode(phrase.encode("utf-8")).decode("ascii")
        command = (
            "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Speech; "
            "$speaker=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$text = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded}')); "
            "try { $speaker.Speak($text) } finally { $speaker.Dispose() }"
        )
        self.process = subprocess.Popen(
            [str(shell), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )



def battery_status():
    class PowerStatus(ctypes.Structure):
        _fields_ = [
            ("ac", ctypes.c_ubyte),
            ("flags", ctypes.c_ubyte),
            ("percentage", ctypes.c_ubyte),
            ("reserved", ctypes.c_ubyte),
            ("life", ctypes.c_uint32),
            ("full_life", ctypes.c_uint32),
        ]

    status = PowerStatus()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        raise OSError("Windows could not read the battery status.")
    level = status.percentage if status.percentage <= 100 else None
    return level, {0: False, 1: True}.get(status.ac)
