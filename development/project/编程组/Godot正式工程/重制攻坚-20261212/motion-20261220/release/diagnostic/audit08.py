"""Pure readback and in-memory negative cases against the immutable trial 08 package."""
from pathlib import Path
import json,sys
sys.dont_write_bytecode=True
import join08c as join
from prepare08c import ck,f,m,require,sync,a,validate_delta,real_ot
import publication

DELTA="ce018fa110ebfb05d1ed6aa8c096a777e2c7e90120b4d23b491f3b3ebabc14ce"
RAW="20ba6bc8f34294987f291fc57b6e70a42f79a160c421a2b8ec8135da3abe9ba5"
ID="combined08"
TOOLS04="d93d9b85fb521aaac17bb9854b87913e684d84d73ecbbc9cf4b338df4fa56e2d"


def run():
    import zipfile
    source=f.RUNS/"tools04.zip"
    require(f.digest(source)==TOOLS04,"tools04 changed")
    with zipfile.ZipFile(source) as z:
        root=Path(__file__).resolve().parent
        for name in z.namelist():
            if name.endswith(".py"):
                disk=(root.parent/"tools04"/name if "/" not in name else root.parent/name)
                require(disk.read_bytes()==z.read(name),"frozen tool changed: "+name)
    results={}
    def reject(case,call,text):
        try:
            call()
        except ValueError as err:
            require(str(err)==text,"unexpected rejection for "+case+": "+str(err))
            results[case]=str(err)
        else:
            raise ValueError("accepted "+case)
    current=json.loads(f.pinned(join.OUT/"delta.json",DELTA))
    require(current["pck"]==RAW and current["diagnostic"] is True and current["publishable"] is False,"trial")
    pack=m.pk.parse(f.pinned(join.OUT/f.PACK,RAW,shared=True))
    parts={k:pack[k] for k in current["overlay"]}
    previous=json.loads(f.pinned(sync.START/"delta.json",sync.PARENT))
    parent=sync.packet()
    _,base=m.snapshot()
    stage=parts[ck.STAGE]
    old=sorted(ck.legacy_identifiers(stage))
    require(old==current["legacy_descriptor_only"] and len(old)==5,"descriptor list")
    ck.same_links(parts,base,previous)
    real_ot(parent,parts)
    raw=json.loads(f.pinned(join.OUT/"proof/bindings.json",current["precursors"]["bindings"]))
    validate_delta(current["observed"],raw,parts,current["modules"])
    # Input variants are byte buffers only. No file or runtime has been edited.
    for index,value in enumerate(old):
        uri=b'"res://'+value.encode()+b'"'
        literal=b"load("+uri+b")"
        j=stage.index(uri)
        altered=uri[:-6]+(b"0" if uri[-6:-5]!=b"0" else b"1")+uri[-5:]
        alternate=b""
        for k in old:
            if k!=value:
                alternate=b'"res://'+k.encode()+b'"'
                break
        swapped=stage.replace(uri,b"@swap@").replace(alternate,uri).replace(b"@swap@",alternate)
        for title,item in [("move",swapped),("repeat",stage+b"\nconst AGAIN := "+uri+b"\n"),
                           ("replace",stage.replace(uri,altered)),("load",stage[:j]+literal+stage[j+len(uri):])]:
            require(stage!=item,"empty mutation")
            reject(str(index)+"/"+title,lambda:ck.legacy_identifiers(item),"wrong r06 stage")
        cross=parts|{ck.BRIDGE:parts[ck.BRIDGE]+b"\nfunc test():\n\treturn "+literal+b"\n"}
        reject(str(index)+"/foreign_load",lambda:ck.same_links(cross,base,previous),"unresolved reference: "+value)
    for line in (1207,1222):
        lines=parts[join.bind.HOST].splitlines(keepends=True)
        lines[line-1]=parent[join.bind.HOST].splitlines(keepends=True)[line-1]
        reject("old_argument_"+str(line),lambda:real_ot(parent,parts|{join.bind.HOST:b"".join(lines)}),
               "unexpected presentation change")
    reject("second_aya_caller",lambda:real_ot(parent,parts|{ck.STAGE:stage+b"\nMotion.aya06_context()\n"}),
           "unapproved Aya06 caller")
    reject("06_08_mix",lambda:join.bind.signed_set(previous,join.bind.ACTORS,
           "bridge:r08:"+raw["presentation"]["bridge_r08"]),"exact actors r06 + bridge r09 required")
    reject("wrong_transition_proof",lambda:validate_delta(current["observed"],raw|{"adapter":"0"*64},
           parts,current["modules"]),"wrong transition proof")
    wrong=raw|{"presentation":raw["presentation"]|{"change_lines":[1207]}}
    reject("stale_bridge",lambda:validate_delta(current["observed"],wrong,parts,current["modules"]),
           "wrong presentation proof")
    reject("audit",lambda:a.audit(ID,DELTA,sources=False),"identity")
    reject("publication",lambda:publication.release_spec(ID,DELTA,RAW),"release identity")
    reject("production_pack",lambda:m.compose(b"",{}, {m.MARKER:pack[m.MARKER]}),"diagnostic boundary")
    return {"delta":DELTA,"pck":RAW,"tools04":TOOLS04,
            "accepted":["legacy metadata constants","full link check","live OT calls","changed transition bindings"],
            "rejected":results}


if __name__=="__main__":
    result=run()
    print(f.canonical(result).decode("utf8"),end="")
