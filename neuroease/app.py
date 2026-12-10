"""Keyboard-accessible local desktop launcher and dwell interaction surface."""
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import subprocess
import sys
import time
import tkinter as tk
from tkinter import ttk

from neuroease.core import COMMANDS, ControlGate, Settings, data_directory, load_settings, save_settings

from neuroease.decision import DecisionManager
from neuroease.platform_io import enable_dpi_awareness
from neuroease.vision_panel import VisionPanel
from neuroease.voice_panel import VoicePanel

LOG = logging.getLogger(__name__)


def launch_windows(executable: str) -> None:
    if sys.platform != "win32":
        raise OSError("Opening Windows applications requires Windows.")
    application = Path(os.environ["SystemRoot"]) / "System32" / executable
    subprocess.Popen([str(application)], shell=False, cwd=application.parent)


class Desktop:
    def __init__(self, root: tk.Tk, settings_path: Path, startup_message: str):
        self.root = root
        self.settings_path = settings_path
        self.emergency_latched = False
        self.gate = ControlGate(launch_windows)
        self.decisions = DecisionManager(self.gate)
        self.pending = None
        self.active_dwell = Settings().dwell_ms
        self.status = tk.StringVar(value=startup_message or "Controls paused")
        self.dwell = tk.StringVar()
        try:
            self.dwell.set(str(load_settings(settings_path).dwell_ms))
        except (OSError, ValueError, TypeError):
            LOG.warning("Could not load dwell settings", exc_info=True)
            self.dwell.set(str(Settings().dwell_ms))
            self.status.set("Controls paused. Settings could not be read. Using defaults.")
        root.title("NeuroEase")
        root.minsize(530, 680)
        root.bind_all("<Escape>", self.stop)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Unmap>", self.on_unmap)
        body = ttk.Frame(root, padding=24)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="NeuroEase", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        ttk.Label(body, text="Application launcher").pack(anchor="w", pady=(0, 14))
        ttk.Label(body, textvariable=self.status, wraplength=440).pack(anchor="w", pady=(0, 14))
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=(0, 12))
        ttk.Button(controls, text="Enable controls", command=self.arm).pack(side="left")
        ttk.Button(controls, text="Stop (Esc)", command=self.stop).pack(side="left", padx=8)
        for command in COMMANDS:
            button = ttk.Button(body, text=command, command=lambda key=command: self.execute(key))
            button.pack(fill="x", pady=3)
            button.bind("<Enter>", lambda event, key=command: self.schedule(key))
            button.bind("<Leave>", self.cancel_dwell)
            button.bind("<ButtonPress-1>", self.cancel_dwell)
        settings = ttk.Frame(body)
        settings.pack(fill="x", pady=(14, 0))
        ttk.Label(settings, text="Pointer dwell (ms)").pack(side="left")
        ttk.Spinbox(settings, from_=600, to=3000, increment=100, width=7,
                    textvariable=self.dwell).pack(side="left", padx=8)
        ttk.Button(settings, text="Save", command=self.save).pack(side="left")

        self.vision = VisionPanel(body, self)
        self.voice = VoicePanel(body, self)

    def arm(self):
        try:
            self.active_dwell = self.validated_settings().dwell_ms
        except ValueError:
            self.status.set("Enter a dwell duration from 600 to 3000 ms.")
            return
        if self.vision.mode.get() in ("Eye", "Combined") and self.vision.mapping is None:
            self.status.set("Calibrate your gaze before enabling eye controls.")
            return
        self.emergency_latched = False
        self.gate.arm()
        self.status.set("Controls enabled. Hover over a command or activate its button.")

    def emergency_stop(self):
        self.emergency_latched = True
        self.stop()
        self.status.set("Emergency stop. Click Enable controls to unlock.")

    def stop(self, event=None):
        self.gate.stop()
        self.cancel_dwell()
        self.vision.safety_stop()
        self.voice.reset()
        self.status.set("Controls paused")

    def close(self):
        self.voice.stop(timeout=1)
        self.vision.close()
        self.root.destroy()

    def on_unmap(self, event):
        if event.widget is self.root and self.vision.mode.get() == "Preview" and not (
            self.voice.worker and self.voice.worker.thread.is_alive()
        ):
            self.stop()

    def cancel_dwell(self, event=None):
        if self.pending is not None:
            self.root.after_cancel(self.pending)
            self.pending = None

    def validated_settings(self):
        return Settings(dwell_ms=int(self.dwell.get()))

    def schedule(self, command):
        self.cancel_dwell()
        if self.gate.armed and self.vision.mode.get() == "Preview":
            try:
                delay = self.validated_settings().dwell_ms
            except ValueError:
                self.status.set("Enter a dwell duration from 600 to 3000 ms.")
                return
            self.pending = self.root.after(delay, self.complete_dwell, command)

    def complete_dwell(self, command):
        self.pending = None
        self.execute(command)

    def execute(self, command):
        self.cancel_dwell()
        try:
            observed_at = time.monotonic()
            if self.decisions.execute("manual", "launch", observed_at,
                                      lambda: self.gate.dispatch(command, observed_at)):
                self.status.set(f"Started {command.removeprefix('Open ')}")
            elif not self.gate.armed:
                self.status.set("Controls paused. Enable controls to launch an application.")
        except OSError as error:
            LOG.error("Windows application launch failed", exc_info=True)
            self.status.set(str(error))

    def save(self):
        try:
            save_settings(self.settings_path, self.validated_settings())
            self.status.set("Dwell settings saved.")
        except ValueError:
            self.status.set("Enter a dwell duration from 600 to 3000 ms.")
        except OSError:
            LOG.error("Could not save dwell settings", exc_info=True)
            self.status.set("Could not write dwell settings.")


def main():
    from argparse import ArgumentParser

    parser = ArgumentParser(description="NeuroEase desktop controls")
    parser.add_argument("--hands-free", action="store_true",
                        help="Start the microphone on launch with desktop actions paused.")
    options = parser.parse_args()
    directory = data_directory()
    startup_message = ""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(directory / "neuroease.log", maxBytes=262144,
                                      backupCount=2, encoding="utf-8")
        logging.basicConfig(handlers=[handler], level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(name)s %(message)s")
    except OSError:
        logging.basicConfig(level=logging.INFO)
        startup_message = "Controls paused. Local logging is unavailable."
    try:
        enable_dpi_awareness()
        root = tk.Tk()
    except tk.TclError:
        LOG.exception("Could not initialize the desktop display")
        raise SystemExit("NeuroEase needs a graphical desktop.") from None
    desktop = Desktop(root, directory / "settings.json", startup_message)

    def stop_on_callback_error(kind, value, trace):
        LOG.error("Desktop callback failed", exc_info=(kind, value, trace))
        desktop.stop()
        desktop.status.set("Controls paused after an error. See the local log.")

    root.report_callback_exception = stop_on_callback_error
    if options.hands_free:
        root.after_idle(desktop.voice.start)
    root.mainloop()
