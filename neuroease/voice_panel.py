"""Voice controls evaluated on the same UI thread as the pointer gate."""
from queue import Empty
import time
import tkinter as tk
from tkinter import ttk

from neuroease.assistant_actions import run_action
from neuroease.core import COMMANDS
from neuroease.platform_io import SpokenFeedback, battery_status, shortcut, type_text
from neuroease.voice import KEYBOARD_COMMANDS, VoiceRouter, VoiceWorker


class VoicePanel:
    def __init__(self, parent, desktop):
        self.desktop = desktop
        self.router = VoiceRouter()
        self.worker = None
        self.voice_paused = False
        self.feedback = SpokenFeedback()
        self.feedback_ended_at = float('-inf')
        self.feedback_was_playing = False
        self.use_feedback = tk.BooleanVar(value=True)
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=6)
        self.device = tk.StringVar(value="")
        self.status = tk.StringVar(value="Voice off")
        ttk.Label(frame, text="Mic index (blank = default)").pack(side="left")
        ttk.Entry(frame, width=4, textvariable=self.device).pack(side="left", padx=4)
        ttk.Button(frame, text="Start voice", command=self.start).pack(side="left")
        ttk.Button(frame, text="Stop voice", command=self.stop).pack(side="left", padx=4)
        ttk.Button(frame, text="Test speaker", command=lambda: self.speak(
            "NeuroEase speaker test.", force=True)).pack(side="left")
        ttk.Checkbutton(parent, text="Speak voice status", variable=self.use_feedback).pack(anchor="w")
        ttk.Label(parent, textvariable=self.status, wraplength=440).pack(anchor="w")

    def start(self):
        if not self.desktop.vision.pointer:
            self.status.set("Voice desktop control requires Windows.")
            return
        if self.worker and self.worker.thread.is_alive():
            return
        try:
            device = int(self.device.get()) if self.device.get().strip() else None
        except ValueError:
            self.status.set("Enter a microphone index or leave the field blank.")
            return
        self.worker = VoiceWorker(device)
        self.worker.start()
        self.status.set("Opening microphone. Say Hey Neuro Ease or Hey Jarvis.")

    def stop(self, timeout=0):
        self.reset()
        if self.worker:
            self.worker.stop(timeout)
        self.status.set("Voice off")

    def reset(self):
        self.feedback.stop()
        self.router.reset()
        self.voice_paused = False

    def speak(self, key, force=False):
        if force or self.use_feedback.get():
            try:
                self.feedback.speak(key)
                self.feedback_was_playing = True
            except OSError:
                self.status.set(self.status.get() + " Spoken feedback is unavailable.")

    def poll(self):
        if self.feedback.process and self.feedback.process.poll() is None:
            self.feedback_was_playing = True
        elif self.feedback_was_playing:
            self.feedback_was_playing = False
            self.feedback_ended_at = time.monotonic()
            if self.feedback.process.returncode:
                self.status.set("Spoken feedback failed. Check your Windows audio output.")
        if not self.worker:
            return
        try:
            utterance = self.worker.output.get_nowait()
        except Empty:
            return
        if isinstance(utterance, str):
            self.status.set(utterance)
            if utterance.startswith("Microphone ready"):
                self.speak("Microphone ready. Enable controls to use voice commands.")
            else:
                self.reset()
            return
        if self.worker.stop_requested.is_set() or not 0 <= time.monotonic() - utterance.at <= .5:
            return
        result = self.router.route(utterance)
        if not result:
            return
        action, text = result
        desktop = self.desktop
        if action == "text" and (self.feedback_was_playing or
                                  utterance.at - self.feedback_ended_at < 1):
            return
        if action == "emergency stop":
            desktop.emergency_stop()
            self.status.set("Emergency stop. Re-enable controls in the app.")
            self.speak("stopped")
        elif action in ("hand mode", "voice mode"):
            self.switch_mode(action)
        elif action == "pause controls" and desktop.gate.armed:
            desktop.stop()
            self.voice_paused = True
            self.status.set("Paused. Say Hey Neuro Ease, resume controls.")
            self.speak("paused")
        elif action == "resume controls" and self.voice_paused:
            self.voice_paused = False
            desktop.arm()
            if desktop.gate.armed:
                self.speak("resumed")
        elif desktop.gate.accepts(utterance.at):
            try:
                accepted = desktop.decisions.execute(
                    "voice", "click" if action == "right click" else action, utterance.at,
                    lambda: self.perform(action, text, utterance.at),
                    confidence=utterance.confidence,
                )
                if not accepted and action != "text":
                    self.respond("That action was blocked. Try again in a moment.")
            except OSError:
                desktop.stop()
                self.respond("Windows could not complete that action. Controls are paused.")

    def switch_mode(self, action):
        desktop = self.desktop
        if desktop.emergency_latched:
            self.respond("Emergency stop is active. Click Enable controls to unlock.")
            return

        desktop.stop()
        hand_mode = action == "hand mode"
        desktop.vision.mode.set("Hand" if hand_mode else "Preview")
        if hand_mode:
            desktop.vision.start()
        desktop.arm()
        if desktop.gate.armed:
            self.respond("Hand mode enabled. Point when the camera sees your hand."
                         if hand_mode else "Voice controls enabled.")

    def respond(self, message):
        self.status.set(message)
        self.speak(message)

    def perform(self, action, text, at):
        pointer = self.desktop.vision.pointer
        if action in COMMANDS:
            if not self.desktop.gate.dispatch(action, at):
                return False
            self.respond(f"Opening {action.removeprefix('Open ')}.")
        elif action.startswith("assistant:"):
            self.respond(run_action(
                action.removeprefix("assistant:"),
                lambda command: self.desktop.gate.dispatch(command, at),
                battery_status,
            ))
        elif action == "start dictation":
            self.router.dictating = True
            self.status.set("Dictation on. Say Hey Neuro Ease, stop dictation.")
            self.speak("dictation_on")
        elif action == "stop dictation":
            self.router.dictating = False
            self.status.set("Dictation off.")
            self.speak("dictation_off")
        elif action == "text":
            type_text(text + " ")
        elif action in ("click", "right click"):
            if pointer.dragging:
                return False
            pointer.click(right=action == "right click")
        elif action in ("scroll up", "scroll down"):
            pointer.scroll(3 if action == "scroll up" else -3)
        elif action in KEYBOARD_COMMANDS:
            shortcut(*KEYBOARD_COMMANDS[action])
