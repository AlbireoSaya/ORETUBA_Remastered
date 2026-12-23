"""Episode 06 X preflight for the r22 music policy. Production encoding stays on r04."""
from pathlib import Path
import hashlib

R06=Path(__file__).resolve().with_name("render-r06.py")
R06_PIN="d0784ecd72f2a4b40eaed5d0a0b2860ea52d5bd44cd0f0c9f9caa935c54ea70e"
ROUTES_PIN="34b8d16838d23551e1a7801202c0ea30db69364bd7acdcb67357dda7368de905"
TAG="ab24b7941c64-episode-06-r23"

def _episode_base():
    data=R06.read_bytes()
    if hashlib.sha256(data).hexdigest()!=R06_PIN:
        raise ValueError("changed r06")
    # Use this file's __file__ for SELF, receipts, retries and E ownership.
    # CLI rendering is disabled. r22 replaces _episode_admission on the X queue.
    body,marker,_=data.decode().rpartition('if __name__=="__main__":')
    if not marker:
        raise ValueError("r06 CLI missing")
    exec(compile(body,str(R06),"exec"),globals())

_episode_base()
_episode_admission=admission

def _episode_routes():
    path=J/"queue/r16/r23/templates.json"
    need(tree(path.parent) and plain(path,True),"unsafe route source")
    data=path.read_bytes()
    need(hashlib.sha256(data).hexdigest()==ROUTES_PIN,"changed r23 routes")
    routes={k:v for k,v in json.loads(data).items() if v["delivers"]}
    scope={f"common-{i:03d}" for i in range(76,86)} | {
        "common-084-alt-220"}
    need(set(routes)==scope and all(v["delivers"]==[k] and re.fullmatch("[0-9a-f]{64}",v["sha"])
         for k,v in routes.items()),"wrong episode 06 deliveries")
    return {k:v["sha"] for k,v in routes.items()}

TEMPLATES=_episode_routes()
ALLOWED={key:(None,None) for key in TEMPLATES}
ORIGINAL={}

def admission(take):
    key=_episode_admission(take)
    row=read(JOBS/"production/state.json")["jobs"][key]
    need(row["take"]==Path(take).name and row.get("episode_origin")==TAG and
         row.get("episode_spill") in (None,TAG) and row.get("e_spill") in (None,SELF),
         "wrong episode 06 claim")
    return key

if __name__=="__main__":
    raise SystemExit("Use the r23 X controller with r22 checked_preflight and the r04 encoder")

