"""Rank real sampled changes per voiced character to select a continuous-motion check."""
import argparse,re,hashlib
from collections import defaultdict
from frames import evidence,VOICES,HERE,TMP,sha,PHASE
from campaign import TRIALS
from signals import diff,count
from audit import persist,serial,jsonl
from changes import read


def choose(run):
    folder=TMP/TRIALS/run
    meta,tab=read(folder)
    inputs,rows=evidence(TRIALS)
    assert inputs==meta["inputs"]
    actors=defaultdict(list)
    for r,p,data in rows:
        if not r["voice"]or not p:continue
        uid=r["id"]
        z=tab[uid]
        assert not z["critical"] and z["rgb_sha"]=={t:r["states"][t]["rgb_sha"]for t in PHASE}
        stats={t:count(diff(data[t],data["rest"])>10)for t in ("weak","half","peak")}
        assert stats["peak"]==z["changed10"]
        actors[r["actor"]].append(dict(id=uid,kind=p["kind"],batch=z["batch"],active=z["active_px"],
            core=z["core_px"],flags=z["flags"],step=z["phase_change"],**stats))
    assert len(actors)==34 and set(actors)==set(VOICES) and sum(map(len,actors.values()))==1653
    result={}
    for actor,records in sorted(actors.items()):
        by=lambda *fields:sorted(records,key=lambda z:tuple(z[t] for t in (*fields,"id")))[:5]
        result[actor]=dict(n=len(records),small=by("peak","half","weak","core"),
                        weak=by("weak","half","peak","core"),narrow=by("core","active","peak"))
    return dict(inputs=sha(folder/"manifest.json"),reference=TRIALS,window=[1080,810],minimum_max_channel=11,
                phase_reference="rest",actors=result,tools={k:sha(HERE/k) for k in
                    ("select_tracks.py","audit.py","campaign.py","changes.py","frames.py","signals.py")})


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    a=cli.parse_args()
    assert re.fullmatch("[A-Za-z0-9_-]+",a.run)
    chosen=choose(a.run)
    body=serial(chosen)
    persist(TMP/TRIALS/a.run,{"select_tracks.json":body},a.check)
    print(hashlib.sha256(body).hexdigest(),len(chosen["actors"]))
