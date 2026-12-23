"""Audit the reversible, eye-only correction against the frozen base and same-frame artwork."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from collections import Counter
from copy import deepcopy
from portrait_basis import OUT,HERE,tiny,digest,write
from final_rims import HOLD_GLASSES,GLASSES_DELTA,glasses_rim

PREVIOUS="4461d32b8b5fc37a83a6913d9051aa1434e6d4011ce5c9af8e5ad6a541208a30"
OLD_LIDS="f484dab3d89199a68074288eda003227c0a9ab15eadf3a464e3c69dc0685f957"
NEW_LIDS="52f6dd4645d838beb427387271500384f98b53372755c6c09fb916e6033309e2"
REBOUND={"hiy05l","hiy_e08s","hiy_e10s","extra_hiy_021_v642","extra_hiy_023_v69","extra_hiy_023_v271"}


def verify(save=False,prior=None):
    path=OUT/"index.json"
    current=json.loads(path.read_bytes())
    original=deepcopy(current)
    assert digest(path)==GLASSES_DELTA["candidate"]
    for item in original["portraits"]:
        glasses_rim(item,reverse=True)
    assert hashlib.sha256((tiny(original)+"\n").encode("utf8")).hexdigest()==GLASSES_DELTA["base"]
    restored=[]
    for item in original["portraits"]:
        if item["variant"] not in HOLD_GLASSES:continue
        f=item["facial"]
        assert f.pop("eye_guard")=="glasses_alignment" and f["occlusion"]=="glasses"
        assert len(f["eyes"])==2 and item["character_id"]=="hiy"
        for e in f["eyes"]:
            assert not e["blink"] and not e["gaze"] and e["condition"]=="open"
            e["blink"]=True
        restored.append(item["id"])
    # Restore only the two blink bits and remove the annotation. The byte
    # comparison also protects poses, mouth overrides, aliases and JSON order.
    assert len(restored)==len(HOLD_GLASSES)==16
    assert hashlib.sha256((tiny(original)+"\n").encode("utf8")).hexdigest()==PREVIOUS
    source={r["id"]:r for r in current["portraits"]}
    subset=[q for q in source.values() if q["facial"].get("occlusion")=="glasses"]
    assert len(subset)==113
    assert not any(e["gaze"] for r in subset for e in r["facial"]["eyes"])
    pairfile=OUT.parent/"faces/lids.json"
    assert digest(pairfile)==NEW_LIDS
    pairs=json.loads(pairfile.read_bytes())
    assert len(pairs)==958
    if prior:
        blob=prior.read_bytes()
        if blob[:2]==b"\x1f\x8b":blob=gzip.decompress(blob)
        assert hashlib.sha256(blob).hexdigest()==OLD_LIDS
        old=json.loads(blob)
        assert set(old)-set(pairs)==set(restored) and set(pairs)<=set(old)
        assert {source[k]["variant"] for k in pairs if old[k]!=pairs[k]}==REBOUND
    results=[]
    for name,r in source.items():
        if r["character_id"]!="hiy" or r["facial"].get("occlusion")!="glasses":continue
        eyes=r["facial"]["eyes"]
        active=bool(eyes) and all(e["blink"] for e in eyes)
        if not active and name not in restored:continue
        assert active==(name in pairs)
        if active:
            target=pairs[name][0]
            other=source[target]
            assert other["character_id"]=="hiy" and other["eligible"]
            assert other["facial"].get("occlusion")=="glasses"
            assert len(other["facial"]["eyes"])==2
            assert all(e["closed"] and e["condition"]=="closed" for e in other["facial"]["eyes"])
            state="rebound" if r["variant"] in REBOUND else "retained"
        else:
            target=""
            state="hold_blush" if r["camera"]=="标准" else "hold_zoom"
        results.append(dict(id=name,decision=state,donor=target,gaze=False))
    counts=Counter(r["decision"] for r in results)
    assert counts=={"rebound":6,"retained":19,"hold_zoom":14,"hold_blush":2}
    assert {r["id"] for r in results if r["decision"]=="hold_blush"}=={"portrait:hiy_e24s","portrait:extra_hiy_023_v154"}
    payload=dict(previous=PREVIOUS,profile=digest(path),previous_lids=OLD_LIDS,lids=NEW_LIDS,
                 glasses_profiles=len(subset),moving_iris=0,summary=counts,items=results)
    f=HERE/"glasses.json"
    body=json.dumps(payload,ensure_ascii=False,indent=2)+"\n"
    if save:write(f,body)
    assert f.read_bytes()==body.encode("utf8")
    print("glasses",len(results),tiny(counts),"previous profiles recovered",PREVIOUS)
    print("glasses.json",digest(f))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--prior-lids",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    verify(args.save,args.prior_lids)
