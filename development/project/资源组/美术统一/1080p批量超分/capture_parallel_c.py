"""Persist submissions and tool returns for the fixed parallel-C component queue."""
from pathlib import Path
import json
import sys
from hashlib import sha256

LANE=Path(__file__).resolve().parent/"lanes/portrait-face-longrun"
WORK=LANE/"parallel-C-model"
QUEUE=WORK/"dispatch.json"
def atomic(path,row):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")
    tmp.replace(path)

def run():
    mode=sys.argv[1]
    pending=json.loads(QUEUE.read_bytes())["pending"]
    ix={x["job_id"]:x for x in pending}
    if mode=="get":
        start,end=map(int,sys.argv[2:])
        rows=[x for x in pending[start:end] if not (WORK/"submitted"/f'{x["job_id"]}.json').is_file()
              and not (WORK/"returns"/f'{x["job_id"]}.json').is_file()]
        print(json.dumps(rows,ensure_ascii=False))
        return
    content=json.load(sys.stdin)
    if mode=="sent":
        for r in content:
            assert r["job_id"] in ix
            spot=WORK/"submitted"/f'{r["job_id"]}.json'
            assert not spot.is_file()
            atomic(spot,r)
        return
    assert mode=="returned"
    r=content
    assert r["job_id"] in ix and (WORK/"submitted"/f'{r["job_id"]}.json').is_file()
    if r.get("raw"):
        p=Path(r["raw"])
        assert p.is_file()
        r["raw_sha256"]=sha256(p.read_bytes()).hexdigest()
    spot=WORK/"returns"/f'{r["job_id"]}.json'
    assert not spot.is_file()
    atomic(spot,r)
if __name__=="__main__":
    run()

