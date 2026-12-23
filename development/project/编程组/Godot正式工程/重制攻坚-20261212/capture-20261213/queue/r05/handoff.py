"""Follow the last verified custodian without competing with an existing waiter."""
from contextlib import ExitStack
import json
from pathlib import Path
import threading
import time

import psutil
from refill import REFILL, BATCH, live_supervisor, Seat, SURGE, locked
from run import read, require


def refill_locked():
    path = REFILL/"refill.lock"
    if not path.is_file() or not locked(path):
        return False
    require(REFILL.resolve()==REFILL, "Redirected refill folder")
    owner = next(json.loads(line) for line in (REFILL/"events.jsonl").read_text("utf8").splitlines()
                 if '"event": "owner"' in line)
    proc = psutil.Process(owner["pid"])
    require(owner["batch"]==BATCH and proc.create_time()==owner["birth"]
            and Path(proc.cmdline()[4]).resolve()==Path(__file__).resolve().with_name("refill.py")
            and read(REFILL/"status.json")["pid"]==owner["pid"], "Unrecognized refill process")
    return True


class Custody:
    """Both controllers drain after r03. Refill is first in line behind the supplement."""
    def __init__(self, stack):
        self.stack = stack
        self.tail = None
        self.seat = None
        self.owned = threading.Event()
        self.failed = threading.Event()

    def refresh(self):
        if self.seat:
            if self.seat.failed.is_set():
                self.failed.set()
            elif self.seat.owned.is_set():
                self.owned.set()
            else:
                try:
                    require(self.tail(), "Previous custodian disappeared")
                except (OSError, psutil.Error, RuntimeError):
                    if self.seat.owned.wait(.5):
                        self.owned.set()
                    else:
                        self.failed.set()
            return
        a, b = live_supervisor(), refill_locked()
        if a and b:
            return
        if not a and not b:
            from common import heavy
            self.stack.enter_context(heavy())
            self.owned.set()
            return
        self.tail = live_supervisor if a else refill_locked
        self.seat = self.stack.enter_context(Seat())
        self.refresh()

    def ready(self):
        for _ in range(30):
            a, b = live_supervisor(), refill_locked()
            if a:
                lines = (SURGE/"events.jsonl").read_text("utf8")
                if not ('"event": "inherited-seat"' in lines or '"inherited": true' in lines):
                    time.sleep(.2)
                    continue
            if b:
                lines = (REFILL/"events.jsonl").read_text("utf8")
                if not ('"event": "refill-waiting"' in lines or '"event": "refill-sole"' in lines):
                    time.sleep(.2)
                    continue
            self.refresh()
            require(not self.failed.is_set(), "Previous seat unavailable")
            return
        raise RuntimeError("No proof of prior seat transfer")

