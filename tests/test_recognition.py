"""Regression tests exercising geometry -> temporal recognition -> safe action."""
import math
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock
from neuroease.gestures import classify
from neuroease.interaction import VisionControl, GazeMapping
from neuroease.vision import Frame
from neuroease.core import ControlGate
from neuroease.decision import DecisionManager, VisualPointer
from neuroease.platform_io import Display
from neuroease.voice import VoiceRouter, Utterance, command_grammar
from neuroease.watchdog import Watchdog
import json

def hand_fixture(extended=(True,False,False,False), pinch=None):
    # Anatomical layout in arbitrary local units, scaled to camera coordinates.
    pts=[(0,0)]*21
    pts[0]=(0,0)
    for idx,(x,active) in enumerate(zip((-.40,-.12,.17,.45),extended)):
        base=5+idx*4
        pts[base]=(x,-1)
        if active:
            pts[base+1]=(x,-1.4)
            pts[base+2]=(x,-1.7)
            pts[base+3]=(x,-2)
        else:
            pts[base+1]=(x,-1.3)
            pts[base+2]=(x+.12,-1.13)
            pts[base+3]=(x+.1,-.99)
    pts[1]=(-.5,-.35)
    pts[2]=(-.7,-.65)
    pts[3]=(-.85,-.85)
    pts[4]=(-1.,-1.)
    if pinch=="left":
        pts[4]=pts[8]
    elif pinch=="right":
        pts[4]=pts[12]
    return tuple((.55+x*.14,.65+y*.14) for x,y in pts)

class Pointer:
    def __init__(self):
        self.dragging=False
        self.moves=[]
        self.clicks=[]
        self.scrolls=[]
    def set_drag(self,v):
        self.dragging=v
    def move(self,x,y):
        self.moves.append((x,y))
    def click(self,right=False):
        self.clicks.append(right)
    def scroll(self,n):
        self.scrolls.append(n)

class GeometryTests(TestCase):
    def test_point_rotated_scaled_mirrored(self):
        hand=hand_fixture()
        for angle in (0,.6,2.2):
            rotated=tuple((.7+(.5-x)*math.cos(angle)-y*math.sin(angle),.5+(.5-x)*math.sin(angle)+y*math.cos(angle)) for x,y in hand)
            self.assertEqual(classify(rotated).name,"move")
    def test_pinch_scroll_open_fist(self):
        for pose,hand in (
            ("left",hand_fixture((True,True,True,True),"left")),
            ("right",hand_fixture((True,True,True,True),"right")),
            ("scroll",hand_fixture((True,True,False,False))),
            ("open",hand_fixture((True,True,True,True))),
            ("fist",hand_fixture((False,False,False,False))),
        ):
            with self.subTest(pose=pose):
                self.assertEqual(classify(hand).name,pose)
    def test_invalid_landmarks(self):
        self.assertIsNone(classify(((0.,0.),)*21).name)
        self.assertIsNone(classify(((float("nan"),0.),)*21).name)

class ActionTests(TestCase):
    def setUp(self):
        self.t=10.
        self.gate=ControlGate(Mock(),lambda:self.t)
        self.gate.arm()
        self.manager=DecisionManager(self.gate,lambda:self.t)
        self.backend=Pointer()
        self.pointer=VisualPointer(self.backend,self.manager)
        self.control=VisionControl(self.pointer,self.gate)
        self.display=Display(1920,1080,96)
        self.frame=Frame(self.t,None,(.5,.5),(),1.33,.2,140.,24.,35.)
        self.mapping=GazeMapping(((1,0),(0,1),(0,0)),0.)

    def feed(self,hand,n=1,mode="Hand",gaze=(.5,.5)):
        for _ in range(n):
            frame=replace(self.frame,at=self.t,hand=hand,gaze=gaze)
            self.pointer.observed_at=self.t
            self.control.consume(frame,mode,self.mapping,self.display,1000)
            self.t+=.07

    def test_real_classifier_point_and_click_even_low_handedness(self):
        self.feed(hand_fixture(),5)
        self.assertEqual(len(self.backend.moves),5)
        pinch=hand_fixture((True,True,True,True),"left")
        self.feed(pinch,10)
        self.assertEqual(self.backend.clicks,[False])
        self.feed(hand_fixture(),4)
        self.feed(pinch,8)
        self.assertEqual(self.backend.clicks,[False,False])

    def test_right_click_once(self):
        self.feed(hand_fixture((True,True,True,True),"right"),12)
        self.assertEqual(self.backend.clicks,[True])

    def test_tracking_gap_does_not_execute_elapsed_hold(self):
        pinch=hand_fixture((True,True,True,True),"left")
        self.feed(pinch)
        self.t+=1.
        self.feed(pinch,10)
        self.assertEqual(self.backend.clicks,[])
        self.feed(hand_fixture(),4)
        self.feed(pinch,10)
        self.assertEqual(self.backend.clicks,[False])

    def test_auto_fallback_releases_drag(self):
        self.feed(hand_fixture((False,False,False,False)),10,mode="Auto")
        self.assertTrue(self.backend.dragging)
        self.feed((),4,mode="Auto")
        self.assertFalse(self.backend.dragging)
        self.assertEqual(self.backend.clicks,[])
        self.assertTrue(self.backend.moves)

    def test_emergency_watchdog_latch_and_manual_unlock(self):
        ptr=Mock(dragging=True)
        ptr.emergency_pressed.return_value=True
        guard=Watchdog(ptr,self.manager,lambda:self.t)
        self.assertTrue(guard.check())
        self.assertFalse(self.gate.armed)
        ptr.set_drag.assert_called_once_with(False)
        self.assertFalse(self.manager.arm(False))
        self.assertTrue(self.manager.arm(True))

class SpeechTests(TestCase):
    def test_alias_and_one_shot(self):
        r=VoiceRouter()
        self.assertIsNone(r.route(Utterance(1,"left click",.95)))
        r.arm_once(2)
        self.assertEqual(r.route(Utterance(3,"left click",.95)),("click",""))
        self.assertIsNone(r.route(Utterance(4,"left click",.95)))

    def test_wake_confidence_is_separate(self):
        r=VoiceRouter()
        u=Utterance(1,"hey jarvis open note pad",.61,
                    (("hey",.9),("jarvis",.61),("open",.9),("note",.92),("pad",.92)))
        self.assertEqual(r.route(u),("Open Notepad",""))
        self.assertEqual(r.execution_confidence,.9)

    def test_unknown_grammar_and_dictation(self):
        r=VoiceRouter()
        self.assertIsNone(r.route(Utterance(1,"hey jarvis [unk] click",.99)))
        r.dictating=True
        self.assertEqual(r.route(Utterance(2,"Hello WORLD",.65)),("text","Hello WORLD"))
        self.assertEqual(r.route(Utterance(3,"click",.95)),("text","click"))
        phrases=json.loads(command_grammar())
        self.assertIn("hey jarvis click",phrases)
        self.assertIn("[unk]",phrases)
        self.assertNotIn("open powershell",phrases)

class ConfirmationTests(TestCase):
    def test_confirmation_is_target_bound_and_single_use(self):
        from neuroease.confirmation import Confirmation
        c=Confirmation()
        self.assertTrue(c.request("close window",123,10))
        self.assertIsNone(c.consume(456,12))
        c.request("close window",123,20)
        self.assertEqual(c.consume(123,22),"close window")
        self.assertIsNone(c.consume(123,23))
        c.request("lock computer",123,30)
        self.assertIsNone(c.consume(123,46))
        self.assertFalse(c.request("delete everything",123,50))
