"""Static, non-authorizing audit of raw-source eligibility under settings02."""
from functools import lru_cache
import json
import re
import sys
from pathlib import Path
from policy03 import f,m,a,OUT,CANDIDATES,AUTHORITY,EXPERIMENTS,require

EVIDENCE="45ccffe6746a2bd875a1b1bb35545b1d1a14a7e4213d5abce41548cd380ae25d"
RECEIPT="6ff380f694558f65395fbe367cabad9e1a6066a69ce5e6ed0649c7c0437db54d"
REGISTRY="e0339d45ce0aae9aa65b6dc336e5fdea5047b47a2d27df631a14db3cef94bdc6"
SHELL="prelude_full_flow_shell.gd"
RECOVERY="formal/prelude_bookmark_stage_recovery.gd"
AUDIO="formal/prelude_audio_admitted_catalog.gd"
OLD_COMMAND="formal/ot_approx_program.gd"
HELPERS={"validator_chains.py":"4f2f137258eb14dfe1f194ae699c33ff8b091c0acf028cf12f9797ca000e602f",
         "diagnose.py":"cf9f8a61a122f5a4e1b23d2f35476cfb78f2562c51268bb721fad068bc665a52"}


@lru_cache(maxsize=1)
def previous():
    # This is a pure reader of the module owner's previously audited chain arrays.
    folder=f.F/"performance"
    for k,d in HELPERS.items():
        require(f.digest(folder/k)==d,"performance reader changed: "+k)
    sys.path.insert(0,str(folder))
    try:
        import validator_chains as vc
        import diagnose
        require(Path(vc.__file__).parent==Path(diagnose.__file__).parent==folder,"reader import")
    finally:
        sys.path.pop(0)
    proof=json.loads(f.pinned(f.I/"performance/chains01.json",RECEIPT))
    checked=vc.audit({})
    require(checked.keys()==proof.keys() and len(checked)==4,"validator count")
    for path,c in checked.items():
        require(c=={**proof[path],"experiments":{}},"validator drift: "+path)
    return checked


def verify_ordered(pack,chains):
    out={}
    for path,chain in chains.items():
        require(f.sha(pack[path])==chain["validator"],"validator modified: "+path)
        sequence=[]
        for k in chain["code"]:
            require(k in pack and k+"c" not in pack and k+".remap" not in pack and
                    k+".import" not in pack, "absent or remapped: "+k)
            sequence.append(f.sha(pack[k]))
        actual=f.sha("\n".join(sequence).encode("ascii"))
        require(actual==chain["expected_raw"],"raw fast path lost: "+path)
        out[path]={"count":len(sequence),"sha256":actual}
    return out


def registry_details(base):
    root=f.GAME/"prelude-source"
    p=root/"resource-review/full-flow-shell-next/registry.json"
    require(f.digest(p)==REGISTRY and REGISTRY.encode() in base[SHELL],"registry drift")
    raw=json.loads(p.read_bytes())
    require(len(raw["scenes"])==55 and len(raw["adapter_groups"])==10,"registry slots")
    allow=json.loads(re.search(rb'(?m)^const IMAGE_ADAPTER_SHA := (\{.*\})',base[SHELL])[1])
    out={}
    for key,g in raw["adapter_groups"].items():
        leaf=Path(g["file"]).name
        child="candidate_stage_"+key+".gd"
        require(CANDIDATES.get(child)==leaf and leaf not in out,key)
        require(f.digest(root/f.relative(g["file"]))==g["sha256"],"external adapter drift: "+key)
        parent_hash=f.sha(base[leaf])
        require(parent_hash in (g["sha256"],allow.get(leaf)),"unrecognized baseline: "+key)
        require(base[child].splitlines()[0]==('extends "res://'+leaf+'"').encode(),child)
        out[leaf]={"child":child,"external":g["file"],"registered":g["sha256"],
                   "existing_exception":allow.get(leaf),"original":parent_hash}
    require(len(allow)==2 and all(allow[k]==out[k]["original"] for k in allow),"adapter exceptions")
    for k in (SHELL,RECOVERY):
        require(b'OS.has_feature("template")' in base[k] and b".can_instantiate()" in base[k]
                and b"IMAGE_ADAPTER_SHA.get(" in base[k],"template split")
    return out


def assert_prelude(pack,base):
    for key in [SHELL,RECOVERY,*CANDIDATES.values()]:
        require(pack[key]==base[key] and key+"c" not in pack and key+".remap" not in pack,key)
    for k in CANDIDATES:
        require(pack[k].startswith(base[k]) and k+"c" not in pack and k+".remap" not in pack,k)


def literal_targets(base):
    # Reverse index every SHA-256 literal matching an exact settings02 member.
    reverse={}
    for k,blob in base.items():
        reverse.setdefault(f.sha(blob),set()).add(k)
    result={}
    for k,blob in base.items():
        hits=set()
        for value in re.findall(rb"(?i)(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])",blob):
            hits.update(reverse.get(value.decode().lower(),()))
        if hits:
            result[k]=sorted(hits)
    return result


def scan_raw_readers(base):
    result={}
    for k,payload in base.items():
        if not k.endswith(".gd"):
            continue
        hits={}
        for i,line in enumerate(payload.splitlines(),1):
            for kind,needle in [("source_code",b".source_code"),("remap",b'".remap"'),
                                ("source_identity",b".get_script().resource_path"),
                                ("raw_script_sha",b'FileAccess.get_sha256(resource)')]:
                if needle in line:
                    hits.setdefault(kind,[]).append(i)
        if hits:
            result[k]=hits
    return result


def fixed_tables(base,chains):
    direct=literal_targets(base)
    entries={key for targets in direct.values() for key in targets}
    anchors=set(direct)|entries|set(chains)|{SHELL,RECOVERY,AUDIO}
    anchors.update(k for c in chains.values() for k in c["code"])
    # These four hashes form the catalog's serialized proof. They are not a runtime
    # FileAccess comparison of each loaded script.
    table=re.search(rb"(?s)const VALIDATORS := (\{.*?\})",base[AUDIO])[1]
    proof={"formal/"+k.decode():v.decode() for k,v in
           re.findall(rb'"([^"]+\.gd)": "([a-f0-9]{64})"',table)}
    require(len(proof)==4,"audio proof")
    anchors.update(proof)
    raw=scan_raw_readers(base)
    require({k for k,v in raw.items() if "source_code" in v}==set(chains),"other source readers")
    return {"direct":direct,"audio_proof":{k:{"recorded":v,"pck":f.sha(base[k]),"equal":f.sha(base[k])==v}
                                      for k,v in proof.items()},
            "raw_readers":raw,"protected":sorted(anchors|set(CANDIDATES.values()))}


def guard_pack(pack,base):
    require("project.binary" in pack and base.keys()<=pack.keys() and
            m.MARKER not in pack and not any(k.startswith("__diagnostic__/") for k in pack),"package boundary")
    chains=previous()
    report=verify_ordered(pack,chains)
    fixed=fixed_tables(base,chains)
    for key in fixed["protected"]:
        require(base[key]==pack[key],"pinned input: "+key)
    assert_prelude(pack,base)
    registry_details(base)
    return report


def read_case_deltas():
    return json.loads(f.pinned(OUT/"evidence01.json",EVIDENCE))


def matrix():
    src,base=m.snapshot()
    index=f.index()
    require(f.digest(f.GAME/f.PACK)==f.PIN and len(base)==len(index) and
            all(f.sha(blob)==index[k]["sha256"] for k,blob in base.items()),"settings02 changed")
    cases=read_case_deltas()
    chains=previous()
    ordered=verify_ordered(base,chains)
    fixed=fixed_tables(base,chains)
    prelude=registry_details(base)
    current=set(AUTHORITY)
    require(not current.intersection(fixed["protected"]),"authorized path overlaps protected input")
    all_paths=current | {k for c in cases.values() for k in c["changes"]} | set(fixed["protected"])
    all_paths.update(CANDIDATES)
    keys={}
    for key in sorted(all_paths):
        keys[key]={
            "before":index.get(key,{}).get("sha256"),"production_owner":AUTHORITY.get(key),
            "measured_only":key in EXPERIMENTS,"protected":key in fixed["protected"],
            "chains":[k for k,v in chains.items() if key in v["code"]],
            "literal_in":[k for k,v in fixed["direct"].items() if key in v],
            "prelude_parent":CANDIDATES.get(key),
            "prelude_child":prelude.get(key,{}).get("child"),
            "cases":[n for n,c in cases.items() if key in c["changes"]]}
    summary={}
    for case,row in cases.items():
        changes=row["changes"]
        altered={k for k,v in changes.items() if index.get(k,{}).get("sha256")!=v}
        affected={}
        for k,c in chains.items():
            full=f.sha("\n".join(changes.get(leaf,index[leaf]["sha256"]) for leaf in c["code"]).encode("ascii"))
            if full!=c["expected_raw"]:
                affected[k]={"actual":full,"changed":sorted(altered.intersection(c["code"]))}
        summary[case]={
            "altered":len(altered),"changed_baseline":sorted(altered & index.keys()),"ordered_misses":affected,
            "non_template_parent_misses":sorted(k for k in altered & prelude.keys()
                if changes[k] not in (prelude[k]["registered"],prelude[k]["existing_exception"])),
            "blocked_production_paths":sorted(altered & set(fixed["protected"]))}
    require(not summary["combined01"]["ordered_misses"] and
            len(summary["combined01"]["non_template_parent_misses"])==10,"combined01 expectation")
    require(len(summary["performance/experiment02"]["ordered_misses"])==2 and
            summary["performance/experiment02"]["blocked_production_paths"]==[OLD_COMMAND],"experiment02")
    return {"schema":"wingless-offline-qualification/1","base":f.PIN,"index":f.INDEX,
            "receipt":RECEIPT,"registry":REGISTRY,"cases_input":EVIDENCE,
            "members":len(base),"scripts":sum(k.endswith(".gd") for k in base),
            "authority_count":len(current),"chains":chains,"recomputed":ordered,"fixed":fixed,
            "registry_details":prelude,"matrix":keys,"summary":summary}


def matrix_cli(args):
    result=matrix()
    raw=f.canonical(result)
    if args.record:
        f.emit(OUT/(f.version(args.record)+".json"),raw)
    print(f.sha(raw),"cases",len(result["summary"]),"paths",len(result["matrix"]))
    for n,v in result["summary"].items():
        if v["ordered_misses"] or v["non_template_parent_misses"]:
            print(n,"ordered misses",len(v["ordered_misses"]),
                  "non-template adapter mismatches",len(v["non_template_parent_misses"]))
