"""Episode 05 only. Pin the r18 route plans and the unmodified r06 GPU/QA chain."""
from pathlib import Path
import hashlib

R06=Path(__file__).resolve().with_name("render-r06.py")
R06_PIN="d0784ecd72f2a4b40eaed5d0a0b2860ea52d5bd44cd0f0c9f9caa935c54ea70e"
ROUTES_PIN="30b79b169ddc925b2d41dfc296c8d40068d8d1cbd103bd5d5b109d8360fa511d"
TAG="ab24b7941c64-episode-05-r18"

def _episode_base():
    data=R06.read_bytes()
    if hashlib.sha256(data).hexdigest()!=R06_PIN:
        raise ValueError("changed r06")
    # Use this file's __file__ for SELF, receipts, retries and E ownership.
    # r06 loads the r05 CLI in _cli. Invoke it only after installing this scope.
    body,marker,_=data.decode().rpartition('if __name__=="__main__":')
    if not marker:
        raise ValueError("r06 CLI missing")
    exec(compile(body,str(R06),"exec"),globals())

_episode_base()
_episode_admission=admission

def _episode_routes():
    path=J/"queue/r16/r18/templates.json"
    need(tree(path.parent) and plain(path,True),"unsafe route source")
    data=path.read_bytes()
    need(hashlib.sha256(data).hexdigest()==ROUTES_PIN,"changed r18 routes")
    routes={k:v for k,v in json.loads(data).items() if v["delivers"]}
    scope={f"common-{i:03d}" for i in range(61,76)} | {
        "common-065-alt-205","common-070-alt-209","common-073-alt-211"}
    need(set(routes)==scope and all(v["delivers"]==[k] and re.fullmatch("[0-9a-f]{64}",v["sha"])
         for k,v in routes.items()),"wrong episode 05 deliveries")
    return {k:v["sha"] for k,v in routes.items()}

TEMPLATES=_episode_routes()
ALLOWED={key:(None,None) for key in TEMPLATES}
ORIGINAL={}

def admission(take):
    key=_episode_admission(take)
    row=read(JOBS/"production/state.json")["jobs"][key]
    need(row["take"]==Path(take).name and row.get("episode_origin")==TAG and
         row.get("episode_spill") in (None,TAG) and row.get("e_spill") in (None,SELF),
         "wrong episode 05 claim")
    return key

if __name__=="__main__":
    exec(compile(_cli,str(BASE),"exec"),globals())

