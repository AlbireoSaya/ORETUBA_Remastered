"""Official projections only. No launch by default. One operator-controlled private seat."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from collections import Counter
import statistics
import inventory as inv
import lab4
import programs
import profile_event as clock
from profile_event import base, combined, isolate, need, read, sha, exact

HERE=inv.HERE
LOCK={HERE/"inventory.py":"9a5e9ebb053fda35f99dd75b60f722e76e2b1327606526e81048e40a5906d843",
      HERE/"probe.gdpart":"8d281ba2f5728080c019a746a9e2ad455dd66fb9f9bc28f5058ef414b04e389f",
      clock.REG/"isolate.py":"a341a65b869fec2ca3d7fc3e2f7517521b841ac1b8f164250369f8493661ea44",
      clock.REG/"combined.py":"712e476bc0df1a2bda8c8215b09faf52bff8a9488a7eecfab889e827d2d4b1fe"}
PLAN="46fb7919ef90979a8ccf584e134403c8eb293339fcfbd0371fc8e82fa77da340"
INPUT="5a99136aa442c057d980edab637e65373564e69c106cc689ba9563dcf80c901a"
PHASES=[(0.,0.),(1.08,.15),(1.16,.28),(1.18,.47),(1.20,.64),(1.23,1.)]


def pack(obj):
    return json.dumps(obj,separators=(",",":"),ensure_ascii=False,allow_nan=False)


def source():
    base.WORK=isolate.WORK=exact(clock.WORK,base.I)
    need(all(sha(exact(p))==v for p,v in LOCK.items()),"binding")
    checks=isolate.configure()
    plans=inv.plan()
    rows=inv.runtime(plans)
    need(inv.token(plans)==PLAN and inv.token(rows)==INPUT and rows[0]["access"]["domain"]=="story","dispatch")
    original=inv.special63.R63
    src,shader,_,_=inv.build.validate(original)
    raw=inv.build.once(shader.read_text("utf8"),'#include "res://routes/eyes/skin.gdshaderinc"',programs.SKIN.read_text("utf8"))
    lut=programs.point_tables(raw)
    shaders={"full":raw}|{n:v for n,v in inv.special.shaders(raw).items() if n in {r["variant"] for r in rows}}
    need(len(lut)==21 and list(lut)[-1]=="cg_lower_brush" and len(shaders)==4,"R63 shape")
    signatures={k:inv.build.digest(v) for k,v in shaders.items()}
    ready=read(inv.RAW/"index.json")["items"]
    cards={r["id"]:ready[r["id"]] for r in rows}
    cfg=inv.survey.controls(src)
    selected={m["sha256"]:cfg[m["sha256"]] for m in cards.values()}
    safe=inv.build.compose.access_safe(src.read_text("utf8"))
    safe=safe[safe.index("const COLS :="):]
    need(not any(x in safe for x in ["FileAccess","ApprovedMedia","LASH_PAIR","load(","preload("]),"external read")
    paper="var Motion:Shader\nconst FINISH:="+pack(selected)+"\n"+safe
    code=("class ProjectedPaper extends Node2D:\n"+"\n".join("\t"+line if line else "" for line in paper.splitlines())+"\n").encode("utf8")
    deps={p.relative_to(base.DATA).as_posix():pin for p,pin in inv.measure.PIN.items() if p.is_relative_to(base.DATA)}
    data={"_PAIR_KEYS":rows,"_PAIR_NAMES":list(lut),"_PAIR_LENGTHS":list(lut.values()),"_PAIR_H":signatures,
          "_PAIR_DEPS":deps,"_CARD_COUNT":len(cards)}
    constants="".join("const "+k+":="+pack(v)+"\n" for k,v in data.items()).encode("utf8")
    template=inv.special.TEMPLATE.read_bytes()
    functions=template[template.index(b"func _pair_lookup("):template.index(b"func _pair_one(")]
    observer=isolate.merged(HERE/"probe.gdpart","projected","_projection_test",
                            [("/formal/regression/","/formal/events/latency/")])
    body=b"\n".join([observer,constants,code,lab4.embed({"selected":pack(cards)},"cards"),
                      lab4.embed(shaders,"pair"),functions])
    prefix=observer[observer.index(b"func _projection_gate"):]
    need(not any(t in body for t in [b"original_site_admitted",b"original_gate_accepted",b"ApprovedMedia",
         b"LASH_PAIR",b"save_png(",b"save_jpg(",b"store_buffer(",b"store_var(",b"request_age_mode("])
         and not any(t in prefix for t in [b".store_",b".save(",b".set_meta(",b".entitled("]),"unsafe operation")
    need(all(p["sha"].encode("ascii") not in body for p in plans if p["decision"]=="held"),"excluded content present")
    combined.parse_gd(body)
    checks.update(plan=PLAN,selected=INPUT,observer=hashlib.sha256(body).hexdigest(),runner=sha(exact(Path(__file__).resolve())),
        trial=list(original),programs=signatures,permissions=deps,inputs={str(p.name):pin for p,pin in LOCK.items()})
    need(json.loads(pack(checks))==checks,"receipt field types")
    return body,rows,checks


def inspect(result,rows,checks):
    need(result["ok"] and not result["errors"] and result["all_ages"] and result["profile"]=="cleared"
        and result["pin"]==base.BASE_SHA and result["mode"]=="base" and result["case"]=="projected"
        and result["checks"] and all(result["checks"].values()),"identity")
    flags=result["checks"]
    need(all(k in flags for k in ("missing-gallery-identity","different-version","different-origin","closed",
        "original-title","original-access","home","complete-draws")),"access tests")
    data=result["projected"]
    need(data["renderer"]=="gl_compatibility" and data["adapter"]=="AMD Radeon RX 5600 XT" and
         data["source"]==checks["permissions"] and data["programs"]==checks["programs"] and
         data["pairs"]==96 and len(data["cases"])==len(rows),"projection receipt")
    first={}
    later={k:[] for k in data["programs"]}
    failed=[]
    proven=[]
    seen=set()
    for plan,r in zip(rows,data["cases"],strict=True):
        k=plan["variant"]
        need(all(plan[n]==r[n] for n in ("n","id","sha","size","rect","eyes","variant")) and
             r["domain"]==plan["access"]["domain"] and r["formal"]==plan["access"]["formal"] and
             r["shader"]==checks["programs"][k],"geometry or dispatch")
        raster=set()
        for (instant,closed),p in zip(PHASES,r["samples"],strict=True):
            need(abs(p["t"]-instant)<.000001 and abs(p["close"]-closed)<.000001 and
                 all(re.fullmatch("[a-f0-9]{64}",p[name]) for name in ("original","derived")) and
                 p["equal"]==(p["original"]==p["derived"]),"wrong phase or raw bytes")
            raster.add(p["original"])
            if not p["equal"]:
                failed.append([plan["n"],p["close"]])
            for which,name in [("full","original_us"),(k,"derived_us")]:
                need(p[name]>0,"missing first draw")
                if which not in first:first[which]=p[name]
                else:later[which].append(p[name])
        need(len(raster)==len(PHASES),"static source")
        if all(t["equal"] for t in r["samples"]):
            proven.append(plan["n"])
        seen.add((plan["id"],plan["sha"]))
    need(len(seen)==len(rows) and failed==data["different"],"results")
    return dict(proven=proven,unequal=failed,pairs=96,counts=dict(Counter(r["variant"] for r in rows)),first_us=first,
        median_repeat_us={k:statistics.median(v) for k,v in later.items()},
        scope="16 separately approved original samples at native raster size and official crop. No route timing or unlock change.")


def replay(label,body,rows,checks):
    folder=exact(clock.WORK/label,clock.WORK)
    job=exact(folder/"projected",folder)
    sealed=read(exact(folder/"complete.json",folder))
    need(sealed["case"]=="projected" and sha(exact(folder/"run.json",folder))==sealed["run"] and
         sha(exact(job/"verified.json",job))==sealed["verified"],"run seal")
    run=read(folder/"run.json")
    paper=read(job/"verified.json")
    need(run["probe"]==checks["observer"]==sha(exact(folder/"probe.gd",folder)) and
         run["checks"]==checks and paper["run"]==sealed["run"] and
         run["version"]=="settings02" and run["pck"]==base.BASE_SHA and run["mode"]=="base","live inputs")
    need(set(paper["evidence"])=={"inputs.json","seed.json","launch.json","result.json","game.log","seat.json"}
         and all(sha(exact(job/k,job))==v for k,v in paper["evidence"].items()),"evidence")
    base.terminal_ok(read(job/"seat.json"))
    result=inspect(read(job/"result.json"),rows,checks)
    need(result==paper["summary"],"summary")
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--scheduled",metavar="OBSERVER_SHA")
    mode.add_argument("--replay",action="store_true")
    args=cli.parse_args()
    need(re.fullmatch("projected[0-9]{2}",args.label),"label")
    args.version,args.sha,args.mode="settings02",base.BASE_SHA,"base"
    body,rows,checks=source()
    print("AUDIT",checks["runner"],checks["observer"],args.sha)
    if args.scheduled:
        need(args.scheduled==checks["observer"],"signed observer")
        job,result=isolate.launch(args,"projected",body,checks,timeout=150)
        isolate.close(job,inspect(result,rows,checks))
    if args.replay or args.scheduled:
        print("EVIDENCE",replay(args.label,body,rows,checks))


if __name__=="__main__":
    main()
