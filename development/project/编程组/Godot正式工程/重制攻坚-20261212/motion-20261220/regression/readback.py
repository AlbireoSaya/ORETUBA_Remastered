"""Compare already sealed KAZ transition pixels and AI_1713 startup clocks. Does not emit images or run a client."""
import argparse
from pathlib import Path

import regress as base
from regress import need,sha,read,exact,WORK,emit

FIXED={
    "cutbase01":"943f3577697be4c9aeb0be697b833770b53894fd189bb6bd4ab01024a61c8bbb",
    "cutlive01":"4cefd1726228215aaa2cde97a6d4185c7cf353a90d74e93e71e501e0ab3de286",
    "track01":"d82a0ec779a3d6602adabb83f708d87ca596b9aa60ab61ef0c5b12a5b74d732a",
    "track02":"1dffba8b4986116e72e17b19a37c6f5a879ed1795a291fca3b8cd9e86aed29b1",
}


def sealed(label,case):
    folder=exact(WORK/base.leaf(label),WORK)
    job=exact(folder/case,folder)
    digest=sha(exact(folder/"complete.json",folder))
    need(digest==FIXED.get(label,digest),label)
    latest=read(folder/"complete.json")
    need(latest["case"]==case and sha(job/"verified.json")==latest["verified"] and
         latest["run"]==sha(folder/"run.json"),"missing proof")
    review=read(job/"verified.json")
    need(review["run"]==latest["run"] and
         all(sha(exact(job/p,job))==q for p,q in review["evidence"].items()),"evidence changed")
    data=read(job/"result.json")
    need(data["case"]==case and data["ok"] and data["all_ages"] and
         data["pin"]==read(folder/"run.json")["pck"],label)
    return job,data,review["summary"],digest


def arm(labels):
    import numpy as np
    from PIL import Image
    def raw(folder,name):
        with Image.open(exact(folder/name,folder)) as native:
            return np.asarray(native)[493:744,817:1018,:3].astype(np.float64)
    ref,_,summary,_=sealed("cutbase01","duet")
    old,new=raw(ref,'native_0001.png'),raw(ref,'native_0009.png')
    shift=new-old
    visible=np.max(np.abs(shift),axis=2)>80
    normal=np.sum((shift**2)[visible])
    need(normal>0 and visible.sum()==10055,"ordinary sleeve reference")
    verdict={"roi_xyxy":[817,493,1018,744],"count":int(visible.sum()),"difference_threshold":80,
             "reference":["cutbase01/duet/native_0001.png","cutbase01/duet/native_0009.png"],
             "projection":"dot(pixel-old,new-old)/squared_length(new-old) across high-contrast sleeve pixels, not literal opacity",
             "runs":{}}
    for label in labels:
        folder,data,review,digest=sealed(label,"duet")
        timeline=data["timeline"]
        measurements=[]
        for row in timeline:
            if "file" not in row:continue
            path=row["file"]
            need(sha(exact(folder/path,folder))==review["frames"][path],"native raster changed")
            pixel=raw(folder,path)
            coefficient=float(np.sum(((pixel-old)*shift)[visible])/normal)
            measurements.append({"file":path,"frame":row["frame"],"ms":row["phase_ms"],
                "new_pose_coordinate":round(coefficient,5),"old_rgb_mae":round(float(abs(pixel-old)[visible].mean()),3),
                "new_rgb_mae":round(float(abs(pixel-new)[visible].mean()),3),"shader":row["displayed"]})
        direct=[r for r in timeline if r["place"][-1]=="line-942"]
        need(direct and all(row["voice"]["playing"] and not row["voice"]["paused"] for row in direct) and
             len({(row["voice_key"],row["voice"]["stream"],row["voice"]["start"]) for row in direct})==1,"audio binding")
        first=next(q for q in direct if q["physical_swap"]>timeline[0]["physical_swap"])
        verdict["runs"][label]={"receipt":digest,"measurements":measurements,
            "first_physical_publication_ms":first["phase_ms"],"tail_ms":direct[-1]["phase_ms"]-first["phase_ms"],
            "physical_total":direct[-1]["physical_swap"]-timeline[0]["physical_swap"],
            "at_least_500ms":direct[-1]["phase_ms"]-first["phase_ms"]>=500,"one_voice":direct[0]["voice_key"],
            "strictly_direct_cut":all((x["new_pose_coordinate"]<.05 if x["ms"]<150 else x["new_pose_coordinate"]>.95)
                                      for x in measurements),
            "pending_after_publication":sum(x.get("pose_pending",False) or x.get("pose_wait",0)>0
                for r in direct if r["phase_ms"]>=first["phase_ms"] for x in r["actors"])}
    return verdict


def sound(labels):
    runs={}
    base_inputs=None
    for label in labels:
        folder,v,summary,digest=sealed(label,"event")
        user=read(folder/"inputs.json")
        if base_inputs is None:base_inputs=user
        need(user==base_inputs and len(user)==5,"same five files required")
        a=summary["audio"]
        events=v["trail"]
        state=next(r for r in events if r["hook"]=="state" and r["step"]=="line-89")
        drawn=next(r for r in events if r["hook"]=="draw" and r["step"]=="line-89")
        need(state["sound"]["voice"]==a["expected_stream"] and a["voice_added"]==a["voice_finished"]==1,"voice")
        runs[label]=dict(receipt=digest,voice=state["sound"]["voice"],duration=state["voice"]["duration"],
            first_state_seconds=state["voice"]["seconds"],first_draw_seconds=drawn["voice"].get("seconds"),
            playing_when_drawn=drawn["voice"].get("playing",False),voice_draws=a["voice_draws"],
            first_draw_ms_from_node=a["ms_to_first_target_draw"],finished_ms_from_node=a["ms_to_finish"],
            state_to_draw_ms=(drawn["us"]-state["us"])/1000,one_engine_frame=state["process"]==drawn["process"],
            first_render_frame=drawn["process"],bgm_at_start=state["sound"].get("bgm"),
            bgm_at_end=events[-1]["sound"].get("bgm"),event_count=drawn["events"],raw_hashes=summary["pixels"])
    return {"identical_inputs":base_inputs,"runs":runs}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("--track",action="append",default=[])
    a=cli.parse_args()
    data={"arm":arm(["cutbase01","cutlive01"]),"voice":sound(["track01","track02"]+a.track),"tool":sha(Path(__file__))}
    target=WORK/(a.label+".json")
    emit(target,data)
    need(read(target)==data,"readback")
    print(target.name,sha(target))


if __name__=="__main__":
    main()
