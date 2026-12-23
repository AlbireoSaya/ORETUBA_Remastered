"""Bind the already verified mix07 guard to the new combined08 stage and bridge."""
from pathlib import Path
import argparse, hashlib, json, re, sys
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
import report as r

BASE=r.HERE.parent
OLD=r.TMP/"settled-r01.json"
OUT=r.TMP/"settled-r02-dependencies.json"
SEAL="c23c1defb90d38eae15775660d418a9003c2dbbe03a9f46bf1fec47f27f35613"
SLOT="formal/presentation_stage.gd"
BRIDGE="motion/bridge.gd"
PRESENT="formal/presentation.gd"
CODE="formal/ot_approx_transition_adapter.gd"
SIGNED={
    ("actors","r04"):"4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667",
    ("actors","r06"):"4edeb95ca69d8fcbaf49c8a1e3e59fb57b7f3e8cd9b16432d4bdb3da1c1a6803",
    ("bridge","r07"):"ff00346e56561c854fb51b4f2bdc6175fe4baf8b5d07f501471d65940acc1978",
    ("bridge","r08"):"933f4ef419065e6b93185a5c70aa073f4d3b7ebd5793036b6a9570c461744af4",
    ("bridge","r09"):"0205fe70711809d47dba6f9a0190b2769cd53025e57b901e6873f0efe4d9c7ca"}
def version(name,tag):
    p=BASE/name/"seals"/(tag+".json")
    seal=r.sha(p)
    if (name,tag) in SIGNED:
        assert seal==SIGNED[name,tag]
    return seal,{k:v["sha256"] for k,v in r.read(p)["files"].items()}

def path(name,tag,key,expected):
    base=BASE/name
    candidates=[base/"project"/key,base/"archive"/tag/"project"/key,
        base/"history"/tag/"project"/key,r.I/name/(tag+"dev")/"project"/key]
    if name=="actors" and tag=="r04":
        candidates.insert(1,base/"history/r05/project"/key)
    for f in candidates:
        if f.is_file() and r.sha(f)==expected:
            return f
    raise ValueError((name,tag,key,expected))

def functions(script):
    # Omit comments and whitespace lines but compare every executable line.
    parts={}
    current="<module>"
    for raw in script.splitlines():
        stripped=raw.strip()
        if not stripped or stripped.startswith("#"): continue
        symbol=re.match(r"^(?:static )?func (\w+)\(",raw)
        if symbol:
            current=symbol.group(1)
        elif not raw.startswith((" ","\t")):
            current="<module>"
        parts.setdefault(current,[]).append(raw.rstrip())
    return {name:hashlib.sha256("\n".join(body).encode("utf8")).hexdigest() for name,body in parts.items()}

def audit(name,prev,next_,key,script,callers):
    seal,old=version(name,prev)
    newseal,new=version(name,next_)
    assert old[key]==r.read(OLD)["dependencies"][key]
    before=functions(path(name,prev,key,old[key]).read_text("utf8"))
    after=functions(path(name,next_,key,new[key]).read_text("utf8"))
    calls=sorted(set(re.findall(r"\b"+callers+r"\.(\w+)\(",script)) & set(before))
    same={sym:before[sym] for sym in calls if before[sym]==after[sym]}
    assert calls and len(calls)==len(same)
    removed=sorted(before.keys()-after.keys())
    changed=sorted(k for k in before.keys() & after.keys() if before[k]!=after[k])
    added=sorted(after.keys()-before.keys())
    modified_files=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
    assert not removed
    assert all(new[f]==v for f,v in r.read(OLD)["dependencies"].items() if f in old and f!=key)
    if name=="actors":
        assert {"_remaining_motion","_update_sprite_clip","_scaled_rect","_texture_node"}<=set(calls)
        assert all(old[k]==new[k] for k in ("formal/chapter01_visual.gd","motion/actors/pages.gd","motion/actors/poses.gd"))
    if name=="bridge":
        assert calls==["cut_context","stock_context"]
    return dict(previous=prev,previous_seal=seal,previous_sha=old[key],version=next_,seal=newseal,sha=new[key],
                unchanged_direct_calls=same,modified_files=modified_files,added=added,changed=changed,deleted=removed)

def stage_source():
    eighth,old=version("bridge","r08")
    ninth,new=version("bridge","r09")
    assert new.keys()-old.keys()=={PRESENT} and all(new[f]==v for f,v in old.items())
    baseline=r.I/"base/project"/PRESENT
    assert r.sha(baseline)=="c082a3cd96a1b671698d277a8485bae85bde80bb6f9a5f0852838af9b69f8ce5"
    before=baseline.read_bytes().splitlines(keepends=True)
    after=path("bridge","r09",PRESENT,new[PRESENT]).read_bytes()
    for pos,asset in [(1207,"asset"),(1222,"{}")]:
        original=('_stage.apply(command, args, '+asset+', _catalog, action.get("wait") == "complete")').encode()
        amended=original[:-1]+b', ("OT" if location.get("source") is String and location.source == "OT" else ""))'
        assert before[pos-1].count(original)==1
        before[pos-1]=before[pos-1].replace(original,amended)
    assert b"".join(before)==after
    def lines(name,tag,key,fn):
        body=path(name,tag,key,version(name,tag)[1][key]).read_text("utf8")
        start=body.index("func "+fn+"(")
        return [v for v in body[start:].split("\nfunc ",1)[0].split("\nstatic func ",1)[0].splitlines()
                if v.strip() and not v.strip().startswith("#")]
    stock=lines("bridge","r07",BRIDGE,"_stock_context")
    wrapper=lines("bridge","r09",BRIDGE,"_stock_context")
    common=lines("bridge","r09",BRIDGE,"_page_context")
    assert wrapper==[stock[0],"\treturn _page_context(cut, stage)"]
    assert "runtime: Variant = null" in common[0]
    i=common.index("\tif runtime != null:")
    assert common[i+1:i+3]==["\t\tif not cut or not _aya06_page(state, ref, runtime, site, render):","\t\t\treturn {}"]
    assert stock[1:]==common[1:i]+[common[i+3].replace("elif cut","if cut")]+common[i+4:]
    restore=lines("actors","r06",SLOT,"restore")
    assert restore.pop(1)=="\tvalue = _verified_legacy_alias(value,source_reference)"
    assert restore==lines("actors","r04",SLOT,"restore")
    alias=lines("actors","r06",SLOT,"_verified_legacy_alias")
    assert 'reference.get("source") != "OT"' in alias[1] and 'reference.get("scene") != "s02_13b.sob"' in alias[1]
    assert any('approx.transition.get("active") != {}' in s for s in alias)
    assert "\tvar clean := value.duplicate(true)" in alias
    apply=lines("actors","r06",SLOT,"apply")
    native=lines("actors","r04",SLOT,"apply")
    assert apply[0]==native[0].replace("wait_for_end: bool)",'wait_for_end: bool, source: String = "")')
    assert apply[1].startswith('\tif source == "OT" and command in [')
    assert apply[3:7]==['\t\tvar index: Variant = args.get("slot")',
        '\t\tif index is float and index >= 0.0 and index <= 5.0 and index == floorf(index):',
        '\t\t\targs = args.duplicate()','\t\t\targs["slot"] = int(index)']
    assert apply[7:]==native[1:]
    return dict(bridge_r08=eighth,bridge_r09=ninth,unchanged_from_r08=old,base_sha=r.sha(baseline),sha=new[PRESENT],
        change_lines=[1207,1222],forward="Exact string OT from location only. All other sources pass the empty string.",
        stage="apply copies only integral floating OT slot values in 0..5. restore checks a fixed obsolete layer and rejects active transitions.",
        context="For the stock OT path the default null runtime bypasses the Aya branch. Remaining statements match r07.")

def run():
    assert r.sha(OLD)=="8fed8d340dc9b70b6f4d7240440a399062a7367def22f3c420adf164ebe947c8"
    candidate=BASE/"performance/archive/mix07"
    assert r.sha(candidate/"seals/mix07.json")==SEAL
    code=DIR/"project"/CODE
    assert r.sha(code)==r.read(OLD)["adapter"]==r.sha(candidate/"project"/CODE)
    script=code.read_text("utf8")
    pair={SLOT:audit("actors","r04","r06",SLOT,script,"stage"),BRIDGE:audit("bridge","r07","r09",BRIDGE,script,"MotionBridge")}
    print({k:(v["added"],v["changed"],list(v["unchanged_direct_calls"])) for k,v in pair.items()})
    return dict(adapter=r.sha(code),performance=SEAL,inherits=r.sha(OLD),delta=pair,presentation=stage_source(),
                scope="Direct call and binding compatibility only. No engine, scene or performance claims.")

def archived_inputs():
    # Old signatures stay authoritative even if another writer has moved
    # the exact pinned source to history or archive. No copy is needed.
    assert r.sha(OLD)=="8fed8d340dc9b70b6f4d7240440a399062a7367def22f3c420adf164ebe947c8"
    sys.path.insert(0,str(DIR))
    import verify
    def find(name,member):
        ver,wanted=verify.old.SEALS[name]
        seal,files=version(name,ver)
        assert seal==wanted and files[member]==r.read(OLD)["dependencies"][member]
        pinned=path(name,ver,member,files[member])
        verify.old.hashes[member]=files[member]
        return pinned
    return verify,find

if __name__=="__main__":
    opt=argparse.ArgumentParser()
    options=opt.add_mutually_exclusive_group()
    options.add_argument("--save",action="store_true")
    options.add_argument("--check-archive",action="store_true")
    options.add_argument("--replay-old",action="store_true")
    args=opt.parse_args()
    if args.check_archive or args.replay_old:
        verify,find=archived_inputs()
        if args.check_archive:
            for key in r.read(OLD)["dependencies"]:
                owner="bridge" if key==BRIDGE else "identity" if key.startswith("motion/identity/") else "actors"
                find(owner,key)
            print("All",len(verify.old.hashes),"r01 source pins available.")
        else:
            verify.old.fixed=find
            verify.main(False)
        raise SystemExit(0)
    raw=(json.dumps(run(),ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode("utf8")
    if args.save:
        with OUT.open("xb") as f: f.write(raw)
    if OUT.is_file():
        assert OUT.read_bytes()==raw
        print(OUT.name,r.sha(OUT))
