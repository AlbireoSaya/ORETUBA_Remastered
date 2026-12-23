"""Validate and publish one data-only index. No texture or scene output."""
import argparse
import itertools
from produce import *
from extra_basis import ALL_EXTRA, CANDIDATES, PRELUDE
from pathlib import Path
from final_rims import adjust

def load_rows():
    return [r for f in ("main.json","extra.json") for r in json.loads((TEMP/f).read_bytes())]

def mouths(rows,filename):
    marks=json.loads(filename.read_bytes())
    mapped={r["id"]:r for r in rows}
    for key,m in marks.items():
        r=mapped[key]
        f=r["facial"]
        assert not f.get("mouth"),("not an unmarked lip",key)
        assert m["speak"] and m["visible"] and 0<=m["opening"]<=1 and abs(m["tilt"])<=1.57
        assert len(m["rect"])==4 and m["shape"] in {"smile","surprised","neutral"}
        assert 0<=m.get("jaw",1)<=1
        f.update(mouth=m,mouth_evidence="manual_override")
        if "·" in r["face"]:
            r["face"]=r["face"].split("·")[0]+"·"+("张口" if m["opening"]>.53 else "微张" if m["opening"]>.14 else "微笑" if m["shape"]=="smile" else "合口")

def guard_eyes(rows):
    for r in rows:
        eyes=r["facial"]["eyes"]
        # A failed measurement must not turn a two-eyed face into a winking one.
        if len(eyes)==2 and all(e["visible"] and not e["closed"] for e in eyes) and eyes[0]["blink"]!=eyes[1]["blink"]:
            for e in eyes:e.update(blink=False,gaze=False)
            r["facial"]["eye_guard"]="asymmetric_trace"

def check_pairs(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r["character_id"],r["outfit"],r["pose_id"],r["camera"]].append(r)
    def relative(b):
        return (np.array([b["head"],b["neck"]])-b["pivot"])*b["scale"]
    checks=0
    worst=(0,"","")
    for variants in groups.values():
        for a,b in itertools.combinations(variants,2):
            checks+=1
            err=float(np.linalg.norm(relative(a["body"])-relative(b["body"]),axis=1).max())
            worst=max(worst,(err,a["id"],b["id"]))
    assert worst[0]<=3.5,worst
    return dict(groups=len(groups),pairs=checks,max_delta_px=round(worst[0],4),worst_pair=list(worst[1:]))

def verify(rows):
    assert digest(STUDY/"证据/明日香直切/冻结清单.sha256")==CUT
    expected={**META,**ALL_EXTRA}
    assert len(rows)==len(expected)==len({r["id"] for r in rows})
    assert {r["id"] for r in rows}=={r["id"] for r in expected.values()}
    assert {r["variant"] for r in rows}.isdisjoint(HELD)
    for r in rows:
        m=expected[r["variant"]]
        assert m["eligible"] and m["id"]==r["id"] and m["size"]==r["body"]["size"]
        assert (m["character_id"],m["source"],m["asset_key"])==(r["character_id"],r["source"],r["asset_key"])
        b=r["body"]
        if abs(b["pivot"][1]-b["size"][1])<=.21:b["pivot"][1]=b["size"][1]
        if b.get("cropped_top"):
            assert r["camera"] in ("近景","特写") and b["pivot"][1]*b["scale"]>=1099.7
        qa(r)
    return check_pairs(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--publish",action="store_true")
    args=p.parse_args()
    rows=load_rows()
    path=HERE.parent/"mouth_extra"/"overrides.json"
    mouths(rows,path)
    for r in rows:adjust(r)
    guard_eyes(rows)
    pairs=verify(rows)
    report=summarize(rows)
    report.update(main=len(META),additional=len(ALL_EXTRA),source=Counter(r["source"] for r in rows),
                  mouth_file=path.name,mouth_sha256=digest(path),pairs=pairs,
                  cropped_top=sum(bool(r["body"].get("cropped_top")) for r in rows))
    print(tiny(report))
    data=tiny(dict(version=1,portraits=rows))+"\n"
    candidate_hash=hashlib.sha256(data.encode("utf8")).hexdigest()
    print("Candidate",candidate_hash)
    if args.publish:
        OUT.mkdir(exist_ok=True,parents=True)
        selection=(TEMP/"selection.jsonl").read_text("utf8")
        assert {v["id"] for v in read_rows(TEMP/"selection.jsonl")}=={v["id"] for v in ALL_EXTRA.values()}
        write(HERE/"selection.jsonl",selection)
        write(OUT/"index.json",data)
        report["index_sha256"]=digest(OUT/"index.json")
        write(TEMP/"verified.json",json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        print(report["index_sha256"])

if __name__=="__main__":main()
