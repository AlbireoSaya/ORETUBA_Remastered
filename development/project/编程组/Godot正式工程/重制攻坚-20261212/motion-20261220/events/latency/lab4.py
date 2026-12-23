"""Isolated 2x2 first-use cost. No event texture attached to the shader benchmark."""
from pathlib import Path
import argparse
import hashlib
import json

import profile_event as clock
import survey
from profile_event import exact, sha, need, combined, isolate, base, event, track

HERE=Path(__file__).resolve().parent
PIN={
    HERE/"survey.py":"3222f9ee06c10369c452206d506adc955a25d26b097ba105fb33eb3659dc1e78",
    HERE/"blank.gdpart":"defcb7278aefbcc122ea78023c675824b7aea243f6f06f1985f254e6ace10b3f",
    HERE/"profile_event.py":"a642877fecdbde2c5002f99fa4a603ceafa125e4c8b904be21fe2c9ebf38b767",
}


def embed(styles, prefix):
    output="const _"+prefix.upper()+"_LIST:="+json.dumps(list(styles))+"\n"
    output+="func _"+prefix+"_program(key:String)->String:\n\tmatch key:\n"
    for key,source in styles.items():
        parts=[json.dumps(source[i:i+1024],ensure_ascii=False) for i in range(0,len(source),1024)]
        output+='\t\t"'+key+'":return "".join([\n\t\t\t'+',\n\t\t\t'.join(parts)+'\n\t\t])\n'
    return (output+'\treturn ""\n').encode("utf8")


def source(programs):
    data=clock.replace(clock.source(),b'\t_trail_begin()',b'\tif not check(await _blank_measure(),"blanks"):return\n\t_trail_begin()')
    return data+b"\n"+embed(programs,"blank")+b"\n"+(HERE/"blank.gdpart").read_bytes()


def audit():
    checks=clock.authorize()
    checks["r56"]=survey.pinned()
    need(all(sha(exact(p))==pin for p,pin in PIN.items()),"survey input drift")
    checks["sealed"]={p.name:pin for p,pin in PIN.items()}
    stats=survey.stats()
    checks["cohorts"]=stats
    return checks


def run():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("--scheduled",metavar="SHA")
    args=cli.parse_args()
    args.version,args.sha,args.mode="combined01",clock.PCK,"live"
    checks=audit()
    programs=survey.blank_programs()
    content=source(programs)
    combined.parse_gd(content)
    pin=hashlib.sha256(content).hexdigest()
    checks.update(variants={k:hashlib.sha256(v.encode("utf8")).hexdigest() for k,v in programs.items()},
                  generated=pin,runner=sha(exact(Path(__file__).resolve())),trial="blank")
    base.candidate(args.version,args.sha,args.mode)
    print("AUDIT",pin,checks["runner"],checks["cohorts"]["active"])
    if not args.scheduled:
        return
    need(args.scheduled==pin and args.label.startswith("lab"),"wrong trial")
    def seed(job,env):
        event.seed(job,env,"event01")
        env["EVENT_LATENCY"]="cold"
    job,result=isolate.launch(args,"event",content,checks,seed,timeout=170)
    summary=event.inspect(job,result)
    seq=result["blanks"]
    need([row["variant"] for row in seq]==list(programs)*2 and all(row["start"]<=row["canvas"]<=row["post"] for row in seq),
         "missing canvas callback")
    ms={k:[round((r["post"]-r["pre"])/1000,3) for r in seq if r["variant"]==k] for k in programs}
    primary=[k for k in programs if k not in ("minimal","reference")]
    summary.update(blank_ms=ms,aggregate_ms=[sum(ms[k][n] for k in primary) for n in [0,1]],
                   scope="Untextured 2x2 viewport. First draw and retained programs. No picture approval.")
    isolate.close(job,summary)
    print("BLANK",ms,summary["aggregate_ms"])


if __name__=="__main__":
    run()
