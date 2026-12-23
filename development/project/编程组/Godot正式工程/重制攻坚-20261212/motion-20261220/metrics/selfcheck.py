"""Offline tests. No rendering, launches or writes."""
from pathlib import Path
import argparse
import json
import ast
from run import HERE,ROOT,OUT,I,SEEDS,FROZEN,seed_fingerprints,inputs
from summarize import cadence,dist
from seat import resources,confined

def main():
    for p in HERE.glob("*.py"):
        ast.parse(p.read_bytes())
    _,pin,_=inputs(argparse.Namespace(label="offline",pack=None))
    assert dist([])=={"n":0}
    assert dist([i*1000 for i in range(1,101)])["p99"]==99
    assert dist(range(1000,49000,1000))["p95"]==46
    assert cadence([33333]*250)["p95_within_30hz"]
    assert not cadence([33334]*250)["p95_within_30hz"]
    assert cadence([50000,100001,250001])["over_100ms"]==2
    for target in [ROOT,ROOT/"成品",I/"..",Path("fake"),Path("..")]:
        try:
            confined(target)
        except (RuntimeError,OSError):
            continue
        raise ValueError(target)
    _,decision=resources()
    assert decision({})!=""
    assert not decision(dict(system_physical_available_mib=2048,system_commit_headroom_mib=4096))
    assert decision(dict(system_physical_available_mib=2047,system_commit_headroom_mib=4096))
    assert decision(dict(system_physical_available_mib=2048,system_commit_headroom_mib=4095))
    pins=FROZEN
    assert pins=={s:seed_fingerprints(s) for s in SEEDS}
    probe=(HERE/"probe.gd").read_text(encoding="utf8")
    for s in ["save_png","get_image(","get_texture(","stream.get_data(","AudioStreamPlayer.new(","FileAccess.READ"]:
        assert s not in probe,s
    assert "RenderingServer.frame_post_draw" in probe and 'get_tree().quit' in probe
    print(json.dumps(dict(ok=True,settings02=pin,fixtures=list(pins),game_started=False)))

if __name__=="__main__":
    main()
