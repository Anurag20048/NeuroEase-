"""Single-use confirmation bound to an unchanged window and a short timeout."""
from dataclasses import dataclass
import math

@dataclass
class Confirmation:
    action: str | None = None
    target: int | None = None
    expiry: float = 0.
    started: float = 0.

    def request(self, action, target, at):
        self.cancel()
        if action not in ("close window","lock computer") or not target or not math.isfinite(at):
            return False
        self.action,self.target,self.started,self.expiry=action,target,at,at+15
        return True

    def consume(self,target,at):
        value=self.action if target==self.target and self.started<at<=self.expiry else None
        self.cancel()
        return value

    def cancel(self):
        self.action,self.target,self.started,self.expiry=None,None,0.,0.
