"""Approved OT AI_07 only. Independent R56 full/optimized frames, no image output."""
from pathlib import Path
import argparse
import hashlib
import json
import re

import lab
import lab4
import programs
import survey
import profile_event as clock
from profile_event import base, exact, sha, need, combined, isolate, event, track

HERE=Path(__file__).resolve().parent
LOCK={
    HERE/"lab.py":"95ce76a8377e4808203e2a4d4f9b0b226b8918ff53a6d2f71123160803e2e16c",
    HERE/"lab.gdpart":"1e31132f08848253e4ee8e0c6096453951637bcee299bed8feb8cd32627bd7b5",
    HERE/"lab4.py":"66a85fa44412b552694d1e0f4d37863cb60dafde325e0e7e7938de5a7b6c2e95",
}
POINTS=17


def render_class():
    control=survey.controls()[event.IMAGE]
    source=survey.CAL.read_text("utf8")
    original=(programs.FORMAL/"surface.gd").read_text("utf8")
    source=source[source.index("const COLS :="):]
    source=source[:source.index("const ApprovedMedia")]+original[original.index("func _lash_reference"):original.index("func bind_art")]+source[source.index("func bind_art"):]
    need(not any(term in source for term in ("ApprovedMedia","LASH_PAIR","load(","FileAccess")),"no external lookup")
    for name in programs.point_tables(survey.source()):
        pattern=re.compile(r'\t_mat\.set_shader_parameter\(&"'+name+r'",(\w+)\)')
        need(len(pattern.findall(source))==1,"binder drift: "+name)
        source=pattern.sub(lambda m:m[0]+'\n\tupload["'+name+'"]='+m[1],source)
    vars="var Motion:Shader\nvar upload:Dictionary={}\nconst FINISH:="+json.dumps({event.IMAGE:control},separators=(",",":"))+"\n"
    return "class LatencyPaper extends Node2D:\n"+"\n".join("\t"+line if line else "" for line in (vars+source).splitlines())+"\n"


def cases():
    raw=survey.source()
    compact=survey.typical(raw)
    return {"full":raw,"base_lut":survey.optimized(compact),"taps_lut":survey.optimized(compact,True),
            "pen_lut":survey.optimized(compact,False,True),"pen_taps_lut":survey.optimized(compact,True,True),
            "wide_pen_taps_lut":survey.blank_programs()["custom"]}


def source(styles):
    template=clock.source()
    template=clock.replace(template,b'\t_trail_end()\n',b'\t_trail_end()\n\tif not check(finished and await _lab_measure(),"sampled"):return\n')
    body=render_class()
    names=list(programs.point_tables(styles["full"]))
    need(len(names)==21 and names[-1]=="cg_lower_brush","R56 uniform order")
    body+="const _LAB_TABLES:="+json.dumps(names)+"\n"
    program=lab4.embed(styles,"lab").replace(b"const _LAB_LIST:=",b"const _LAB_VARIANTS:=")
    hooks=(HERE/"lab.gdpart").read_bytes()
    marker=b'\t\tif key.ends_with("_lut") and not _lab_lookup(paper):return false'
    before=b'\t\tif key.contains("pen"):\n\t\t\tvar pen:=_lab_pressure_table(paper.upload.cg_edge_ink)\n'
    before+=b'\t\t\tif pen.size()!=72:return false\n\t\t\tpaper.upload.cg_edge_ink=pen\n'
    before+=b'\t\tif key.contains("taps"):_lab_taps(paper)\n'
    hooks=clock.replace(hooks,marker,before+marker)
    marker=b'\tvar refs:Dictionary={}'
    extra=b'\tfor n in 12:\n\t\tposes.append(Vector2(1.04+.02*n,[.02,.09,.15,.21,.37,.57,.81,.95,.84,.62,.31,.03][n]))\n'
    hooks=clock.replace(hooks,marker,extra+marker)
    return b'\n'.join([template,body.encode("utf8"),program,hooks,(HERE/"taps.gdpart").read_bytes(),
                       (survey.PEN/"pressure.gdpart").read_bytes()])


def report(result):
    info={}
    for key,row in result["lab"].items():
        samples=row["samples"]
        need(len(samples)==POINTS and [x["n"] for x in samples]==list(range(POINTS)),key)
        info[key]={"startup_ms":(samples[0]["post"]-row["start"])/1000,
            "first_draw_ms":(samples[0]["post"]-samples[0]["pre"])/1000,
            "first_five":[x["sha"] for x in samples[:5]],
            "different":[x["n"] for x in samples if not x["equal"]],
            "distinct":len({x["sha"] for x in samples})}
    need(info["full"]["distinct"]==POINTS,"static baseline")
    return info


def run():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("--scheduled",metavar="SHA")
    args=cli.parse_args()
    args.version,args.sha,args.mode="combined01",clock.PCK,"live"
    checks=lab4.audit()
    need(all(sha(exact(p))==pin for p,pin in LOCK.items()),"lab input drift")
    programs_to_check=cases()
    content=source(programs_to_check)
    combined.parse_gd(content)
    signature=hashlib.sha256(content).hexdigest()
    checks.update(extra={p.name:pin for p,pin in LOCK.items()},
        generated=signature,runner=sha(exact(Path(__file__).resolve())),trial="R56-current-OT",
        variants={k:hashlib.sha256(v.encode("utf8")).hexdigest() for k,v in programs_to_check.items()})
    base.candidate(args.version,args.sha,args.mode)
    print("AUDIT",signature,checks["runner"],checks["cohorts"]["active"])
    if not args.scheduled:
        return
    need(args.scheduled==signature and args.label.startswith("lab"),"wrong trial")
    def seed(job,env):
        event.seed(job,env,"event01")
        env["EVENT_LATENCY"]="cold"
    job,result=isolate.launch(args,"event",content,checks,seed,timeout=180)
    summary=event.inspect(job,result)
    summary.update(lab=report(result),scope="R56, AI_07 only, 17 full-raster comparisons per implementation.")
    isolate.close(job,summary)
    print("FRAMES",{name:[row["startup_ms"],row["different"]] for name,row in summary["lab"].items()})


if __name__=="__main__":
    run()
