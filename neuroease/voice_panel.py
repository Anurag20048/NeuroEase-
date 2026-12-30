"""Voice controls evaluated on the same UI thread as the pointer gate."""
from queue import Empty
import time
import tkinter as tk
from tkinter import ttk

from neuroease.assistant_actions import run_action
from neuroease.core import COMMANDS
from neuroease.platform_io import SpokenFeedback, battery_status, shortcut, type_text, read_clipboard_text, focused_window, read_accessible_text
from neuroease.voice import KEYBOARD_COMMANDS, VoiceRouter, VoiceWorker
from neuroease.confirmation import Confirmation
from neuroease.platform_io import lock_workstation


class VoicePanel:
    def __init__(self, parent, desktop):
        self.desktop = desktop
        self.router = VoiceRouter()
        self.worker = None
        self.voice_paused = False
        self.feedback = SpokenFeedback()
        self.dictation_window = None
        self.confirmation=Confirmation()
        self.last_route_at = float("-inf")
        self.muted_until = float("-inf")
        self.feedback_ended_at = float('-inf')
        self.feedback_was_playing = False
        self.use_feedback = tk.BooleanVar(value=True)
        self.free_speech = tk.BooleanVar(value=False)
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=6)
        self.device = tk.StringVar(value="")
        self.status = tk.StringVar(value="Voice off")
        ttk.Label(frame, text="Mic index (blank = default)").pack(side="left")
        ttk.Entry(frame, width=4, textvariable=self.device).pack(side="left", padx=4)
        ttk.Button(frame, text="Start voice", command=self.start).pack(side="left")
        ttk.Button(frame, text="Stop voice", command=self.stop).pack(side="left", padx=4)
        ttk.Checkbutton(parent, text="Speak voice status", variable=self.use_feedback).pack(anchor="w")
        ttk.Checkbutton(parent,text="Free speech recognition (try if wake word fails)",variable=self.free_speech,command=self.configure_recognition).pack(anchor="w")
        tools=ttk.Frame(parent)
        tools.pack(fill="x",pady=4)
        ttk.Button(tools,text="Listen once (10s)",command=self.listen_once).pack(side="left")
        ttk.Button(tools,text="Stop speaking",command=self.stop_speech).pack(side="left",padx=4)
        ttk.Label(parent, textvariable=self.status, wraplength=480).pack(anchor="w")
        self.diagnostics=tk.StringVar(value="Microphone inactive")
        ttk.Label(parent,textvariable=self.diagnostics,wraplength=480).pack(anchor="w")
        self.meter=ttk.Progressbar(parent,maximum=100)
        self.meter.pack(fill="x",pady=2)
        guide=ttk.Frame(parent)
        guide.pack(fill="x")
        ttk.Button(guide,text="Command guide",command=self.guide).pack(side="left")

    def guide(self):
        from neuroease.voice import VOICE_ACTIONS, WAKE_PHRASES
        win=tk.Toplevel(self.desktop.root)
        win.title("NeuroEase command guide")
        body=tk.Text(win,width=52,height=25,wrap="word")
        body.pack(fill="both",expand=True)
        body.insert("end","Wake: Hey Jarvis or Hey Neuro Ease\nThen say a command.\n\n"+"\n".join(sorted(VOICE_ACTIONS)))
        body.configure(state="disabled")

    def listen_once(self):
        if self.worker and self.worker.ready and not self.worker.muted.is_set():
            self.worker.discard()
            self.router.arm_once(time.monotonic())
            self.status.set("Listening for one command for 10 seconds.")
        else:
            self.status.set("Start the microphone and wait for speech feedback to finish.")

    def stop_speech(self):
        self.feedback.stop()
        self.muted_until=time.monotonic()+.6
        if self.worker:
            self.worker.discard()
            self.worker.muted.set()
        self.status.set("Speech stopped.")

    def configure_recognition(self):
        if self.worker:
            if self.free_speech.get():
                self.worker.unrestricted_requested.set()
            else:
                self.worker.unrestricted_requested.clear()
            self.worker.discard()
        self.status.set("Free speech decoder selected." if self.free_speech.get() else "Command vocabulary decoder selected.")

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
        if self.free_speech.get():
            self.worker.unrestricted_requested.set()
        self.worker.start()
        self.status.set("Opening microphone. Say Hey Neuro Ease or Hey Jarvis.")

    def stop(self, timeout=0):
        self.reset()
        if self.worker:
            self.worker.stop(timeout)
        self.status.set("Voice off")

    def reset(self):
        self.stop_speech()
        self.router.reset()
        self.confirmation.cancel()
        self.dictation_window=None
        self.last_route_at=time.monotonic()
        if self.worker:
            self.worker.set_dictation(False)
            self.worker.discard()
        self.voice_paused = False

    def speak(self, key, force=False):
        if force or self.use_feedback.get():
            try:
                if self.worker:
                    self.worker.muted.set()
                    self.worker.discard()
                self.feedback_was_playing=True
                self.feedback.speak(key)
            except (OSError, KeyError):
                self.muted_until=time.monotonic()+.6
                self.status.set(self.status.get() + " Spoken feedback is unavailable.")

    def poll(self):
        now=time.monotonic()
        speaking=bool(self.feedback.process and self.feedback.process.poll() is None)
        if speaking:
            self.feedback_was_playing=True
        elif self.feedback_was_playing:
            self.feedback_was_playing=False
            self.feedback_ended_at=now
            self.muted_until=max(self.muted_until,now+.6)
        if not self.worker:
            return
        self.meter["value"]=min(100, self.worker.level*400)
        if speaking or now<self.muted_until:
            self.worker.muted.set()
            self.worker.discard()
            self.diagnostics.set("Speaking; microphone commands temporarily suppressed")
            return
        if self.worker.muted.is_set():
            self.worker.discard()
            self.worker.muted.clear()
        if self.worker.ready:
            # Raw dictation is never shown or logged, but command partials help diagnose detection.
            partial=self.worker.partial if not self.router.dictating else ""
            self.diagnostics.set("Mic active | "+("Dictation" if self.router.dictating else
                ("Heard: "+partial if partial else "Say Hey Jarvis")))
        else:
            self.diagnostics.set("Microphone inactive or loading model")
        try:
            utterance=self.worker.output.get_nowait()
        except Empty:
            return
        if isinstance(utterance,str):
            self.reset()
            self.status.set(utterance)
            return
        if (self.worker.stop_requested.is_set() or utterance.at <= self.last_route_at or
                not 0<=now-utterance.at<=.5):
            return
        self.last_route_at=utterance.at
        result=self.router.route(utterance)
        if not result:
            self.status.set(self.router.last_reason)
            return
        action,text=result
        desktop=self.desktop
        if action=="emergency stop":
            desktop.emergency_stop()
            self.respond("Emergency stop. Re-enable controls in the app.")
        elif action=="pause controls" and desktop.gate.armed:
            desktop.stop()
            self.voice_paused=True
            self.respond("Paused. Say Hey Jarvis, resume controls.")
        elif action in ("resume controls","start controls"):
            if action=="resume controls" and not self.voice_paused:
                self.status.set("Use Start controls or the Enable button.")
                return
            desktop.arm(allow_emergency_reset=False)
            if desktop.gate.armed:
                self.voice_paused=False
                self.respond("Controls enabled.")
            else:
                self.status.set("Controls could not be enabled; check dashboard or emergency lock.")
        elif action=="stop reading":
            self.stop_speech()
        elif desktop.gate.accepts(utterance.at):
            try:
                accepted=desktop.decisions.execute(
                    "voice","click" if action=="right click" else action,utterance.at,
                    lambda:self.perform(action,text,utterance.at),
                    confidence=self.router.execution_confidence)
                if not accepted and action!="text":
                    self.status.set("Action blocked: input conflict, cooldown, or unavailable target.")
                elif accepted and action not in ("text","start dictation","stop dictation") and not action.startswith("assistant:") and action not in COMMANDS and not action.startswith("confirm:") and action not in ("read clipboard","read this","cancel action"):
                    self.status.set(f"Executed: {action}")
            except (OSError, RuntimeError) as error:
                desktop.stop()
                self.status.set(f"Controls paused: {error}")
        else:
            self.status.set("Command recognized, but controls are paused.")

    def respond(self, message):
        self.status.set(message)
        self.speak(message)

    def perform(self, action, text, at):
        pointer = self.desktop.vision.pointer
        if action.startswith("confirm:"):
            if not self.confirmation.request(action.split(":",1)[1],focused_window(),at):
                return False
            self.respond("Confirm the requested action within 15 seconds. Say Hey Jarvis, confirm action, or cancel action.")
        elif action=="cancel action":
            self.confirmation.cancel()
            self.respond("Action cancelled.")
        elif action=="confirm action":
            pending=self.confirmation.consume(focused_window(),at)
            if pending=="close window":
                shortcut(0x12,0x73)
            elif pending=="lock computer":
                lock_workstation()
            else:
                self.status.set("No valid confirmation. Target changed or request expired.")
                return False
        elif action in COMMANDS:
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
            self.dictation_window=focused_window()
            if not self.dictation_window:
                return False
            self.router.dictating = True
            self.worker.set_dictation(True)
            self.status.set("Dictation on. Say Hey Neuro Ease, stop dictation.")
            self.speak("dictation_on")
        elif action == "stop dictation":
            self.router.dictating = False
            self.dictation_window=None
            self.worker.set_dictation(False)
            self.status.set("Dictation off.")
            self.speak("dictation_off")
        elif action == "text":
            if focused_window()!=self.dictation_window:
                self.router.dictating=False
                self.worker.set_dictation(False)
                self.respond("Focus changed. Dictation stopped. Start typing again in the target app.")
                return False
            type_text(text + " ")
        elif action in ("read clipboard","read this"):
            content=read_clipboard_text() if action=="read clipboard" else read_accessible_text()
            if not content:
                self.respond("No readable text. Select and copy text, then say read clipboard.")
                return False
            self.status.set("Reading requested text. Use Stop speaking or the emergency shortcut to interrupt.")
            self.speak(content[:4000],force=True)
        elif action.startswith("mode:"):
            desktop=self.desktop
            mode=action.split(":",1)[1]
            desktop.stop()
            desktop.vision.mode.set(mode)
            desktop.arm(allow_emergency_reset=False)
            return desktop.gate.armed
        elif action == "double click":
            if pointer.dragging:
                return False
            pointer.double_click()
        elif action.startswith("move cursor "):
            dx,dy={"left":(-80,0),"right":(80,0),"up":(0,-80),"down":(0,80)}[action.split()[-1]]
            pointer.move_relative(dx,dy)
        elif action in ("start dragging","release dragging"):
            pointer.set_drag(action=="start dragging")
        elif action in ("scroll left","scroll right"):
            pointer.horizontal_scroll(-3 if action=="scroll left" else 3)
        elif action in ("click", "right click"):
            if pointer.dragging:
                return False
            pointer.click(right=action == "right click")
        elif action in ("scroll up", "scroll down"):
            pointer.scroll(3 if action == "scroll up" else -3)
        elif action in KEYBOARD_COMMANDS:
            shortcut(*KEYBOARD_COMMANDS[action])

        else:
            return False
