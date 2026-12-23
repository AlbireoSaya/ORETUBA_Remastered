"""Run new or repeated cases in the same exclusive seat. Do not overwrite a prior case."""
import sys
import time
import traceback
import restore
import run


def execute(revision, prefix, cases):
    ok=True
    for case in cases:
        for _ in range(80):
            with run.v.seat.BASE['SLOT']['heavy_slot']() as free:
                if free:
                    break
            time.sleep(3)
        assert free
        function=restore.check if case in ('queued','slot','resume') else run.run
        try:
            result=function(revision,prefix,case)
        except Exception:
            terminal=run.v.RUNS/(prefix+'-'+case)/'terminal.json'
            if not terminal.exists():
                raise
            record=restore.read(terminal)
            if record['errors'] or record['timed_out'] or not record['cleanup_ok'] or not record['desktop_closed']:
                raise
            traceback.print_exc()
            result=False
        ok=ok and result
    return ok


if __name__=='__main__':
    revision,prefix,*cases=sys.argv[1:]
    assert cases and len(set(cases))==len(cases)
    raise SystemExit(0 if execute(revision,prefix,cases) else 1)
