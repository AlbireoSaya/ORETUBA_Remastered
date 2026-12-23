"""Print unsigned r11 or r12 request to stdout only. All checks are read-only."""
import argparse
import json
import sys
from dispatch import BatchQueue, ticket_file, checks, t, run


def readonly():
    q = BatchQueue.__new__(BatchQueue)
    q.root = run.PROD
    q.state = run.read(q.root/"state.json")
    q.rows = q.state["jobs"]
    q.encoder = "gpu"
    q.releasing = {}
    q.active = {key for key,row in q.rows.items() if row.get("running")}
    q.pending_plan = False
    q.folders = {"X":run.OUT/("批次-"+t.BATCH),"E":run.SPILL/("批次-"+t.BATCH)}
    return q


def draft(key):
    q = readonly()
    row = q.rows[key]
    if key in checks.FIXED or (key==t.ROUTE and row.get("failed_stage")=="capture"):
        return t.inbox(q,key),t.draft(key)
    run.require(row["take"] not in q.state.get("approved_encodes",{}),"Already approved")
    return ticket_file(q,row),checks.request(q,key,row,full=True)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("job")
    path,data = draft(run.ident(p.parse_args().job))
    print(path,file=sys.stderr)
    print(json.dumps(data,indent=2,ensure_ascii=False))

