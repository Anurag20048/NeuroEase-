import os
from pathlib import Path
from unittest import TestCase, skipUnless
import wave

from neuroease.core import data_directory
from neuroease.voice import Utterance, VoiceRouter


class VoiceTests(TestCase):
    def test_command_needs_wake(self):
        router = VoiceRouter()
        self.assertIsNone(router.route(Utterance(1, "open notepad", .99)))
        self.assertIsNone(router.route(Utterance(2, "hey neuro ease", .99)))
        self.assertEqual(router.route(Utterance(4, "open notepad", .99)), ("Open Notepad", ""))
        self.assertIsNone(router.route(Utterance(5, "click", .99)))

    def test_dictation_does_not_execute_plain_command_words(self):
        router = VoiceRouter()
        router.dictating = True
        self.assertEqual(router.route(Utterance(1, "open notepad", .99)), ("text", "open notepad"))
        self.assertEqual(router.route(Utterance(2, "hey neuro ease stop dictation", .99)),
                         ("stop dictation", ""))
        router.reset()
        self.assertIsNone(router.route(Utterance(3, "open notepad", .99)))

    def test_expired_and_low_confidence_commands_are_rejected(self):
        router = VoiceRouter()
        router.route(Utterance(2, "hey neuro ease", .99))
        self.assertIsNone(router.route(Utterance(11, "click", .99)))
        self.assertIsNone(router.route(Utterance(12, "hey neuro ease click", .32)))
        self.assertIsNone(router.route(Utterance(13, "hey neuro ease open powershell", .99)))

    def test_uses_real_word_confidences(self):
        utterance = Utterance.decode(4, '{"text":"test phrase","result":[{"conf":0.9},{"conf":0.7}]}')
        self.assertAlmostEqual(utterance.confidence, .7)


@skipUnless(os.getenv("NEUROEASE_TEST_IMAGES"), "Set NEUROEASE_TEST_IMAGES to run real model inference.")
class RealSpeechTests(TestCase):
    def test_native_vosk_recognizes_recorded_speech(self):
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        model = Model(str(data_directory() / "models" / "vosk-model-small-en-us-0.15"))
        with wave.open(str(Path(os.environ["NEUROEASE_TEST_IMAGES"]) / "speech.wav"), "rb") as stream:
            self.assertEqual(stream.getnchannels(), 1)
            self.assertEqual(stream.getsampwidth(), 2)
            recognizer = KaldiRecognizer(model, stream.getframerate())
            recognizer.SetWords(True)
            utterances = []
            while audio := stream.readframes(3200):
                if recognizer.AcceptWaveform(audio):
                    utterances.append(Utterance.decode(0, recognizer.Result()))
            utterances.append(Utterance.decode(0, recognizer.FinalResult()))
        recognized = " ".join(utterance.text for utterance in utterances)
        self.assertIn("zero one eight zero three", recognized)
        self.assertTrue(any(utterance.confidence > .72 for utterance in utterances))
