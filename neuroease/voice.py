"""Offline Vosk audio worker and exact wake-phrase command routing."""
from dataclasses import dataclass
import json
from queue import Empty, Full, Queue
from threading import Event, Thread
import time

from neuroease.assistant_actions import ASSISTANT_COMMANDS
from neuroease.model_assets import SPEECH_MODEL, model_directory

KEYBOARD_COMMANDS = {
    "switch window": (0x12, 0x09), "show desktop": (0x5B, 0x44),
    "go back": (0x12, 0x25), "go forward": (0x12, 0x27),
    "press enter": (0x0D,), "new line": (0x0D,), "press escape": (0x1B,),
    "press tab": (0x09,), "backspace": (0x08,), "delete last word": (0x11, 0x08),
    "select all": (0x11, 0x41), "copy": (0x11, 0x43), "paste": (0x11, 0x56),
    "cut": (0x11, 0x58), "undo": (0x11, 0x5A), "redo": (0x11, 0x59),
    "save file": (0x11, 0x53), "find text": (0x11, 0x46),
    "open new tab": (0x11, 0x54), "close tab": (0x11, 0x57),
    "next tab": (0x11, 0x09), "previous tab": (0x11, 0x10, 0x09),
    "refresh page": (0x74,), "scroll to top": (0x11, 0x24),
    "scroll to bottom": (0x11, 0x23),
}

VOICE_ACTIONS = {
    "open notepad": "Open Notepad",
    "open calculator": "Open Calculator",
    "open file explorer": "Open File Explorer",
    "click": "click",
    "right click": "right click",
    "scroll up": "scroll up",
    "scroll down": "scroll down",
    "start dictation": "start dictation",
    "stop dictation": "stop dictation",
    "start hand control": "hand mode",
    "switch to hand mode": "hand mode",
    "switch to voice mode": "voice mode",
    "start controls": "voice mode",
    "pause controls": "pause controls",
    "resume controls": "resume controls",
    "emergency stop": "emergency stop",
    **{name: name for name in KEYBOARD_COMMANDS},
    **{phrase: f'assistant:{action}' for phrase, action in ASSISTANT_COMMANDS.items()},
}
WAKE_PHRASES = ("hey neuro ease", "hey neuroease", "hey neuro eyes", "hey jarvis")


@dataclass(frozen=True)
class Utterance:
    at: float
    text: str
    confidence: float

    @classmethod
    def decode(cls, at, result):
        payload = json.loads(result)
        words = payload.get("result", [])
        confidence = min((word["conf"] for word in words), default=0.)
        return cls(at, payload.get("text", ""), confidence)


class VoiceRouter:
    def __init__(self):
        self.wake_until = float("-inf")
        self.dictating = False

    def reset(self):
        self.wake_until = float("-inf")
        self.dictating = False

    def route(self, utterance):
        if utterance.confidence < .72:
            return None
        text = " ".join(utterance.text.lower().split())
        if not text:
            return None
        for wake in WAKE_PHRASES:
            if text == wake:
                self.wake_until = utterance.at + 5
                return None
            if text.startswith(wake + " "):
                self.wake_until = float("-inf")
                action = VOICE_ACTIONS.get(text[len(wake)+1:])
                return (action, "") if action else None
        if utterance.at <= self.wake_until:
            self.wake_until = float("-inf")
            action = VOICE_ACTIONS.get(text)
            return (action, "") if action else None
        if self.dictating:
            return "text", " ".join(utterance.text.split())
        return None


class VoiceWorker:
    def __init__(self, device=None):
        self.device = device
        self.output = Queue(maxsize=16)
        self.stop_requested = Event()
        self.thread = Thread(target=self.run, name="NeuroEase speech", daemon=True)

    def start(self):
        self.thread.start()

    def stop(self, timeout=0):
        self.stop_requested.set()
        self.thread.join(timeout)

    def run(self):
        try:
            self.recognize()
        except Exception as error:
            self.stop_requested.set()
            # Do not log raw recognition or audio.
            try:
                self.output.put_nowait(f"Voice stopped: {error}")
            except Full:
                pass

    def recognize(self):
        model_path = model_directory() / SPEECH_MODEL
        if not model_path.is_dir():
            raise FileNotFoundError(f"Extract vosk-model-small-en-us-0.15 into {model_path.parent}.")
        import sounddevice
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        model = Model(str(model_path))
        if self.stop_requested.is_set():
            return
        sample_rate = round(sounddevice.query_devices(self.device, "input")["default_samplerate"])
        recognizer = KaldiRecognizer(model, sample_rate)
        recognizer.SetWords(True)
        with sounddevice.RawInputStream(samplerate=sample_rate, dtype="int16", channels=1,
                                        blocksize=3200, device=self.device) as stream:
            self.output.put_nowait("Microphone ready. Say Hey Jarvis.")
            while not self.stop_requested.is_set():
                audio, overflow = stream.read(3200)
                at = time.monotonic()
                if overflow:
                    recognizer.Reset()
                    continue
                if recognizer.AcceptWaveform(bytes(audio)):
                    utterance = Utterance.decode(at, recognizer.Result())
                    try:
                        self.output.put_nowait(utterance)
                    except Full:
                        # Overload drops queued actions instead of running a stale backlog.
                        while True:
                            try:
                                self.output.get_nowait()
                            except Empty:
                                break
