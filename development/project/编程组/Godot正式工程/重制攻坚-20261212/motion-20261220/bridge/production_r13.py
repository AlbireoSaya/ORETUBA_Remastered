"""Compare the reviewed r13, the cold run and the complete production module. X only."""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path
from archive_r10 import ROOT, DEST, PIN, backup, checked

F = ROOT.parent
I = next(q for q in ROOT.parents if (q/'Galgame.md').exists())/'临时/Wingless-FullMotion-20261219/formal'
STAGE = ROOT/'staging/r13'
RUN = I/'regression/coldbridge03'
COLD = I/'release/coldbridge03'
PERF = 'd7aaa49ee04ac350100730a4cceff6e71a83f2d1db52e4a07a16764ed4bbe010'
TRIAL = '4a954e9fcf9441063cb094f82c46d4888a4406b9b387ae5c66058dd6439bb5f2'
BUNDLE = '449101774accc43b28f2dc01dcd01fe058f146914dab55d3888be0bd3738ad8e'
DELTA = '09b45f0cfaabb93cd16c6f25c8aab650a7afb943d7414c2c963769477248328a'
COMPLETE = '4ee52b28cd51337d1752f05d7583cd65db19efae9d460d2b9c9aaaf9318a8444'
VERIFIED = '91f0912d76f99a9a0f9b33773d3e245652d4f905509c0c257d4cc9dd7f6b76eb'
SCOPE = {'formal/player.gd','formal/presentation.gd','motion/bridge.gd'}
SHA = lambda b: hashlib.sha256(b).hexdigest()


def pin(path, key):
    return json.loads(checked(path,key))


def evidence():
    receipt=pin(RUN/'complete.json',COMPLETE)
    assert receipt["case"]=="cold" and receipt["verified"]==VERIFIED
    confirmed=pin(RUN/"cold/verified.json",VERIFIED)
    assert confirmed["run"]==receipt["run"]
    run=pin(RUN/"run.json",receipt["run"])
    assert run["pck"]==run["files"]["Wingless.pck"]==BUNDLE
    assert run["case"]=="cold" and run["mode"]=="live" and run["label"]=="coldbridge03"
    assert run["probe"]==run["files"]["story_regression.gd"]
    checked(RUN/"probe.gd",run["probe"])
    for name,digest in confirmed["evidence"].items():
        assert Path(name).name==name
        checked(RUN/"cold"/name,digest)
    summary=confirmed["summary"]
    assert not summary["incomplete"] and summary["process"]=="exited" and all(summary["observations"].values())
    record=pin(RUN/"cold/result.json",confirmed["evidence"]["result.json"])
    assert record["ok"] and record["pin"]==BUNDLE and not record["errors"] and all(record["checks"].values())
    for name,key in [("qa","fixture"),("edge","edge")]:
        assert run["files"]["cold"+name+".gd"]==record[key]["script"]
        checked(STAGE/(name+".gd"),record[key]["script"])
        assert record[key]["test"]["ok"] and not record[key]["test"]["errors"]
    tests=record["fixture"]["test"]["checked"]
    assert len(tests)==len(set(tests))==35
    raw=record["edge"]["test"]["raw"]
    assert record["edge"]["test"]["patched"]
    assert all(raw[k] is False for k in ("stale_snapshot","loss_on_rollback","parked_after_seek","audible_after_seek"))
    for key in ("same","prelude","foreign","blocked"):
        row=raw[key]
        assert row["setup"] and row["page_unchanged"] and not row["pending"]
        assert row["playing"]==row["same"]==(key in {"same","prelude"})
    for key, items in {
        "modal":{"accept","cancel","same-frame","pending-draw","close-ask-first","close-audio-first","same-accept"},
        "domain":{"canceled","changed"},
        "rebuilt":{"same","stage-failed","wrong-offset","wrong-visit"},
    }.items():
        row=raw[key]
        assert row["ok"] and items==set(row)-{"ok","source"}
        assert all(row[k]["ok"] for k in items)
    for name in ("canceled","changed"):
        d=raw["domain"][name]
        assert d["held"] and d["outcome"] and len(d["rejected"])==7 and all(d["rejected"].values())
    assert all(v["single"] and v["kept"] and v["deferred"] for k,v in raw["modal"].items() if k!="ok")
    actual=record["real_confirm"]
    assert [a["at"] for a in actual]==["hot","opened","drawn","cancelled","repeat","confirmed"]
    assert [a["callback"] for a in actual]==[0,0,0,0,0,1]
    assert [a["paused"] for a in actual]==[False,True,True,False,True,False]
    assert all(a["visible"]==a["paused"] and a["voice"]["playing"] and not a["suspended"] and not a["held"] for a in actual)
    assert len({(a["id"],a["voice"]["stream"],a["path"],a["offset"],a["voice"]["start"]) for a in actual})==1
    assert all(a["cell"]==["OT","s03_03e.sob","line-415"] for a in actual)
    ticks=[r for r in record["ticks"] if r["op"]=="anchor"]
    points={r["label"]:r for r in ticks}
    wait=[points[key] for key in ("publish","accepted","snapshot","pre-0","post-0")]
    start=next(r for r in ticks if r.get("voice",{}).get("playing"))
    assert summary["frame_precedes_play"] and start==summary["first_playing"]
    assert start["time"]>wait[-1]["time"] and all(not r["voice"]["playing"] for r in wait)
    assert all(r["source_voice"]=="" and r["step"]=="line-415" and r["where"]=="OT:s03_03e.sob" for r in wait+[start])
    assert len({(r["voice"]["player"],r["voice"]["stream"],r["path"],r["voice"]["offset"],
                 r["voice"]["volume_db"]) for r in wait+[start]})==1
    assert start["path"]==record["snap"]["path"] and start["voice"]["offset"]==record["snap"]["position"]==0.7459410429000854
    assert start["actors"]==start["mesh"]==2 and 0<=start["voice"]["seconds"]-record["snap"]["position"]<0.06
    return dict(complete=COMPLETE,verified=VERIFIED,result=confirmed["evidence"]["result.json"],
                accepted_to_draw_us=points["post-0"]["time"]-points["accepted"]["time"],
                first_playing_after_draw_us=start["time"]-points["post-0"]["time"],
                position=start["voice"]["seconds"],source_offset=record["snap"]["position"],
                actual_dialog=len(actual),isolated={"voice":35,"rollback":4,"modal":7,"domain":2,"rebuilt":4})


def binding():
    size=backup()
    old=pin(DEST/"seals/r10.json",PIN)
    new=pin(STAGE/"seal.json",TRIAL)
    delta=pin(COLD/"delta.json",DELTA)
    assert not new["production"] and delta["diagnostic"] and not delta["publishable"]
    assert delta["parent_pck"]==new["parent_pck"] and delta["pck"]==BUNDLE
    assert delta["owner_seal_sha256"]==TRIAL and delta["owner_seal_utf8"].encode()==checked(STAGE/"seal.json",TRIAL)
    assert new["parent_seal"]==PIN and delta["first_trial_sha256"]==new["r11"] and delta["previous_trial_sha256"]==new["r12"]
    assert "bridge:r10:"+PIN in delta["modules"] and "performance:roll05c:"+PERF in delta["modules"]
    assert set(old["files"])==set(new["files"])==SCOPE==set(delta["qa_patch"])==set((ROOT/"production.txt").read_text().splitlines())
    assert SCOPE=={p.relative_to(ROOT/"project").as_posix() for p in (ROOT/"project").rglob("*") if p.is_file()}
    sys.path.insert(0,str(F/"release"))
    from motion_pack import pk
    pack=pk.parse(checked(COLD/"Wingless.pck",BUNDLE))
    perf=pin(F/"performance/seals/roll05c.json",PERF)
    assert not SCOPE.intersection(perf["files"]) and not perf["sidecars"]
    for name,row in perf["files"].items():
        assert checked(F/"performance/archive/roll05c/project"/name,row["sha256"])==pack[name]
    overlay={}
    for name,v in new["files"].items():
        assert v["before"]==old["files"][name]["sha256"]
        assert delta["qa_patch"][name]=={k:v[k] for k in ("sha256","before","bytes")}
        raw=checked(STAGE/"project"/name,v["sha256"])
        assert raw==pack[name] and len(raw)==v["bytes"]
        overlay[name]=raw
    assert 'coldqa.gd' not in pack and 'coldedge.gd' not in pack
    return overlay,dict(previous=PIN,archived_bytes=size,reviewed=TRIAL,performance=PERF,pck=BUNDLE,
                        digest={k:SHA(v) for k,v in overlay.items()},measurements=evidence())


def bind_production(allow_unsigned=False):
    overlay,report=binding()
    for name,data in overlay.items():
        assert data==(ROOT/"project"/name).read_bytes()
    seal=ROOT/"seals/r13.json"
    if seal.is_file():
        original=pin(DEST/"seals/r10.json",PIN)
        original["version"]="r13"
        for name,data in overlay.items():
            original["files"][name].update(bytes=len(data),sha256=SHA(data))
        assert json.loads(seal.read_bytes())==original
        report["production"]=SHA(seal.read_bytes())
    elif not allow_unsigned:
        raise RuntimeError("production seal missing")
    return report


def promote():
    overlay,report=binding()
    if (ROOT/"seals/r13.json").exists() or not __debug__:
        raise RuntimeError("already sealed or assertions disabled")
    for name in overlay:
        dst=ROOT/"project"/name
        if dst.resolve()!=dst or dst.stat().st_nlink!=1 or dst.read_bytes()!=(DEST/"project"/name).read_bytes():
            raise ValueError("not an untouched single r10 source: "+name)
    for name,raw in overlay.items():
        (ROOT/"project"/name).write_bytes(raw)
    assert bind_production(True)==report
    return report


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    cli=argparse.ArgumentParser(description=__doc__)
    group=cli.add_mutually_exclusive_group()
    group.add_argument("--prepare",action="store_true")
    group.add_argument("--promote",action="store_true")
    args=cli.parse_args()
    if args.promote: output=promote()
    elif args.prepare: output=binding()[1]
    else: output=bind_production()
    print(json.dumps(output,indent=2))
