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
            raise OSError("Windows could not move the pointer; check desktop permissions.")

    def click(self, right=False):
        down, up = (8, 16) if right else (2, 4)
        self._mouse([(down,0),(up,0)])

    def scroll(self, amount):
        self._mouse([(0x800,amount*120)])

    def horizontal_scroll(self, amount):
        self._mouse([(0x1000,amount*120)])

    def position(self):
        from ctypes import wintypes
        pt=wintypes.POINT()
        if not self.user32.GetCursorPos(ctypes.byref(pt)):
            raise OSError("Windows could not read pointer position.")
        return pt.x,pt.y

    def move_relative(self, dx, dy):
        from ctypes import wintypes
        point=wintypes.POINT()
        if not self.user32.GetCursorPos(ctypes.byref(point)):
            raise OSError("Could not read cursor position")
        display=self.display()
        self.move(min(max(point.x+dx,0),display.width-1),min(max(point.y+dy,0),display.height-1))

    def double_click(self):
        self._mouse([(2,0),(4,0),(2,0),(4,0)])

    def _mouse(self, events):
        from ctypes import wintypes
        class Mouse(ctypes.Structure):
            _fields_=[("dx",wintypes.LONG),("dy",wintypes.LONG),("data",wintypes.DWORD),
                      ("flags",wintypes.DWORD),("time",wintypes.DWORD),("extra",ctypes.c_size_t)]
        class Payload(ctypes.Union):
            _fields_=[("mouse",Mouse)]
        class Input(ctypes.Structure):
            _fields_=[("kind",wintypes.DWORD),("payload",Payload)]
        items=(Input*len(events))(*(Input(0,Payload(mouse=Mouse(0,0,data&0xffffffff,flag,0,0))) for flag,data in events))
        sent=self.user32.SendInput(len(items),items,ctypes.sizeof(Input))
        if sent!=len(items):
            # A partially sent click can leave a down event. Release only if needed.
            for down,up in ((2,4),(8,16)):
                held=False
                for flag,_ in events[:sent]:
                    if flag==down: held=True
                    if flag==up: held=False
                if held:
                    release=(Input*1)(Input(0,Payload(mouse=Mouse(0,0,0,up,0,0))))
                    self.user32.SendInput(1,release,ctypes.sizeof(Input))
            raise OSError("Windows blocked mouse input (possibly an elevated or secure window).")

    def set_drag(self, active):
        if self.dragging != active:
            self._mouse([(2 if active else 4,0)])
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
        import os
        from pathlib import Path
        import subprocess

        self.stop()
        shell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        phrase = self.PHRASES.get(status, status)
        command = (
            "$ErrorActionPreference='Stop'; [Console]::InputEncoding=[System.Text.Encoding]::UTF8; Add-Type -AssemblyName System.Speech; "
            "$speaker=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "try { $speaker.Speak([Console]::ReadLine()) } finally { $speaker.Dispose() }"
        )
        self.process = subprocess.Popen(
            [str(shell), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        with self.process.stdin as stream:
            stream.write((phrase.replace("\n", " ") + "\n").encode("utf-8"))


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

def read_clipboard_text():
    """Read Unicode clipboard text only on explicit request. Do not modify clipboard."""
    if sys.platform!="win32":
        raise OSError("Clipboard reading requires Windows.")
    user32=ctypes.windll.user32
    kernel32=ctypes.windll.kernel32
    user32.GetClipboardData.restype=ctypes.c_void_p
    kernel32.GlobalLock.argtypes=[ctypes.c_void_p]
    kernel32.GlobalLock.restype=ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes=[ctypes.c_void_p]
    if not user32.OpenClipboard(None):
        raise OSError("Clipboard is busy.")
    try:
        handle=user32.GetClipboardData(13)
        if not handle:
            return ""
        address=kernel32.GlobalLock(handle)
        if not address:
            raise OSError("Unable to read clipboard.")
        try:
            kernel32.GlobalSize.argtypes=[ctypes.c_void_p]
            kernel32.GlobalSize.restype=ctypes.c_size_t
            size=min(kernel32.GlobalSize(handle)//2,4001)
            return ctypes.wstring_at(address,size).split("\0",1)[0]
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()

def focused_window():
    if sys.platform != "win32":
        return None
    ctypes.windll.user32.GetForegroundWindow.restype=ctypes.c_void_p
    return ctypes.windll.user32.GetForegroundWindow()

def read_accessible_text():
    """Read the current UI Automation selection or accessible focused element."""
    try:
        import comtypes.client
        from comtypes import COMError
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen import UIAutomationClient as uia
        automation=comtypes.client.CreateObject(uia.CUIAutomation,interface=uia.IUIAutomation)
        element=automation.GetFocusedElement()
        if not element or element.CurrentIsPassword:
            return ""
        try:
            pattern=element.GetCurrentPattern(10014).QueryInterface(uia.IUIAutomationTextPattern)
            selection=pattern.GetSelection()
            selected=" ".join(selection.GetElement(i).GetText(4000) for i in range(selection.Length)).strip()
            if selected:
                return selected[:4000]
            return (pattern.DocumentRange.GetText(4000) or "").strip()
        except (COMError,AttributeError,ValueError):
            return str(element.CurrentName or "")[:4000]
    except (ImportError,OSError,AttributeError,RuntimeError):
        return ""
    except Exception as exc:
        # Native UIA failures are common in inaccessible applications. Don't log content.
        if type(exc).__name__=="COMError":
            return ""
        raise

def lock_workstation():
    if sys.platform!="win32" or not ctypes.windll.user32.LockWorkStation():
        raise OSError("Windows could not lock the workstation.")
