"""Desktop controls for capture, calibration and system pointer interaction."""
import logging
from queue import Empty, Queue
import statistics
from threading import Thread
import time
import tkinter as tk
from tkinter import ttk

from neuroease.core import data_directory
from neuroease.decision import VisualPointer
from neuroease.interaction import GazeMapping, VisionControl, calibration_targets
from neuroease.platform_io import WindowsPointer, microphones
from neuroease.vision import VisionConfig, VisionWorker
from neuroease.gestures import classify
from neuroease.watchdog import Watchdog

LOG = logging.getLogger(__name__)


class VisionPanel:
    def __init__(self, parent, desktop):
        self.desktop = desktop
        self.root = desktop.root
        self.worker = None
        self.last_frame = None
        self.mapping = None
        self.calibration = None
        self.devices = Queue(maxsize=1)
        self.probing = False
        try:
            self.pointer = WindowsPointer()
        except OSError:
            self.pointer = None
        self.visual_pointer = VisualPointer(self.pointer, desktop.decisions) if self.pointer else None
        self.control = VisionControl(self.visual_pointer, desktop.gate) if self.visual_pointer else None
        self.watchdog=Watchdog(self.pointer,desktop.decisions) if self.pointer else None
        if self.watchdog:
            self.watchdog.start()
        frame = ttk.LabelFrame(parent, text="Camera and system pointer", padding=10)
        frame.pack(fill="x", pady=(14, 0))
        self.mode = tk.StringVar(value="Preview")
        self.camera = tk.StringVar(value="0")
        self.status = tk.StringVar(value="Camera off")
        self.audio_status = tk.StringVar(value="")
        controls = ttk.Frame(frame)
        controls.pack(fill="x")
        ttk.Label(controls, text="Camera index").pack(side="left")
        ttk.Spinbox(controls, from_=0, to=16, textvariable=self.camera, width=4).pack(side="left", padx=4)
        ttk.Button(controls, text="Start camera", command=self.start).pack(side="left", padx=4)
        ttk.Button(controls, text="Stop camera", command=self.stop_camera).pack(side="left")
        modes = ttk.Frame(frame)
        modes.pack(fill="x", pady=4)
        combo = ttk.Combobox(modes, values=("Preview", "Eye", "Hand", "Touchpad", "Combined", "Auto"), textvariable=self.mode,
                             width=9, state="readonly")
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda event: self.desktop.stop())
        for count in (5, 9):
            ttk.Button(modes, text=f"Calibrate ({count})",
                       command=lambda points=count: self.start_calibration(points)).pack(side="left", padx=4)
        tune=ttk.Frame(frame)
        tune.pack(fill="x",pady=3)
        self.sensitivity=tk.DoubleVar(value=1.)
        self.gain=tk.DoubleVar(value=1.0)
        self.dwell_enabled=tk.BooleanVar(value=True)
        speed=ttk.Frame(frame)
        speed.pack(fill="x")
        ttk.Label(speed,text="Touchpad speed").pack(side="left")
        ttk.Scale(speed,from_=.4,to=2.4,variable=self.gain).pack(side="left",fill="x",expand=True)
        ttk.Button(speed,text="Windows keyboard",command=desktop.keyboard).pack(side="right")
        ttk.Label(tune,text="Pinch sensitivity").pack(side="left")
        ttk.Scale(tune,from_=.7,to=1.4,variable=self.sensitivity).pack(side="left",fill="x",expand=True,padx=4)
        ttk.Checkbutton(tune,text="Dwell click",variable=self.dwell_enabled).pack(side="left")
        ttk.Label(frame, textvariable=self.status, wraplength=480).pack(anchor="w")
        ttk.Label(frame, text="Global stop: Ctrl+Alt+Esc on Windows").pack(anchor="w")
        self.preview = ttk.Label(frame)
        self.preview.pack(anchor="w")
        ttk.Button(frame, text="Find microphones", command=self.find_microphones).pack(anchor="w")
        ttk.Label(frame, textvariable=self.audio_status, wraplength=440).pack(anchor="w")
        self.poll_id = self.root.after(25, self.poll)

    def start(self):
        if self.worker and self.worker.thread.is_alive():
            return
        try:
            camera = int(self.camera.get())
            if not 0 <= camera <= 16:
                raise ValueError
        except ValueError:
            self.status.set("Camera index must be between 0 and 16.")
            return
        self.last_frame = None
        self.worker = VisionWorker(VisionConfig(camera=camera))
        self.mapping = None
        try:
            self.mapping = GazeMapping.load(self.calibration_path, self.calibration_identity())
        except (OSError, ValueError, KeyError, TypeError):
            LOG.warning("Saved calibration could not be loaded", exc_info=True)
        self.worker.start()
        self.status.set("Opening camera and loading models.")

    def stop_camera(self):
        self.desktop.stop()
        if self.worker:
            self.worker.stop()
        self.last_frame = None
        self.preview.configure(image="")
        self.preview.image = None
        self.status.set("Camera off")

    def safety_stop(self):
        if self.control:
            self.control.reset()
        self.end_calibration()

    def close(self):
        self.root.after_cancel(self.poll_id)
        if self.watchdog:
            self.watchdog.close()
        self.stop_camera()
        if self.worker:
            self.worker.stop(timeout=1)

    def find_microphones(self):
        if self.probing:
            return
        self.probing = True
        self.audio_status.set("Checking input devices.")
        Thread(target=self.discover, name="NeuroEase microphone discovery", daemon=True).start()

    def discover(self):
        try:
            devices = microphones()
            result = ", ".join(f"{index}: {name}" for index, name in devices)
            self.devices.put_nowait(result or "No microphone input devices found.")
        except Exception as error:
            LOG.exception("Microphone device discovery failed")
            self.devices.put_nowait(f"Microphone discovery failed: {error}")

    def poll(self):
        self.poll_id = self.root.after(25, self.poll)
        if self.watchdog:
            self.watchdog.heartbeat()
            if self.watchdog.triggered.is_set():
                self.watchdog.triggered.clear()
                self.desktop.stop()
                self.desktop.status.set("Emergency stop / UI timeout. Use Enable controls manually to unlock.")
        self.desktop.voice.poll()
        try:
            self.audio_status.set(self.devices.get_nowait())
            self.probing = False
        except Empty:
            pass
        if self.control and self.last_frame and time.monotonic() - self.last_frame.at > .5:
            self.control.reset()
            self.control.latched="lost"
        if not self.worker or self.worker.stop_requested.is_set():
            return
        try:
            frame = self.worker.latest.get_nowait()
        except Empty:
            return
        if isinstance(frame, str):
            self.stop_camera()
            self.status.set(frame)
            return
        from PIL import ImageTk
        self.last_frame = frame
        self.preview.image = ImageTk.PhotoImage(frame.preview, master=self.root)
        self.preview.configure(image=self.preview.image)
        self.status.set(f"{frame.fps:.1f} FPS | {frame.processing_ms:.0f} ms | "
                        f"Iris {'detected' if frame.gaze else 'unavailable'} | "
                        f"Hand {'detected' if frame.hand else 'unavailable'}"
                        + (" | Low light" if frame.luminance < 32 else ""))
        diagnostic=classify(frame.hand, .40*self.sensitivity.get())
        self.status.set(self.status.get()+" | Pose: "+(diagnostic.name or "unknown")+" ("+diagnostic.detail+")")
        if self.calibration:
            self.calibration_frame(frame)
        elif self.control and self.mode.get() in ("Eye", "Hand", "Touchpad", "Combined", "Auto") and self.desktop.gate.armed:
            self.control.gain=self.gain.get()
            self.control.pinch_scale=self.sensitivity.get()
            self.control.dwell_enabled=self.dwell_enabled.get()
            self.visual_pointer.observed_at = frame.at
            prior=self.desktop.decisions.history[-1] if self.desktop.decisions.history else None
            self.control.consume(frame, self.mode.get(), self.mapping, self.pointer.display(),
                                 self.desktop.active_dwell)
            self.status.set(self.status.get()+" | "+self.control.message)
            if self.control.tuning:
                self.status.set(self.status.get() + f" | Fuzzy quality {self.control.tuning.reliability:.2f}")
            if self.desktop.decisions.history and self.desktop.decisions.history[-1] is not prior:
                last=self.desktop.decisions.history[-1]
                self.status.set(self.status.get()+f" | {last.action}: {last.outcome} ({last.reason})")

    @property
    def calibration_path(self):
        return data_directory() / f"gaze-camera-{self.worker.config.camera}.json"

    def calibration_identity(self):
        if self.pointer:
            display = self.pointer.display()
            return [display.width, display.height, display.dpi]
        return [self.root.winfo_screenwidth(), self.root.winfo_screenheight()]

    def start_calibration(self, count):
        if not self.worker or not self.worker.thread.is_alive() or self.worker.stop_requested.is_set():
            self.status.set("Start the camera before calibrating.")
            return
        self.desktop.stop()
        window = tk.Toplevel(self.root)
        window.title("NeuroEase gaze calibration")
        screen_width = window.winfo_screenwidth()
        screen_height = window.winfo_screenheight()
        window.geometry(f"{screen_width}x{screen_height}+0+0")
        window.attributes("-fullscreen", True)
        window.protocol("WM_DELETE_WINDOW", self.end_calibration)
        canvas = tk.Canvas(window, bg="#12151b", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        window.focus_force()
        self.calibration = {
            "window": window, "canvas": canvas, "targets": calibration_targets(count),
            "features": [], "samples": [], "started": time.monotonic(),
        }
        window.update_idletasks()
        self.show_target()

    def show_target(self):
        state = self.calibration
        index = len(state["features"])
        canvas = state["canvas"]
        x, y = state["targets"][index]
        x, y = x * canvas.winfo_width(), y * canvas.winfo_height()
        canvas.delete("all")
        color = "#90e0aa" if state.get("candidate") else "#ffce6a"
        canvas.create_oval(x-11, y-11, x+11, y+11, fill=color, outline="")
        canvas.create_text(canvas.winfo_width() / 2, 30, fill="white",
                           text=f"Look at the dot and hold your head still. "
                                f"Target {index+1}/{len(state['targets'])}. Esc cancels.")

    def calibration_frame(self, frame):
        state = self.calibration
        elapsed = frame.at - state["started"]
        if elapsed > 12:
            self.end_calibration()
            self.desktop.status.set("Calibration timed out. Check camera position and lighting.")
            return
        if elapsed < .8 or not frame.gaze or frame.luminance < 32:
            return
        state["samples"].append(frame.gaze)
        if elapsed < 1.6 or len(state["samples"]) < 8:
            return
        state["features"].append(tuple(statistics.median(axis) for axis in zip(*state["samples"])))
        if len(state["features"]) == len(state["targets"]):
            try:
                candidate = state.get("candidate")
                if candidate is None:
                    state["candidate"] = GazeMapping.fit(state["features"], state["targets"])
                    state["targets"] = ((.32, .27), (.72, .41), (.39, .73), (.67, .79))
                    state["features"].clear()
                else:
                    canvas = state["canvas"]
                    rms, maximum = candidate.validation_error(
                        state["features"], state["targets"], canvas.winfo_width(), canvas.winfo_height()
                    )
                    diagonal=(canvas.winfo_width()**2+canvas.winfo_height()**2)**.5
                    if rms>diagonal*.12 or maximum>diagonal*.22:
                        raise ValueError(f"Validation failed ({rms:.0f}px RMS). Keep your head still and recalibrate.")
                    candidate.save(self.calibration_path, self.calibration_identity())
                    self.mapping = candidate
                    self.mode.set("Eye")
                    self.desktop.status.set(
                        f"Calibration saved. Four validation targets: {rms:.0f} px RMS, "
                        f"{maximum:.0f} px worst error."
                    )
                    self.end_calibration()
                    return
            except (OSError, ValueError) as error:
                self.desktop.status.set(f"Calibration: {error}")
                self.end_calibration()
                return
        state["samples"].clear()
        state["started"] = time.monotonic()
        self.show_target()

    def end_calibration(self):
        if self.calibration:
            self.calibration["window"].destroy()
            self.calibration = None
