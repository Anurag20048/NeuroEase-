"""Offline Vosk audio worker and exact wake-phrase command routing."""
from dataclasses import dataclass
import json
from queue import Empty, Full, Queue
from threading import Event, Thread
import math
import struct
import time

from neuroease.assistant_actions import ASSISTANT_COMMANDS
from neuroease.model_assets import SPEECH_MODEL, model_directory

KEYBOARD_COMMANDS = {
    "open keyboard": (0x5B,0x11,0x4F), "press space": (0x20,), "press delete": (0x2E,),
    "arrow left": (0x25,), "arrow right": (0x27,), "arrow up": (0x26,), "arrow down": (0x28,),
    "previous field": (0x10,0x09), "start menu": (0x5B,),
    "switch window": (0x12, 0x09), "show desktop": (0x5B, 0x44),
    "go back": (0x12, 0x25), "go forward": (0x12, 0x27),
    "press enter": (0x0D,), "new line": (0x0D,), "press escape": (0x1B,),
    "press tab": (0x09,), "backspace": (0x08,), "delete last word": (0x11, 0x08),
    "select all": (0x11, 0x41), "copy": (0x11, 0x43), "paste": (0x11, 0x56),
    "cut": (0x11, 0x58), "undo": (0x11, 0x5A), "redo": (0x11, 0x59),
    "save file": (0x11, 0x53), "find text": (0x11, 0x46),
    "open new tab": (0x11, 0x54), "close tab": (0x11, 0x57),
    "next tab": (0x11, 0x09), "previous tab": (0x11, 0x10, 0x09),
    "refresh page": (0x74,), "increase volume": (0xAF,), "decrease volume": (0xAE,),
    "mute volume": (0xAD,), "minimize window": (0x5B,0x28), "maximize window": (0x5B,0x26), "scroll to top": (0x11, 0x24),
    "scroll to bottom": (0x11, 0x23),
}

VOICE_ACTIONS = {
    "open notepad": "Open Notepad",
    "open calculator": "Open Calculator",
    "open file explorer": "Open File Explorer",
    "click": "click",
    "right click": "right click",
    "double click": "double click",
    "move cursor left": "move cursor left", "move cursor right": "move cursor right",
    "move cursor up": "move cursor up", "move cursor down": "move cursor down",
    "start dragging": "start dragging", "release dragging": "release dragging",
    "scroll left": "scroll left", "scroll right": "scroll right",
    "read clipboard": "read clipboard", "read this": "read this", "stop reading": "stop reading",
    "switch to touchpad mode": "mode:Touchpad", "switch to eye mode": "mode:Eye", "switch to gesture mode": "mode:Hand",
    "switch to voice mode": "mode:Preview", "switch to combined mode": "mode:Combined",
    "switch to automatic mode": "mode:Auto",
    "start controls": "start controls",
    "close window": "confirm:close window", "lock computer": "confirm:lock computer",
    "confirm action": "confirm action", "cancel action": "cancel action",
    "scroll up": "scroll up",
    "scroll down": "scroll down",
    "start dictation": "start dictation",
    "stop dictation": "stop dictation",
    "pause controls": "pause controls",
    "resume controls": "resume controls",
    "emergency stop": "emergency stop",
    **{name: name for name in KEYBOARD_COMMANDS},
    **{phrase: f'assistant:{action}' for phrase, action in ASSISTANT_COMMANDS.items()},
}
WAKE_PHRASES = ("hey neuro ease", "hey neuroease", "hey neuro eyes", "hey jarvis", "hey jar vis", "hey neural ease")
# Explicit aliases are safe, deterministic and avoid fuzzy matching unrelated speech.
ALIASES = {
    "left click": "click", "click mouse": "click", "doubleclick": "double click",
    "right mouse click": "right click", "open note pad": "open notepad",
    "open file manager": "open file explorer", "open explorer": "open file explorer",
    "start typing": "start dictation", "type text": "start dictation", "stop typing": "stop dictation",
    "stop controls": "pause controls", "pause system": "pause controls",
    "resume system": "resume controls", "stop now": "emergency stop",
    "copy text": "copy", "paste text": "paste", "save document": "save file",
    "read aloud": "read this", "stop speaking": "stop reading",
}
def command_grammar():
    phrases = sorted(set(VOICE_ACTIONS) | set(ALIASES))
    return json.dumps([*WAKE_PHRASES, *phrases,
                       *(f"{wake} {cmd}" for wake in WAKE_PHRASES for cmd in phrases), "[unk]"])

def lookup_command(text):
    return VOICE_ACTIONS.get(ALIASES.get(text,text))


@dataclass(frozen=True)
class Utterance:
    at: float
    text: str
    confidence: float
    words: tuple = ()

    @classmethod
    def decode(cls, at, result):
        payload = json.loads(result)
        words = payload.get("result", [])
        confidence = min((word["conf"] for word in words), default=0.)
        return cls(at, payload.get("text", ""), confidence, tuple((w.get("word",""),w["conf"]) for w in words))


class VoiceRouter:
    def __init__(self):
        self.reset()
        self.last_reason = "Say the wake phrase"
        self.execution_confidence = 0.

    def reset(self):
        self.wake_until = float("-inf")
        self.dictating = False

    def arm_once(self, at):
        self.wake_until = at + 10

    def route(self, utterance):
        self.execution_confidence = 0.
        self.last_reason = "No recognized speech"
        if not math.isfinite(utterance.confidence) or not 0 <= utterance.confidence <= 1:
            self.last_reason = "Invalid recognition confidence"
            return None
        text = " ".join(utterance.text.lower().split())
        if not text or "[unk]" in text:
            self.last_reason = "Unclear speech; repeat the complete phrase"
            return None
        for wake in WAKE_PHRASES:
            if text == wake or text.startswith(wake+" "):
                count=len(wake.split())
                scores=[score for _,score in utterance.words]
                wake_conf=min(scores[:count],default=utterance.confidence)
                # Proper-name transliteration can be less confident than the command.
                if wake_conf < .60 or not math.isfinite(wake_conf):
                    self.last_reason = "Wake phrase unclear; try Hey Jarvis or Listen once"
                    return None
                if text==wake:
                    self.wake_until=utterance.at+8
                    self.last_reason="Listening for a command"
                    return None
                self.wake_until=float("-inf")
                cmd=text[len(wake)+1:]
                confidence=min(scores[count:],default=utterance.confidence)
                return self.command(cmd,confidence)
        if utterance.at <= self.wake_until:
            self.wake_until=float("-inf")
            return self.command(text,utterance.confidence)
        if self.dictating and utterance.confidence >= .55:
            self.execution_confidence = utterance.confidence
            self.last_reason="Dictation accepted"
            return "text", " ".join(utterance.text.split())
        self.last_reason="Say Hey Jarvis first" if not self.dictating else "Dictation unclear; repeat"
        return None

    def command(self, text, confidence):
        if not math.isfinite(confidence) or not .72 <= confidence <= 1:
            self.last_reason="Command confidence too low; repeat"
            return None
        action=lookup_command(text)
        if not action:
            self.last_reason="Command not supported; open the command guide"
            return None
        self.execution_confidence=confidence
        self.last_reason=f"Recognized: {action}"
        return action,""


class VoiceWorker:
    def __init__(self, device=None):
        self.device = device
        self.output = Queue(maxsize=16)
        self.stop_requested = Event()
        self.dictation_requested = Event()
        self.muted = Event()
        self.unrestricted_requested = Event()
        self.reset_requested = Event()
        self.partial = ""
        self.level = 0.
        self.ready = False
        self.thread = Thread(target=self.run, name="NeuroEase speech", daemon=True)

    def start(self):
        self.thread.start()

    def stop(self, timeout=0):
        self.stop_requested.set()
        self.thread.join(timeout)

    def set_dictation(self, active):
        if active:
            self.dictation_requested.set()
        else:
            self.dictation_requested.clear()

    def discard(self):
        self.reset_requested.set()
        self.partial = ""
        while True:
            try:
                self.output.get_nowait()
            except Empty:
                break

    def run(self):
        try:
            self.recognize()
        except Exception as error:
            self.stop_requested.set()
            self.discard()
            try:
                self.output.put_nowait(f"Voice stopped: {error}")
            except Full:
                pass
        finally:
            self.ready=False

    def recognize(self):
        model_path=model_directory()/SPEECH_MODEL
        if not model_path.is_dir():
            raise FileNotFoundError(f"Run scripts/download_models.py --speech. Missing: {model_path}")
        import sounddevice
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        model=Model(str(model_path))
        if self.stop_requested.is_set():
            return
        sample_rate=16000
        try:
            sounddevice.check_input_settings(device=self.device, channels=1, dtype="int16", samplerate=sample_rate)
        except Exception:
            sample_rate=round(sounddevice.query_devices(self.device,"input")["default_samplerate"])
        block=max(320,int(sample_rate*.08))
        def make_recognizer(unrestricted):
            if unrestricted:
                r=KaldiRecognizer(model,sample_rate)
            else:
                r=KaldiRecognizer(model,sample_rate,command_grammar())
            r.SetWords(True)
            return r
        dictating=False
        recognizer=make_recognizer(dictating)
        with sounddevice.RawInputStream(samplerate=sample_rate,dtype="int16",channels=1,
                                        blocksize=block,device=self.device) as stream:
            self.ready=True
            while not self.stop_requested.is_set():
                audio,overflow=stream.read(block)
                at=time.monotonic()
                data=bytes(audio)
                samples=struct.iter_unpack("<h",data)
                self.level=min(1., math.sqrt(sum(v*v for (v,) in samples)/max(1,len(data)//2))/32768)
                requested=self.dictation_requested.is_set() or self.unrestricted_requested.is_set()
                if requested != dictating:
                    dictating=requested
                    recognizer=make_recognizer(dictating)
                if overflow or self.reset_requested.is_set() or self.muted.is_set():
                    recognizer.Reset()
                    self.reset_requested.clear()
                    self.partial=""
                    continue
                if recognizer.AcceptWaveform(data):
                    utterance=Utterance.decode(at,recognizer.Result())
                    self.partial=""
                    if not utterance.text:
                        continue
                    try:
                        self.output.put_nowait(utterance)
                    except Full:
                        self.discard()
                else:
                    # Informational only. Never execute partial results.
                    self.partial=json.loads(recognizer.PartialResult()).get("partial","")
