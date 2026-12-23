"""Sealed r07 direct KAZ handover. No replacement of app assets, callbacks, game clocks or actor service."""
import argparse
import hashlib
from pathlib import Path

import combined
import isolate
import relay
import regress as base
from regress import HERE,I,PACK,need,sha,read,exact

PARENT="4c4e573d5f5da0a7bb807315208943ed677175373d726f727a6f4e387b5b304a"
PROOF="9bcace4450e82fe06cbec8450cc0336b85d3c7ac0f6c85ff137d9b8bdbdf9529"
R07="dd143e0fbffba2e192485666f4351d5af73430b3f69431d6204473077f81caff"
DELTA="7ac2f7049020d762ec5db912eb43d3d7f26d6aef200cdbe8a2e48c1489d64282"

INSERT='''	var direct:Dictionary=t._direct_slot
	effect.direct={}
	if not direct.is_empty():
		var tmp=direct.temporary
		var item:={"key":direct.key,"old":_surface(direct.old),"current":str(direct.current.texture.get_instance_id()),
			"next":str(direct.next.texture.get_instance_id()),"old_tracked":direct.old==stage._sprite_nodes.get(direct.key),
			"temporary":_surface(tmp) if is_instance_valid(tmp) else {},"material":is_instance_valid(t.material)}
		effect.direct=item
'''


def source():
    need(sha(HERE/"relay.py")=="2b53eaf9fc746f126df39e640a6e959bd5115e03e184a9b9dcb1f8b37decbba0" and
         sha(relay.EXTRA)=="bf500e871e4825a256bfb7491a92b7ce4ecbe58304ca82d78ca5d28be4163efa","reviewed probe")
    anchor=b"\treturn effect\n"
    raw=relay.source()
    need(raw.count(anchor)==1,"adapter branch")
    return raw.replace(anchor,INSERT.encode("utf8")+anchor)


def verify(job,v):
    observed=relay.inspect(job,v)
    for tag,take in v["runs"].items():
        segment=observed["runs"][tag]
        segment["composite_check_when_used"]=segment.pop("internally_consistent")
        seq=[r for r in take["frames"] if r["clock"].get("direct")]
        if not seq:continue
        del segment["composite_check_when_used"]
        states=[]
        for row in seq:
            clock=row["clock"]
            item=clock["direct"]
            live=item["temporary"]
            switch=clock["elapsed"]>=150
            check=(item["key"]=="1" and clock["duration"]==300 and clock["age"]==clock["elapsed"] and
                   clock["pose"]==clock["index"] and item["old_tracked"] and not item["material"] and
                   not clock["overlay"] and clock["pages"]==0 and clock["use_new"]==switch and
                   item["old"]["texture"]==item["current"] and item["old"]["visible"]!=switch and
                   bool(live)==switch and (not switch or
                   (live["visible"] and live["texture"]==item["next"] and live["order"]>item["old"]["order"])))
            by_id={a["id"]:a for a in row["actors"]}
            focus="portrait:kaz01a" if switch else "portrait:kaz01b"
            person=by_id.get(focus,{})
            second=by_id.get("portrait:asu08d",{})
            states.append(dict(ms=clock["elapsed"],frame=row["frame"],clock_and_pages=check,
                       speaker=focus,mouth=person.get("mouth"),ambient=second.get("time"),
                       partner_mouth=second.get("mouth"),solo=(set(by_id)=={focus,"portrait:asu08d"} and
                       second.get("mouth",1)==0 and not person.get("pending",True) and person["wait"]<=0)))
        segment["direct"]=states
        segment["clock_and_pages"]=all(s["clock_and_pages"] for s in states)
        segment["live_pair_only"]=all(s["solo"] for s in states)
    return observed


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.case="duet"
    a.sha=R07
    a.mode="live"
    a.delta=DELTA
    a.version="r07"
    checks=isolate.configure()
    checks["scene"]=relay.inputs(a.case)
    content=source()
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"relay.py",HERE/"isolate.py",HERE/"combined.py",relay.EXTRA)}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    _,side=combined.candidate("combined04",PARENT,"live",PROOF)
    folder=exact(I/"streaming/r07/diagnostic",I/"streaming")
    pack=exact(folder/PACK,folder)
    delta=exact(folder/"delta.json",folder)
    row=read(delta)
    need(sha(delta)==DELTA and row["base"]==PARENT and row["pck"]==sha(pack)==R07 and
         row["bytes"]==pack.stat().st_size and row["module"]=="streaming" and row["diagnostic"] and
         not row["publishable"] and row["label"]=="r07" and
         set(row["overlay"])=={"formal/ot_approx_transition_adapter.gd","formal/streaming_diagnostic_only.gd",
                               "formal/unified_picture_store.gd"},"r07 only")
    checks["parent"]={"delta":PROOF,"pck":PARENT}
    if a.label=="audit":
        print(checks["trial"])
        return
    job,r=relay.launch(a,content,checks,pack,side)
    result=verify(job,r)
    isolate.close(job,result)
    print("DIRECT_SAMPLES",len(result["runs"]["direct"].get("direct",[])))


if __name__=="__main__":
    main()
