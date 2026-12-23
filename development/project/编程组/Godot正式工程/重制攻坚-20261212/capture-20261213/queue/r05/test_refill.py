"""Real closed receipts and plans as read-only inputs. Only a dummy child in queue-dev."""
from contextlib import ExitStack
from pathlib import Path
import os, sys, time
from uuid import uuid4
import refill
import run
from run import read, save, BASE

if len(sys.argv)>1:
    out=Path(sys.argv[4])
    assert out.is_relative_to(BASE/"queue-dev")
    assert os.environ["WINGLESS_CAPTURE_MANAGED"]=="1"
    assert os.environ["WINGLESS_CAPTURE_VSYNC_PROBE"]=="disable"
    out.mkdir()
    (out/"success").touch()
else:
    root=BASE/"queue-dev"/("refill-"+uuid4().hex[:10])
    root.mkdir()
    print(root,flush=True)
    refill.REFILL=root
    run.WORKER=Path(__file__).resolve()
    run.RENDER=root/"forbidden"
    class Trial(refill.Refill):
        def schedule(self):
            assert time.monotonic()-self.meter.started<10
            super().schedule()
            if self.active:
                assert len(self.active)==1 and "common-surge-044-048" in self.active
                self.draining=True
        def valid_result(self,row):
            assert (self.take(row)/"success").is_file()
            row.update(phase="seed",recorded=True)
    with ExitStack() as stack:
        q=Trial(stack,9)
        assert q.loop([])==2 and q.reason=="DRAIN"
    save(root/"result.json",dict(assigned=list(q.rows), no_extra_capture=True, drain=True))
    print("PASS")
