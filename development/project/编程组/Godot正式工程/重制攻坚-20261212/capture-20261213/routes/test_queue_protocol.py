"""Exercise the real queue transition function in memory. Does not launch the player."""
from pathlib import Path
from unittest.mock import patch, MagicMock
from types import SimpleNamespace
import sys
from catalog import HERE, read, PIN
from supply import make_jobs, BASE

sys.path.insert(0,str(HERE.parent/"queue"))
import run


def check():
    jobs=make_jobs(read(HERE/"catalog.json"))
    leads=[x for x in jobs.values() if not x["delivers"]]
    normal=[x for x in jobs.values() if x["delivers"]]
    assert min(x["priority"] for x in leads)>max(x["priority"] for x in normal)
    assert all(not x["output_segments"] for x in leads)
    # Stub files and desktop. Exercise only the queue state transition.
    fake=MagicMock()
    fake.stat.return_value.st_size=7
    root=BASE/"routes-dev"/"offline-only"
    take=root/"take"
    terminal={"all_ages":True,"code":0}
    desk=dict(managed=True,launch=dict(cleanup_ok=True,desktop_closed=True,returncode=0,desktop_name="offline",pid=0))
    for job in [*leads,normal[0]]:
        q=SimpleNamespace(take=lambda _:take,root=root,pending_plan=False)
        mock_receipt=dict(status="recorded_review_pending",closed=True,managed=True,terminal=terminal,
                          capture_bytes=7,job_id=job["job_id"],package={"Wingless.pck":PIN})
        docs={"receipt.json":mock_receipt,"terminal.json":terminal,"desktop.json":desk,"assignment.json":job,"input.json":job}
        row=dict(phase="capture",sha="input",capture_path=str(fake))
        with patch.object(run,"read",lambda name:docs[name.name]), patch.object(run,"digest",lambda path:"offline"), \
                patch.object(run,"capture_path",lambda *args:fake),patch.object(Path,"is_file",return_value=True):
            run.Queue.valid_result(q,row)
        assert row["phase"]==("encode" if job["delivers"] else "seed")
        assert row["recorded"] and q.pending_plan
    print({"offline_seed_transitions":len(leads),"ordinary_transition":"encode",
           "max_delivery_priority":max(x["priority"] for x in normal),"min_seed_priority":min(x["priority"] for x in leads)})


if __name__=="__main__":
    check()

