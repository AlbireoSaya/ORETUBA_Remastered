"""Cold first use and same-phase pixel comparisons on approved AI_07, current view only."""
import argparse
import hashlib
import json
from pathlib import Path
import programs
import profile_event as clock
from profile_event import base, combined, isolate, event, track, sha, exact, need

HERE = Path(__file__).resolve().parent
LAB = HERE / "lab.gdpart"
LOCK = {
    HERE/"programs.py":"02d58ab0eea18bbc0be75284381dc55d0bf99a1f2e2244d384b43d3b21e49a98",
    HERE/"profile_event.py":"a642877fecdbde2c5002f99fa4a603ceafa125e4c8b904be21fe2c9ebf38b767",
    LAB:"1e31132f08848253e4ee8e0c6096453951637bcee299bed8feb8cd32627bd7b5"
}


def source(styles):
    content = clock.source()
    content = clock.replace(content, b'\t_trail_end()\n', b'\t_trail_end()\n\tif not check(finished and await _lab_measure(),"sampled"):return\n')
    table = list(programs.point_tables(styles["full"]))
    need(len(table)==20 and max(programs.point_tables(styles["full"]).values()) == 136,"new lookup bounds")
    body = programs.host_class()
    body += "const _LAB_TABLES:="+json.dumps(table)+"\n"
    body += "const _LAB_VARIANTS:="+json.dumps(list(styles))+"\n"
    body += "func _lab_program(key:String)->String:\n\tmatch key:\n"
    for key, string in styles.items():
        parts = [json.dumps(string[i:i+1024], ensure_ascii=False) for i in range(0,len(string),1024)]
        body += '\t\t"'+key+'":return "".join([\n\t\t\t'+',\n\t\t\t'.join(parts)+'\n\t\t])\n'
    body += '\treturn ""\n'
    return content + b'\n' + body.encode("utf8") + b'\n' + LAB.read_bytes()


def details(result):
    summary = {}
    for name, row in result["lab"].items():
        samples = row["samples"]
        need(len(samples)==(2 if name=="plain" else 5),name)
        first=samples[0]
        summary[name] = {
            "generate_ms":(row["source"]-row["start"])/1000,
            "instantiate_ms":(row["installed"]-row["source"])/1000,
            "bind_ms":(row["bound"]-row["installed"])/1000,
            "draw_ms":[round((p["post"]-p["pre"])/1000,3) for p in samples],
            "first_ms":(first["post"]-row["start"])/1000,
            "distinct":len({p["sha"] for p in samples}),
            "equal":[p["equal"] for p in samples],
            "delta":[p.get("delta") for p in samples if not p["equal"]]
        }
    need(summary["full"]["distinct"]==5,"empty or static reference")
    return summary


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("--scheduled",metavar="GENERATED_SHA256")
    args=cli.parse_args()
    args.version,args.sha,args.mode="combined01",clock.PCK,"live"
    checks=clock.authorize()
    need(all(sha(exact(path))==digest for path,digest in LOCK.items()),"lab inputs")
    checks["paper"]=programs.provenance()
    checks["lab"]={p.name:sha(exact(p)) for p in (*LOCK,Path(__file__).resolve())}
    styles=programs.variants()
    checks["variants"]={k:hashlib.sha256(v.encode("utf8")).hexdigest() for k,v in styles.items()}
    content=source(styles)
    combined.parse_gd(content)
    stamp=hashlib.sha256(content).hexdigest()
    checks.update(generated=stamp,trial="cold",cohorts=programs.catalog()[1])
    base.candidate(args.version,args.sha,args.mode)
    print("AUDIT",stamp,checks["lab"],checks["cohorts"])
    if not args.scheduled:
        return
    need(args.label.startswith("lab") and args.scheduled==stamp,"wrong trial")
    def seed(job,env):
        event.seed(job,env,"event01")
        env["EVENT_LATENCY"]="cold"
    job,result=isolate.launch(args,"event",content,checks,seed,timeout=160)
    summary=event.inspect(job,result)
    summary.update(audio=track.summarize(result),lab=details(result),
                   scope="Unpublished R50 controls. Only approved OT AI_07 at the original raster.")
    isolate.close(job,summary)
    print("LAB",{k:[r["first_ms"],sum(r["equal"])] for k,r in summary["lab"].items()})


if __name__=="__main__":
    main()
