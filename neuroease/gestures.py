"""Scale-independent landmark geometry; no handedness score is used as a gesture score."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Gesture:
    name: str | None
    detail: str
    pinch_ratio: float | None = None

def angle(a, b, c):
    u, v = (a[0]-b[0], a[1]-b[1]), (c[0]-b[0], c[1]-b[1])
    length = math.hypot(*u)*math.hypot(*v)
    if length < 1e-8:
        return 0.
    return math.degrees(math.acos(max(-1., min(1., (u[0]*v[0]+u[1]*v[1])/length))))

def classify(hand, pinch_threshold=.34, previous=None):
    if len(hand) != 21 or any(len(p)!=2 or not all(math.isfinite(x) for x in p) for p in hand):
        return Gesture(None, "No valid hand landmarks")
    palm = max(math.dist(hand[0],hand[9]), math.dist(hand[5],hand[17]))
    if palm < .035:
        return Gesture(None, "Hand too small; move closer")
    states = []
    for mcp, pip, dip, tip in ((5,6,7,8),(9,10,11,12),(13,14,15,16),(17,18,19,20)):
        # Joint bend and reach relative to the individual knuckle, not image direction.
        reach = math.dist(hand[mcp],hand[tip])/palm
        straight = angle(hand[mcp],hand[pip],hand[tip])
        states.append(straight >= 145 and reach >= .32)
    index, middle, ring, pinky = states
    left = math.dist(hand[4],hand[8])/palm
    right = math.dist(hand[4],hand[12])/palm
    # A closed pinch persists until a wider release boundary (hysteresis).
    limit = min(.62, pinch_threshold * 1.40) if previous in ("left","right") else pinch_threshold
    # Thumb contact with index or middle is ambiguous if both fingertips are close.
    # A fist with the thumb tucked must not count as a pinch.
    if not any(states) and left < limit and right < limit and abs(left-right)<.14:
        return Gesture("fist", "Closed hand")
    if left <= limit and left + .09 < right and (middle or ring or pinky or index or previous=="left"):
        return Gesture("left", "Thumb-index pinch", left)
    if right <= limit and right + .09 < left and (index or ring or pinky or middle or previous=="right"):
        return Gesture("right", "Thumb-middle pinch", right)
    if not any(states):
        return Gesture("fist", "Closed hand")
    if index and middle and not ring and not pinky:
        return Gesture("scroll", "Two extended fingers")
    if index and not middle and not ring and not pinky:
        return Gesture("move", "Index finger pointing")
    if all(states):
        return Gesture("open", "Open palm / release")
    return Gesture(None, "Unmapped or ambiguous pose")
