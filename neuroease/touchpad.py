"""Relative pointing with a dead zone and a one-shot dwell timer."""
import math

class AirPad:
    def __init__(self):
        self.clear()
        self.locked_at = None

    def clear(self):
        self.source = self.origin = self.filtered = self.anchor = self.since = None

    def step(self, source, sample, cursor, display, gain):
        if source != self.source or self.origin is None:
            self.clear()
            self.source = source
            self.origin = self.filtered = sample
            return cursor
        self.filtered = tuple(.55*a+.45*b for a,b in zip(sample,self.filtered))
        dx,dy = (a-b for a,b in zip(self.filtered,self.origin))
        r=math.hypot(dx,dy)
        if r < .004:
            return cursor
        self.origin=self.filtered
        scale=gain*display.width*min(2.8, .65+42*r)*(1-.003/r)
        return (max(0,min(display.width-1,round(cursor[0]+dx*scale))),
                max(0,min(display.height-1,round(cursor[1]+dy*scale))))

    def dwell(self, cursor, now, seconds, enabled, click):
        if self.locked_at is not None:
            if math.dist(cursor,self.locked_at)<24:
                return "Move away to rearm"
            self.locked_at=None
        if not enabled:
            self.anchor=None
            return "Dwell off"
        if self.anchor is None or math.dist(cursor,self.anchor)>13:
            self.anchor,self.since=cursor,now
        progress=(now-self.since)/seconds
        if progress<1:
            return f"Hold still to click: {int(progress*100)}%"
        self.locked_at=cursor
        self.anchor=None
        return "Click sent" if click() is not False else "Blocked: move away and retry"
