"""Isolated private mutex. Verify A -> B -> primary, even while both are recording."""
import ctypes as C
from ctypes import wintypes as W
from contextlib import ExitStack
import threading
from uuid import uuid4

import handoff
import surge
from run import BASE,save

def smoke():
    root=BASE/"queue-dev"/("custody-"+uuid4().hex[:10])
    root.mkdir()
    print(root,flush=True)
    name="Local\\J1-Chain-"+uuid4().hex
    kernel=surge.kernel
    kernel.CreateMutexW.argtypes=[C.c_void_p,W.BOOL,W.LPCWSTR]
    kernel.CreateMutexW.restype=W.HANDLE
    begin,finish=threading.Event(),threading.Event()
    def owner():
        h=kernel.CreateMutexW(None,True,name)
        assert h
        begin.set()
        finish.wait(timeout=10)
        kernel.ReleaseMutex(h)
        kernel.CloseHandle(h)
    thread=threading.Thread(target=owner,daemon=True)
    thread.start()
    assert begin.wait(3)
    handoff.SURGE=root/"a"
    handoff.REFILL=root/"b"
    handoff.SURGE.mkdir()
    handoff.REFILL.mkdir()
    save(handoff.SURGE/"events.jsonl",dict(event="inherited-seat"))
    save(handoff.REFILL/"events.jsonl",dict(event="refill-waiting"))
    handoff.live_supervisor=lambda:thread.is_alive()
    handoff.Seat=lambda:surge.Seat(name)
    with ExitStack() as stack:
        with surge.Seat(name) as b:
            handoff.refill_locked=lambda:not b.stop.is_set()
            q=handoff.Custody(stack)
            q.ready()
            assert not q.owned.is_set() and q.seat is None
            finish.set()
            thread.join(timeout=2)
            assert b.owned.wait(2)
            q.refresh()
            assert q.seat and not q.owned.is_set()
        assert q.seat.owned.wait(2)
        q.refresh()
        assert q.owned.is_set() and not q.failed.is_set()
    save(root/"result.json",dict(waited_for_a=True,b_before_primary=True,primary_inherits=True))
    print("PASS")

if __name__=="__main__":
    smoke()
