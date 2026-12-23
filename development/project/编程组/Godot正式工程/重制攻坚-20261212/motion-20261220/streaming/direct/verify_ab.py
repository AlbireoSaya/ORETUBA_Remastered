"""Audit the isolated, like-for-like, naturally completed three-click trial.

The live reader emits cumulative counters. Subtract only within one process
and follow a click past first display to the next before_load checkpoint.
Do not classify a guard rejection, missing sample or early load as a success.
"""
from pathlib import Path
from statistics import median
import argparse
import sys
import json

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import diagnose
import observer02
from diagnose import offline, plan, r, p, ADAPTER

NATURAL = "b6623890be854c36961ed737394fed51133c386454722e82d5afe4a3da1c1197"
EXT = "3a9cf73482dd035925eefa1fb6504c29e032d9e210d6709dc141e5a263b1f493"
FAILED_OR_UNRUN = {
    "r06":"7e5bf819b5acf669b1317237bcb8b5cd74aeae47132124b104e69aebabfe5ce7",
    "r07":"dd143e0fbffba2e192485666f4351d5af73430b3f69431d6204473077f81caff",
}
PCK = {
    "r08":"fb3dfc1e085740ac6b5ba5d9004e5bf3ca23fddf9bd389e61388be84edb70628",
    "r09":"c3936efad0eef891504cfbdf79415f1009d855aa89b90bfb329ca406bf1611d2",
}
OUT = r.TMP/"slot-comparison-r01.json"


def packages():
    parent=offline.L/"Wingless.pck"
    assert r.sha(parent)==offline.BASE
    # The owner's live tree advanced after sealing. The exact 39 inputs of
    # combined04 remain available in the isolated, immutable r02 candidate.
    sealed=r.read(offline.L/"seals/actors.json")["files"]
    offline.STAGE=r.I/"actors/r02dev/project"
    assert len(sealed)==39 and all(r.sha(offline.STAGE/k)==v["sha256"] for k,v in sealed.items())
    overlays={}
    for label,digest in PCK.items():
        folder=r.TMP/label/"diagnostic"
        delta=r.read(folder/"delta.json")
        assert delta["diagnostic"] and not delta["publishable"] and delta["base"]==offline.BASE
        assert delta["label"]==label and delta["module"]=="streaming"
        assert delta["pck"]==r.sha(folder/"Wingless.pck")==digest
        delta_source=observer02.payload(label=="r09")
        old="r06" if label=="r08" else "r07"
        earlier=r.read(r.TMP/old/"diagnostic/delta.json")
        assert earlier["pck"]==FAILED_OR_UNRUN[old] and earlier["base"]==offline.BASE
        assert [k for k,v in earlier["overlay"].items() if delta["overlay"][k]!=v]==[p.HELPER]
        assert delta["overlay"]=={k:p.sha(v) for k,v in delta_source.items()}
        overlays[label]=delta["overlay"]
    assert overlays["r08"].keys()==overlays["r09"].keys()
    assert [k for k,v in overlays["r08"].items() if v!=overlays["r09"][k]]==[ADAPTER]
    return overlays


def windows(t):
    events=t["events"]
    labels=[j for j,e in enumerate(events) if e[0]=="diagnostic"]
    rows=[j for j in range(len(labels)) if events[labels[j]][3]["tag"]=="click_before"
          and events[labels[j]][3]["at"]==r.START]
    calls=[q for q in t["calls"] if q.get("from")==r.START and q.get("to")==r.END]
    assert len(rows)==len(calls)==3 and len(t["lines"])==7
    for idx,(j,call) in enumerate(zip(rows,calls)):
        span=labels[j:j+5]
        a,b,c,d,e=[events[q]for q in span]
        assert [z[3]["tag"] for z in [a,b,c,d,e]]==["click_before","line:"+r.END,"click_before","before_load","load"]
        assert [z[3]["at"] for z in [a,b,c,d,e]]==[r.START,r.END,r.END,r.END,r.START]
        assert a[1]<=call["input"]<=call["input"]+call["draw"]<=b[1]
        stages=[(z[0],z[3].get("at",z[3].get("status"))) for z in events[span[0]+1:span[1]] if z[0] in ["state","present"]]
        assert stages==[("state",r.SCENE+"/"+r.NATIVE),("present","ot_stage_approx_complete"),("state",r.END)]
        former,current,restored=t["lines"][idx*2:idx*2+3]
        assert former["at"]==restored["at"]==r.START and current["at"]==r.END
        assert all(z["actors"]==2 for z in [former,current,restored])
        assert former["stage"]==restored["stage"]==r.ASSETS
        assert current["stage"] in (r.ASSETS,r.ASSETS.replace("kaz01b","kaz01a"))
        assert call["actors"]==2 and current["voice_set"]
        yield span,call,current,r.delta(a,b),r.delta(a,d),r.delta(d,e),d[1]-b[1]


def values(data,head):
    rows=[]
    for k,v in data.items():
        if k.startswith(head):
            count,_,units=v
            assert count>0
            rows.append([int(k[len(head):]),count,units])
    return sorted(rows)


def memory(meters,kind):
    at=meters.get(kind+".admitted")
    finish=meters.get(kind+".commit")
    samples=values(meters,kind+".sample.")
    if not at or not finish or at[0]!=1 or finish[0]!=1 or not samples:
        return {"sampled":False}
    # The engine reports the whole process. Repeated same-age probes are
    # recorded as per-age arithmetic means rather than invented peaks.
    records=[[age,n,round(s/n)] for age,n,s in samples]
    return {"sampled":True,"start":at[2],"post":finish[2],"samples_ms_n_bytes":records,
            "max_age_mean_delta_B":max(q[2]for q in records)-at[2],"post_delta_B":finish[2]-at[2]}


def measures(label,window):
    marks,call,current,clicked,total,loaded,held=window
    first={k:int(call[k]) for k in ("dispatch","state","post","draw")}
    count=lambda k:total.get(k,[0,0,0])[0]
    units=lambda k:total.get(k,[0,0,0])[2]
    display=values(total,"display.")
    final=units("clock.final")
    samples=sum(n for _,n,_ in display)
    direct=count("page.direct")==1
    surfaces={k:v for k,v in total.items()if k.startswith(("surface.","only_body."))}
    declines={k:plan.DIRECT.splitlines()[int(k.split(".")[-1])-2].strip() for k in total if k.startswith("decline.")}
    checks={
        "one_request":count("submit.cross.submitted")==1 and units("submit.cross.submitted")==300 and count("plan.pure")==1,
        "natural_end":bool(display) and count("clock.final")==1 and final>=300 and held>=500000,
        "physical_once":count("publish.age")==1 and units("publish.age")==final and count("transition._publish")==1,
        "clock_both_sides":bool(display) and any(age<150 for age,n,_ in display) and any(150<=age<300 for age,n,_ in display),
        "eligible_path":direct==(label=="r09") and not declines,
        "viewport_count":count("page.viewport")== (0 if label=="r09" else 2),
        "viewport_samples":bool(display) and all(s==n*(0 if label=="r09" else 2) for _,n,s in display),
        "committed_surface":count("surface.committed.animated")+count("surface.committed.static")==1,
        "voice_first":current["voice_playing"] and call.get("new_voice")==True,
    }
    if label=="r09":
        before=sum(n for age,n,_ in display if age<150)
        after=samples-before
        checks.update(one_visible=count("only_body.1")==samples and samples>0,
                      old_animated=before>0 and count("surface.old.animated")==before,
                      new_animated=after>0 and count("surface.new.animated")==after,
                      published_animated=count("surface.committed.animated")==1,
                      switch_once=count("transition._switch_direct")==1)
    return {"markers":marks,"checks":checks,"first_us":first,"hold_us":held,
            "click":clicked,"elapsed_ms_and_pages":display,
            "decline_guards":declines,"surfaces":surfaces,
            "begin_us":total.get("transition.begin_source",[0,0])[1],
            "switch_us":total.get("transition._switch_direct",[0,0])[1],
            "publish_us":total.get("transition._publish",[0,0])[1],
            "draw_sum_us":total.get("transition.draw",[0,0])[1],
            "final_ms":final,"committed_ms":units("publish.age"),"viewport_count":count("page.viewport"),
            "target_pixels":units("page.viewport"),"rgba8_equivalent_bytes":units("page.viewport")*4,
            "textures":memory(total,"textures"),"video":memory(total,"video"),
            "loaded_calls":{k:v for k,v in loaded.items() if k.startswith(("transition.","display.","page.","clock."))}}


def run(label):
    folder=r.I/"metrics"/("stream"+label[1:]+"-pair")
    r.check_metadata(folder/"host/formal_data")
    launch,verdict,t=[r.read(folder/x)for x in ("launch.json","verdict.json","timing.json")]
    assert verdict["ok"] and verdict["returncode"]==verdict["errors"]==0 and t["ok"] and not t["failures"]
    assert launch["loops"]==3 and t["level"]==launch["level"]=="trace" and launch["case"]==t["case"]=="pair"
    assert launch["settings02"]==r.BASE and launch["sha256"]==PCK[label]
    assert launch["variant"]=="natural" and launch["probe"]==NATURAL==r.sha(folder/"host/metrics_observe.gd")
    assert launch["binaries"]["WinglessMotion.assets"]==EXT==r.sha(folder/"host/WinglessMotion.assets")
    assert all(row["verified"] for row in t["runs"]) and [q["op"]for q in t["runs"]]==["ui_save","ui_load"]*3
    rows=[measures(label,win)for win in windows(t)]
    fields=("low","motion_quality","sync_ui","runner","seat","probe","variant","pair_api","loops","level","case","hold_ms","seed")
    info={name:launch[name]for name in fields}
    info["display"]={k:t["config"]["body"][k] for k in ["fps_cap","gpu","rendering_method","vsync","window","viewport"]}
    pins={name:r.sha(folder/name)for name in ["timing.json","verdict.json","launch.json"]}
    p50={f:median(x["first_us"][f]for x in rows)for f in ("dispatch","draw","state","post")}
    return {"samples":rows,"p50_us":p50,"controls":info,"pins":pins,
            "failed":[[i+1,k]for i,x in enumerate(rows)for k,v in x["checks"].items() if not v]}


def main():
    ap=argparse.ArgumentParser()
    opts=ap.add_mutually_exclusive_group()
    opts.add_argument("--save",action="store_true")
    opts.add_argument("--dry",action="store_true")
    opts.add_argument("--check_harness",action="store_true")
    ns=ap.parse_args()
    overlays=packages()
    if ns.check_harness:
        old=r.read(r.I/"metrics/stream05-pair/timing.json")
        assert len(list(windows(old)))==3
        print("Pinned package deltas and event window decoder verified. No A/B result asserted.")
        return
    results={name:run(name)for name in PCK}
    assert results["r08"]["controls"]==results["r09"]["controls"]
    doc={"pck":PCK,"base":offline.BASE,"assets":EXT,"overlays":overlays,"cases":results,
         "notes":["Per-age video figures are process-wide, not exact allocation attribution.",
                  "Inclusive CPU times overlap. Calls are not added together.",
                  "Logical visibility and active nodes require independent image confirmation."]}
    raw=(json.dumps(doc,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode("utf8")
    if ns.save:
        with OUT.open("xb") as f:
            f.write(raw)
    if not ns.dry:
        assert raw==OUT.read_bytes()
    for name,one in results.items():
        print(name,one["p50_us"],one["failed"])
        for x in one["samples"]:
            print(x["first_us"]["draw"],x["begin_us"],x["switch_us"],x["publish_us"],
                  x["viewport_count"],x["final_ms"],x["committed_ms"],x["textures"].get("max_age_mean_delta_B"),x["decline_guards"])
    print("sha256",p.sha(raw))


if __name__=="__main__":
    main()
