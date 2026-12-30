"""Independent key polling and GUI heartbeat guard (no Tk access off the GUI thread)."""
import logging
import time
from threading import Event, Thread

class Watchdog:
    def __init__(self, pointer, decisions, clock=time.monotonic, timeout=1.5):
        self.pointer=pointer
        self.decisions=decisions
        self.clock=clock
        self.timeout=timeout
        self.last_beat=clock()
        self.triggered=Event()
        self.closed=Event()
        self.thread=Thread(target=self.run, name="NeuroEase safety", daemon=True)

    def heartbeat(self):
        self.last_beat=self.clock()

    def check(self):
        if self.pointer.emergency_pressed() or (self.decisions.gate.armed and self.clock()-self.last_beat>self.timeout):
            self.triggered.set()
            self.decisions.emergency_stop(self.pointer)
            return True
        return False

    def run(self):
        while not self.closed.wait(.04):
            try:
                self.check()
            except OSError:
                logging.getLogger(__name__).exception("Safety release failed")

    def start(self):
        self.thread.start()

    def close(self):
        self.closed.set()
        self.thread.join(.5)
