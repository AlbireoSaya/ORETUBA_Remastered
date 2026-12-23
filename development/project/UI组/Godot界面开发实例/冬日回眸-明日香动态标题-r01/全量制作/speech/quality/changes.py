"""Find exactly which measured IDs require a new visual check between two frozen numerical sweeps."""
import argparse,re,json
from collections import Counter
from frames import HERE,TMP,load,sha
from audit import serial,jsonl,persist,short

def read(folder):
    doc=load(folder/"manifest.json")
    assert doc["inputs"]["format"]=="native_rgb8"
    assert all(sha(folder/k)==v for k,v in doc["outputs"].items())
    rows=[json.loads(r) for r in (folder/"measures.jsonl").read_text("utf-8-sig").splitlines()]
    assert rows and all(len(z["rgb_sha"])==7 for z in rows)
    ids={x["id"]:x for x in rows}
    assert len(rows)==len(ids)
    return doc,ids

def compare(old,new,run):
    before,aa=read(TMP/old/run);after,bb=read(TMP/new/run)
    assert before["tools"]==after["tools"],"Use the same signal version to measure both sweeps"
    common=set(aa)&set(bb)
    result=[]
    for uid in sorted(common):
        a=aa[uid];b=bb[uid]
        assert a["actor"]==b["actor"] and a["group"]==b["group"]
        space=a["roi"]!=b["roi"] or a["center"]!=b["center"] or a["scale"]!=b["scale"]
        inputs=a["profile_sha"]!=b["profile_sha"]
        phases=[t for t in a["rgb_sha"] if a["rgb_sha"][t]!=b["rgb_sha"][t]]
        if not phases and not inputs and not space:continue
        changed={"id":uid,"profile_changed":inputs,"space_changed":space,"changed":phases,
                 "before":short(a),"after":short(b),"removed":sorted(set(a["flags"])-set(b["flags"])),
                 "added":sorted(set(b["flags"])-set(a["flags"]))}
        result.append(changed)
    stats=dict(old=old,new=new,manifests=[sha(TMP/x/run/"manifest.json") for x in (old,new)],same_ids=len(common),
               only_old=sorted(set(aa)-common),only_new=sorted(set(bb)-common),
               profile_changed=sum(z["profile_changed"] for z in result),
               space_changed=sum(z["space_changed"] for z in result),
               different=sum(bool(z["changed"]) for z in result),
               per_phase=Counter(t for z in result for t in z["changed"]),
               cleared=Counter(f for z in result for f in z["removed"]),
               opened=Counter(f for z in result for f in z["added"]),
               tools=sha(HERE/"changes.py"))
    return result,stats

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("old");cli.add_argument("new");cli.add_argument("--run",default="");cli.add_argument("--check",action="store_true")
    a=cli.parse_args()
    assert all(re.fullmatch(r"[A-Za-z0-9_-]+(?:\+[A-Za-z0-9_-]+)*",x) for x in (a.old,a.new))
    assert re.fullmatch("[A-Za-z0-9_-]*",a.run)
    changes,stats=compare(a.old,a.new,a.run)
    out=TMP/a.new/a.run/("vs_"+a.old)
    persist(out,{"changes.jsonl":jsonl(changes),"summary.json":serial(stats)},a.check)
    print({k:v if not k.startswith("only_") else len(v) for k,v in stats.items() if k not in ("manifests","tools")})
