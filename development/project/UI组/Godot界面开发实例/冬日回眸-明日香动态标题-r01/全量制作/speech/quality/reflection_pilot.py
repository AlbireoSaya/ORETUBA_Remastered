"""Bind the explicitly isolated light-reflection pilot to its source and per-frame replay."""
import argparse,hashlib,re
from packed_tracks import direct,reflection,SPECIAL
from frames import HERE,SP,RELEASE,TMP,sha,load,evidence
from audit import serial,jsonl,persist
from regions import overlay
from campaign import V7


def run():
    label="reflect01"
    folder=RELEASE/label
    probe=load(folder/"probe.json")
    result=load(folder/"result.json")
    assert result["source_unchanged"]and not result["errors"] and not probe["errors"]
    terminal=result["terminal"]
    assert terminal["cleanup_ok"]and terminal["desktop_closed"]and terminal["returncode"]==0
    assert not terminal["timed_out"]and not terminal["observer_errors"]and not terminal["errors"]
    assert probe["window"]==[1080,810]
    track=probe["details"]["tracks"]
    assert track["rgb"]==sha(folder/"tracks.rgb") and track["plan"]==sha(SP/"voice/times.json")
    a,b=overlay("teeth06"),overlay(label)
    assert a[0]==b[0]and a[1]["motion/faces/speech.json"]==b[1]["motion/faces/speech.json"]==V7
    changed={k:[a[1].get(k),b[1].get(k)]for k in sorted(a[1].keys()|b[1].keys())if a[1].get(k)!=b[1].get(k)}
    assert set(changed)=={"motion/actors/display.gdshader","motion/actors/slot.gd","motion/cg/paper.gdshader",
                           "motion/cg/surface.gd","motion/gateway/catalogue.gd"}
    source,seq=evidence("teeth06")
    idx={r["id"]:(r,p,d) for r,p,d in seq if r["id"]==SPECIAL}
    assert load(folder/"target.json")==[SPECIAL]
    cue,seen=direct(folder,probe,idx,[SPECIAL],load(SP/"voice/times.json")["actors"])
    analysis,detail=reflection(folder,probe,idx)
    assert set(probe["records"])==seen|{"reflect-"+k for k in analysis["moments"]}
    assert analysis["repeat177"]==0 and analysis["muted_to_restart"]==0 and analysis["weak_to_muted_above10"]>0
    counts={k:sha(folder/k)for k in ("probe.json","result.json","actual.json","target.json","tracks.rgb")}
    meta=dict(inputs=source,batch=label,overlay_delta=changed,phase=cue,reflect=analysis,verified_png=len(seen)+4,
        detail=hashlib.sha256(detail).hexdigest(),checks=counts,
        tools={k:sha(HERE/k)for k in ("reflection_pilot.py","packed_tracks.py","continuous.py","tracks.py","frames.py",
                                       "signals.py","regions.py","campaign.py","audit.py")})
    return meta,detail


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    a=cli.parse_args()
    assert re.fullmatch("[a-z0-9_-]+",a.run)
    meta,body=run()
    persist(TMP/"reflect01"/a.run,{"summary.json":serial(meta),"frames.jsonl":body},a.check)
    print(hashlib.sha256(serial(meta)).hexdigest(),meta["reflect"]["frames"],meta["verified_png"])
