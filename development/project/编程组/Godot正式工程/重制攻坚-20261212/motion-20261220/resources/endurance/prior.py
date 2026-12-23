"""Re-read fixed private-seat measurements. No seeds, pictures, or user data are opened."""
from pathlib import Path
import argparse, hashlib, json, math, re

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/"Galgame.md").exists())
I=ROOT/"临时/Wingless-FullMotion-20261219/formal"
OUT=I/"resources/endurance"

def need(cond,msg):
    if not cond: raise ValueError(str(msg))

def sha(path):
    with path.open("rb") as fp: return hashlib.file_digest(fp,"sha256").hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def pct(a,p):
    return sorted(a)[max(0,math.ceil(len(a)*p)-1)] if a else None

def jitters(ms):
    return dict(n=len(ms),p50_ms=pct(ms,.5),p95_ms=pct(ms,.95),p99_ms=pct(ms,.99),max_ms=max(ms,default=None),
                over_50ms=sum(x>50 for x in ms),over_100ms=sum(x>100 for x in ms))

def tick_summary(rows):
    ix={k:i for i,k in enumerate(rows["fields"])}
    return {k:max(r[ix[k]] for r in rows["samples"]) for k in ["peak_rss_B","private_B"]}

def collect(rel):
    need(re.fullmatch(r"(metrics/[a-z0-9-]+-pair|interface-tests/[a-z0-9_-]+/[a-z0-9_-]+|regression/[a-z0-9_-]+/event)",rel),rel)
    folder=I/rel
    need(folder.resolve(strict=True)==folder,folder)
    hashlist={}
    def fetch(name):
        p=folder/(name+".json")
        need(p.resolve(strict=True)==p,p)
        hashlist[p.name]=sha(p)
        return read(p)
    launch=fetch("launch")
    seat=fetch("seat")
    terminal=seat["terminal"]
    need(terminal["desktop_mode"]=="private" and terminal["cleanup_ok"] and terminal["desktop_closed"] and
         not terminal["timed_out"] and terminal["returncode"]==0 and not seat["faults"] and seat["samples"],rel)
    report={"source":rel,"sha256":hashlist,"pid":terminal["pid"],"duration_s":seat["samples"][-1][0],
            "process":tick_summary(seat),"thread_samples":None}
    if rel.startswith("metrics/"):
        d=fetch("timing")
        need(d["ok"] and d["pid"]==terminal["pid"] and fetch("verdict")["ok"] and d["case"]=="pair",rel)
        samples=d["samples"]
        posts=[(b[0]-a[0])/1000 for a,b in zip(d['frames'],d['frames'][1:]) if a[1]==b[1] and a[1] in ("pair","pair_voice","manual","load","save","returned_title","pair_idle")]
        def band(key):
            a=[s[key] for s in samples if key in s]
            return [min(a),max(a),a[-1]] if a else None
        motion=[s.get("motion",{}).get("cache_bytes") for s in samples]
        report.update(pack=launch["sha256"],quality=launch.get("motion_quality"),loops=launch["loops"],
            window=d["config"]["body"]["window"],viewport=d["config"]["body"]["viewport"],
            phases=sorted(set(f[1] for f in d["frames"])),actor_counts=sorted({r["actors"] for r in d["lines"]}),
            sampled_frames=jitters(posts),device_samples=len(samples),nodes=band("nodes"),texture_bytes=band("textures_B"),
            picture_held=band("pic_held"),peak_cache_sample=max((a for a in motion if a is not None),default=None),
            loaded_938=sum(r["at"]=="s01_02a.sob/line-938" for r in d["lines"]),
            loaded_942=sum(r["at"]=="s01_02a.sob/line-942" for r in d["lines"]))
    elif rel.startswith("interface-tests/"):
        r=fetch("result")
        need(r["ok"] and r["complete"] and not r["leaks"],rel)
        report.update(pack=launch["pck"],snapshots=len(r["states"]),draws=r["frames"],states=[])
        for item in r["states"]:
            res=item.get("resources",{})
            report["states"].append([item.get("tag"),item.get("painting"),res.get("decoded"),
                                     res.get("bytes"),res.get("pending"),res.get("worker_count")])
    else:
        d=fetch("result")
        proof=fetch("verified")
        need(d["ok"] and d["all_ages"] and launch["pin"]==proof["run"] and
             all(proof["evidence"].get(k)==v for k,v in hashlist.items() if k!="verified.json"),rel)
        report.update(pack=d["pin"],states=[[c["policy"].get("scope"),c["policy"].get("cache_bytes"),
            c["policy"].get("active"),c["resources"].get("worker_count")] for c in d["cards"]])
    return report

def emit(path,obj):
    need(path.parent.resolve(strict=True)==path.parent and path.parent.is_relative_to(OUT),path)
    with path.open("x",encoding="utf-8",newline="\n") as f:
        json.dump(obj,f,ensure_ascii=False,sort_keys=True,indent=1)
        f.write("\n")

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("tag")
    cli.add_argument("source",nargs="+")
    args=cli.parse_args()
    need(re.fullmatch(r"[a-z0-9_-]{2,32}",args.tag),"tag")
    result=[collect(s) for s in args.source]
    target=OUT/("prior-"+args.tag+".json")
    receipt={"collector":sha(Path(__file__)),"records":result}
    if not target.exists(): emit(target,receipt)
    need(read(target)==receipt,"changed")
    for r in result:
        print(r["source"],r["pack"][:10],r["duration_s"],r.get("nodes"),r.get("peak_cache_sample"),r.get("states",[])[:1])
    print(sha(target))
