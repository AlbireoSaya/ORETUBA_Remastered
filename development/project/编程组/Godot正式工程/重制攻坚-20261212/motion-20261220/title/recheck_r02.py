"""Offline r02 delta. Compare the old and new title manifests without overwriting r01 evidence."""
import argparse
import json
import os
import sys

import verify as v
from flow_cases import run_controller

KEY = "motion/title/routes/eyes/lid.gdshader"
PIN = "6af127d289dba32d0f8de6bc917a4b338984fe8b088b6fcb900bc10c07d7d12c"
REVIEW = v.S.parent/"证据/口型修订-r03/独审/十五景与教室-6af127d2.md"
OLD = "e81d59ba768b0c5547bc12cebcedc6106f988b445eb356a8f26f2fd9fb25e896"
NEW = "e0a876f2988ca88ed81360cdff2761bee8b09c75cf6dfa83b020521ece429c4d"


def audit():
    out = (v.I/"title/r02").resolve(strict=True)
    assert out.drive.lower()=="x:" and out.parent==(v.I/"title").absolute()
    for k in ("TEMP","TMP","TMPDIR","APPDATA","LOCALAPPDATA","USERPROFILE","XDG_CACHE_HOME"):
        os.environ[k]=str(out)
    sys.path.insert(0,str((v.I.parent/"gateway/parser").resolve()))
    old, new = (v.F/"seals"/name for name in ("r01.json","r02.json"))
    assert (v.sha(old),v.sha(new)) == (OLD,NEW)
    assert v.sha(REVIEW)=="5406eccba4342fb23df9aaf4f17947fadf681236dc419b65508cea6d270ffea9"
    assert PIN in v.read(REVIEW) and "**通过。**" in v.read(REVIEW)
    original, current = map(lambda p:json.loads(v.read(p)),(old,new))
    assert current["version"]=="r02" and original["version"]=="r01" and len(current["files"])==40
    assert set(original["files"])==set(current["files"])
    previous = v.F/"history/r01"
    old_report = json.loads(v.read(v.F/"离线复核-r01.json"))
    for key,expected in old_report["checks"].items():
        root = previous if key=="sources.json" else v.F
        assert v.sha(root/key)==expected, key
    for key,expected in old_report["details"].items():
        assert v.sha(v.I/"title"/key)==expected, key
    assert v.sha(previous/"project"/KEY)==original["files"][KEY]["sha256"]
    assert v.sha(v.U/"routes/eyes/lid.gdshader")==v.sha(v.P/KEY)==current["files"][KEY]["sha256"]==PIN
    assert current["files"][KEY]["before"] is None
    original["version"]="r02"
    original["files"][KEY].update(bytes=(v.P/KEY).stat().st_size,sha256=PIN)
    assert original==current
    mapping = json.loads(v.read(previous/"sources.json"))
    mapping[KEY].update(source_sha256=PIN,sha256=PIN)
    assert mapping==json.loads(v.read(v.F/"sources.json"))
    def interface(path):
        return [s for s in v.read(path).splitlines() if s.startswith(
            ("uniform ","varying ","#include ","shader_type ","render_mode "))]
    assert interface(previous/"project"/KEY)==interface(v.P/KEY)
    result=v.source_checks()
    rows=v.catalogue()
    layers=v.geometry(rows)
    for name,value in (("layouts",layers),("resources",rows)):
        assert json.loads(json.dumps(value))==json.loads(v.read(v.I/"title"/(name+".json")))
    cases=run_controller(v.read(v.P/"motion/title.gd"),v.read(v.M/"scenes.gd"),v.constant,rows)
    result.update(tool="offline, no Godot or live renderer", scenes=len(rows),
                  texture_paths=sum(len(x) for x in rows.values()), geometry_layouts=len(layers),
                  face_points=sum(x["checked_face_points"] for x in layers.values()),flow_cases=cases)
    assert json.loads(v.read(out/"verified.json"))==result
    first=json.loads(v.read(v.I/"title/verified.json"))
    assert first["candidate_sha256"]!=result["candidate_sha256"]
    assert dict(first,candidate_sha256=result["candidate_sha256"])==result
    result.update(seal_sha256=NEW, previous_seal=OLD, delta=[KEY], program_bytes=sum(
        x["bytes"] for x in current["files"].values()), independent_trial_review=v.sha(REVIEW),
        checks={k:v.sha(v.F/k) for k in ["接入说明-r02.md","sources.json","verify.py","flow_cases.py",
                                          "production.txt","recheck_r02.py","history/r01/sources.json"]},
        details={k:v.sha(v.I/"title"/k) for k in ["r02/verified.json","resources.json","layouts.json"]})
    return result


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--record",action="store_true")
    record=a.parse_args().record
    output=v.F/"离线复核-r02.json"
    obj=audit()
    if record:
        with output.open("xb") as f:
            f.write((json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode())
    assert json.loads(v.read(output))==obj
    print("title:r02",obj["seal_sha256"],"delta",obj["delta"],"verified",v.sha(output))
