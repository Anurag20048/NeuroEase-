import test_recognition as fixtures
hand_fixture=fixtures.hand_fixture
from unittest import TestCase
from neuroease.voice import VoiceRouter,Utterance
class DesktopTests(TestCase):
    setUp=fixtures.ActionTests.setUp
    feed=fixtures.ActionTests.feed
    def pad(self):
        self.backend.position=lambda:self.backend.moves[-1] if self.backend.moves else (500,300)
    def test_hand_dwell_once(self):
        self.feed(hand_fixture(),42)
        self.assertEqual(self.backend.clicks,[False])
    def test_stationary_palm_and_relative_motion(self):
        self.pad()
        palm=hand_fixture((True,)*4)
        self.feed(palm,35,"Touchpad")
        self.assertEqual(self.backend.clicks,[False])
        self.assertFalse(self.backend.moves)
        self.feed(tuple((x+.08,y) for x,y in palm),30,"Touchpad")
        self.assertGreater(self.backend.moves[-1][0],500)
        self.assertEqual(self.backend.clicks,[False,False])
    def test_loss_cancels_timer(self):
        self.pad()
        self.feed(hand_fixture(),12,"Touchpad")
        self.feed((),2,"Touchpad")
        self.feed(hand_fixture(),10,"Touchpad")
        self.assertFalse(self.backend.clicks)
    def test_no_dwell_after_pinch(self):
        self.pad()
        self.feed(hand_fixture(),5,"Touchpad")
        self.feed(hand_fixture((True,)*4,"left"),6,"Touchpad")
        self.feed(hand_fixture(),30,"Touchpad")
        self.assertEqual(self.backend.clicks,[False])
    def test_disabled_dwell(self):
        self.control.dwell_enabled=False
        self.feed(hand_fixture(),50)
        self.assertFalse(self.backend.clicks)
    def test_keyboard(self):
        self.assertEqual(VoiceRouter().route(Utterance(1,"hey jarvis open keyboard",.98)),("open keyboard",""))
