"""No game access. Split two existing identical-donor line 81 to 89 recordings at common frame callbacks."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from profile_event import base, WORK, need, sha, read, exact

STATIC=base.I/"regression/track01"
SYNC=WORK/"sync01"
SEED="f4e492a8e94717365a8816818d3db37a6d688771ba5704430063b877da285f72"
PCK="20ba6bc8f34294987f291fc57b6e70a42f79a160c421a2b8ec8135da3abe9ba5"


def original(folder,signature,pack):
    seal=exact(folder/"complete.json")
    need(sha(seal)==signature,"recording")
    job=folder/"event"
    h=read(seal)
    run=read(folder/"run.json")
    record=read(job/"verified.json")
    need(h["run"]==record["run"]==sha(exact(folder/"run.json")) and
         h["verified"]==sha(exact(job/"verified.json")) and run["seed"]==sha(exact(job/"inputs.json"))==SEED
         and run["pck"]==pack and all(sha(exact(job/name,job))==v for name,v in record["evidence"].items()),"receipt")
    base.terminal_ok(read(job/"seat.json"))
    seq=read(job/"result.json")
    need(seq["ok"] and seq["all_ages"] and not seq["errors"] and seq["pin"]==pack,"runtime")
    return seq


def sample(r):
    trail=r["trail"]
    page=next(x for x in trail if x["step"]=="line-89" and x["hook"]=="draw")
    image=next(x for x in trail if x["bg"]=="OT:PIC.LPK/ai_07.elg" and x["hook"]=="draw")
    frame=image["process"]
    def read_us(source,stage):
        stamps=[x["us"] for x in source if x["process"]==frame and x["hook"]==stage]
        need(len(stamps)==1,stage)
        return stamps[0]
    start=read_us(trail,"process")
    voice=next(x for x in trail if x["hook"]=="audio_added" and x["item"].get("bus")=="FormalVoice")
    need(r["static_reference"]["position"]==["OT","s04_13b.sob","line-81"] and
         page["process"]==frame+1==voice["process"] and image["us"]<voice["us"]<page["us"] and
         page["voice"]["playing"] and abs(voice["item"]["duration"]-2.4245)<.01,"original progression")
    values={"before_image_frame":start,"image_frame":image["us"]-start,"to_voice":voice["us"]-image["us"],
        "voice_to_page":page["us"]-voice["us"],"total":page["us"]}
    need(sum(v for k,v in values.items() if k!="total")==page["us"],"partition")
    internal={}
    if "clock_trace" in r:
        enter,ready,pre,post=[read_us(r["clock_trace"],key) for key in ["layer_enter","mesh_on","pre","post"]]
        need(start<=enter<=ready<=pre<post and abs(post-image["us"])<1000,"clock")
        internal={"until_layer_enters":enter-start,"enter_to_mesh":ready-enter,"mesh_to_pre":pre-ready,
                  "pre_to_post":post-pre,"callback_offset":image["us"]-post}
        need(sum(internal.values())==values["image_frame"],"subframe partition")
    return {"frame":frame,"next_frame":page["process"],"common_us":values,"inside_us":internal}


def main():
    a=original(STATIC,"d82a0ec779a3d6602adabb83f708d87ca596b9aa60ab61ef0c5b12a5b74d732a",base.BASE_SHA)
    b=original(SYNC,"d79bd585fb7f566e0ef163e0496214f358686c382584e83eebec9dfc7c04b176",PCK)
    out={"static":sample(a),"cold":sample(b),"repeat":sample(b["repeated"])}
    for key in ("static","repeat"):
        for section in ("common_us","inside_us"):
            v=out[key][section]
            if v:out["cold_minus_"+key+"_"+section]={k:out["cold"][section][k]-x for k,x in v.items()}
    print(json.dumps(out,indent=2))


if __name__=="__main__":
    main()
