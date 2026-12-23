"""Recompute one or more frozen batches and rank screens for manual inspection. Writes numeric results only."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse, hashlib, json, re
from frames import CAT,HELD,HERE,TMP,ident,evidence,sha
from signals import inspect,CIG

def compact(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"),sort_keys=True,allow_nan=False)
def serial(x):return (compact(x)+"\n").encode("utf-8")
def jsonl(rows):return b"".join(map(serial,rows))
def priority(z):
    if z["group"] in ("held","silent"):return (0 if z["critical"] else 5,0,z["id"],z["view"])
    s=set(z["flags"])
    group=(0 if z["critical"] else 1 if s&{"line_only","no_cavity","little_growth","added_bar","step"}
           else 2 if s&{"thin","reverse","color","two_edges","corners","art_check","tooth_dip","tail","external","cool_edge"} else 3 if s else 4)
    return (group,min(z["growth"],z["features"]["peak"]["depth"]),z["id"],z["view"])

def short(z):
    o={k:z.get(k) for k in ("id","actor","view","kind","shape","group","voice","flags","critical","changed10","growth",
         "active_px","core_px","gap_px","guard","outside","new_bar","split","displacement","edge80","ragged_y","novel","dip","tail","external","cool_edge","outer_edges","ink_depth","ink_cover")}
    o["depth"]=[z["features"][t]["depth"] for t in ("rest","weak","half","peak")] if "features" in z else []
    o["batch"]=z["batch"]
    return o

def by_group(rows,field):
    labels=defaultdict(list)
    for z in rows:labels[z[field] or "hidden"].append(z)
    return {k:dict(total=len(v),measure=sum("features" in z for z in v),
                  critical=sum(bool(z["critical"]) for z in v),hints=sum(bool(z["hints"]) for z in v),
                  flags=Counter(t for z in v for t in z["flags"]),
                  worst=[z["id"] for z in sorted(v,key=priority)[:5]]) for k,v in labels.items()}

def aggregate(rows):
    active=[z for z in rows if "features" in z]
    return dict(frames=len(rows),ids=len({z["id"] for z in rows}),sampled_states=sum(len(z["mouth"]) for z in rows),
                voiced=sum(bool(z["voice"]) for z in active),hidden=sum(not z["kind"] for z in rows),silent=sum(z["group"]=="silent" for z in rows),
                comparable=len(active),mute_pairs=sum(z["mute_exact"] is not None for z in rows),
                mute_different=sum(bool(z["mute_exact"]) for z in rows),critical=sum(bool(z["critical"]) for z in rows),
                hints=sum(bool(z["hints"]) and ("features" in z) for z in rows),
                unchanged=sum(not z["changed_exact"] for z in active),flags=Counter(t for z in rows for t in z["flags"]),
                minimum_peak=min((z["features"]["peak"]["depth"] for z in active),default=None),
                max_projection=max((z["projection_error"] for z in active),default=None),
                critical_ids=[z["id"] for z in rows if z["critical"]],
                kind=by_group(rows,"kind"),shape=by_group(rows,"shape"),actor=by_group(rows,"actor"),
                group=by_group(rows,"group"),view=by_group(rows,"view"))

def focus_lists(rows):
    live=[z for z in rows if "features" in z]
    def tops(key):return [short(z) for z in sorted(live,key=lambda z:(key(z),z["id"],z["view"]))[:20]]
    return dict(cool_edge=tops(lambda z:-(z.get("outer_edges") or {}).get("cool",0)),
                external=tops(lambda z:-max((abs(v["peak"]) for v in z.get("external",[])),default=0)),dip=tops(lambda z:-z["dip"] if z["kind"]=="teeth" else 0),shallow=tops(lambda z:z["features"]["peak"]["depth"]),growth=tops(lambda z:z["growth"]),
                weak=tops(lambda z:z["features"]["weak"]["depth"]-z["features"]["rest"]["depth"]),
                bright=tops(lambda z:-z["new_bar"]),contour=tops(lambda z:-z["displacement"]),
                guard=tops(lambda z:-z["guard"]-z["outside"]),abrupt=tops(lambda z:(-z["edge80"],-z["ragged_y"])),
                uncovered=tops(lambda z:z["active_px"]),art=tops(lambda z:-(z["alignment"] or {}).get("mean",0)))

def run(label,require_all=False):
    info,records=evidence(label)
    out=[]
    for raw,p,frames in records:
        z=inspect(raw,p,frames)
        if info.get("reference_only"):
            z["legacy_geometry_warnings"]=list(z["critical"])
            z.update(critical=[],flags=z["hints"])
        z.update(batch=raw.get("capture",label),profile_sha=hashlib.sha256(serial(p)).hexdigest() if p else None,
                 roi=raw["roi"],center=raw["center"],actual_center=raw.get("actual_center"),
                 rgb_sha={t:r["rgb_sha"] for t,r in raw["states"].items() if "rgb_sha" in r},
                 donor=p.get("donor") if p else None)
        out.append(z)
    assert out and len(set((z["id"],z["view"]) for z in out))==len(out)
    if info["format"]=="native_rgb8":assert len(out)==info["visibility"]["count"]
    if info["format"]=="native_rgb8":
        vis=info["visibility"]
        assert sorted(vis["mute_different"])==sorted(z["id"] for z in out if z["mute_exact"])
        assert sorted(vis["peak_equal"])==sorted(z["id"] for z in out if z["end_peak"]==0)
        if "rest_equal" in vis:
            assert sorted(vis["rest_equal"])==sorted(z["id"] for z in out if z["changed_exact"]==0)
    if require_all:
        assert info["format"]=="native_rgb8" and len(out)==len(CAT) and {ident(z["id"]) for z in out}==set(CAT)
        assert {ident(z["id"]) for z in out if z["group"]=="held"}==HELD
    return info,out

def materialize(info,out):
    summary=aggregate(out)
    files={"measures.jsonl":jsonl(out),
           "issues.jsonl":jsonl(short(z) for z in sorted(out,key=priority) if z["flags"] and z["flags"] not in (["hidden"],["no_track"])),
           "rank.json":serial(focus_lists(out)),"summary.json":serial(summary)}
    sources={p.name:sha(p) for p in [HERE/"frames.py",HERE/"signals.py",HERE/"periphery.py",HERE/"audit.py",HERE.parent/"profile/sources.py",CIG]}
    manifest={"inputs":info,"tools":sources,"outputs":{n:hashlib.sha256(b).hexdigest() for n,b in files.items()}}
    files["manifest.json"]=serial(manifest)
    return summary,files

def persist(dst,files,check=False):
    if check:
        for name,blob in files.items():
            assert (dst/name).read_bytes()==blob,("byte replay mismatch",dst,name)
        return
    dst.mkdir(parents=True,exist_ok=True)
    assert dst.resolve().is_relative_to(TMP.resolve())
    for name,blob in files.items():
        path=dst/name
        if path.exists():
            assert path.read_bytes()==blob,("preserving existing result, choose another --run",path)
        else:
            with path.open("xb") as f:f.write(blob)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch",nargs="+")
    cli.add_argument("--all",action="store_true",help="require 1667 unique panel rows in each batch")
    cli.add_argument("--check",action="store_true",help="compare recomputed bytes to a frozen output")
    cli.add_argument("--strict",action="store_true",help="exit nonzero on a control or boundary violation")
    cli.add_argument("--run",default="",help="optional non-overwriting draft subfolder")
    cli.add_argument("--stdout",action="store_true",help="no report files")
    args=cli.parse_args()
    assert not args.run or re.fullmatch("[a-zA-Z0-9_-]+",args.run)
    assert not (args.check and args.stdout)
    for label in args.batch:
        info,rows=run(label,args.all)
        stats,files=materialize(info,rows)
        if not args.stdout:persist(TMP/label/args.run,files,args.check)
        print(label,compact({k:v for k,v in stats.items() if k not in ("kind","shape","actor","group","view")}))
        print("manifest",hashlib.sha256(files["manifest.json"]).hexdigest())
        if args.strict and stats["critical"]:raise SystemExit("Recorded critical signals need investigation")
if __name__=="__main__":main()
