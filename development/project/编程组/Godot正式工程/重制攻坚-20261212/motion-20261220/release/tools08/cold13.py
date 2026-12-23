"""Isolated r13 restore regression. Replace only the three signed bridge members of 06."""
from pathlib import Path
import argparse,json,re,sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from context08 import (HERE08,f,m,require,TRIAL11,STORE,BRFILES,Q06,D06,LABEL06,DOC06,P06,B10,
                       cold07,policy,pair07,read_parent,HOST)
require(f.digest(HERE08/"context08.py")=="06d617536a2e29748c5f5570b40809ff3b3ba69fe8d3e0c2cb4bc2aa1662137f",
        "wrong parent rules")
LABEL="coldbridge03"
TRIAL12="e86e83908b8dc1ecad9caa68cb6ef293703b33471a158df83716579889ca3f25"
STAGING=f.F/"bridge/staging/r13"
SOURCE="F/bridge/staging/r13/project"


def request(files,pin):
    require(re.fullmatch("[a-f0-9]{64}",pin) and pin not in {TRIAL11,TRIAL12},"owner signature")
    require(set(files)==BRFILES,"must patch only the bridge")
    patch={}
    for key,data in sorted(files.items()):
        old=DOC06["overlay"][key]
        digest=f.sha(data)
        require(old["owner"]=="bridge" and old["sha256"]!=digest and data and b"\0" not in data,key)
        require(not re.search(r"(?i)(?:\b[a-z]:[\\/]|file:///)",data.decode("utf-8-sig")),"absolute reference")
        policy.guard_member("bridge",key,data)
        patch[key]={"before":old["sha256"],"sha256":digest,"bytes":len(data)}
    return {"label":LABEL,"parent":LABEL06,"parent_pck":P06,"parent_delta":D06,"qualification":Q06,
            "qa_patch":patch,"source":SOURCE,"diagnostic":True,"publishable":False,
            "owner_seal_sha256":pin,"first_trial_sha256":TRIAL11,"previous_trial_sha256":TRIAL12,"adapter_sha256":f.digest(Path(__file__))}


def verify_owner(req,files,raw):
    require(f.sha(raw)==req["owner_seal_sha256"],"owner evidence changed")
    doc=json.loads(raw)
    require(doc["module"]=="bridge" and doc["version"]=="r13" and doc["production"] is False and
            doc["format"]=="wingless-isolated-overlay/1" and doc["parent_pck"]==P06 and
            doc["parent_seal"]==B10.split(":")[-1] and doc["r11"]==TRIAL11 and doc["r12"]==TRIAL12,"owner baseline")
    require(set(doc["files"])==BRFILES,"unexpected files")
    parent=read_parent()[1]
    base={HOST:f.plain(f.BASE/"project"/HOST).read_bytes()}
    changes=pair07.boundary(parent|files,base,parent)
    for key,row in req["qa_patch"].items():
        declared=doc["files"][key]
        changed,added=changes[key]
        require(all(declared[col]==value for col,value in row.items()),"digest/size mismatch "+key)
        require(sorted(declared["functions"])==sorted(changed+added),"unexpected function scope "+key)
    return changes


def replay(req,files,pin,receipt):
    require(request(files,f.sha(receipt))==req and f.sha(f.canonical(req))==pin,"request not authorized")
    verify_owner(req,files,receipt)
    raw,delta=cold07.assemble(req,files,pin)
    # Preserve owner evidence only in the external delta, never add another PCK member.
    meta=json.loads(delta)
    meta["owner_seal_utf8"]=receipt.decode("utf-8")
    return raw,f.canonical(meta)


def main():
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    sub=cli.add_subparsers(dest="action",required=True)
    for action in ("plan","build","check"):
        op=sub.add_parser(action,allow_abbrev=False)
        if action!="check":
            op.add_argument("--seal",required=True)
        if action!="plan":
            op.add_argument("--sha256",required=True)
    args=cli.parse_args()
    dest=STORE/LABEL
    if args.action=="check":
        delta=f.pinned(dest/"delta.json",args.sha256)
        meta=json.loads(delta)
        raw=f.pinned(dest/f.PACK,meta["pck"],shared=True)
        pack=m.pk.parse(raw)
        files={key:pack[key] for key in BRFILES}
        req=request(files,meta["owner_seal_sha256"])
        require(replay(req,files,meta["request_sha256"],meta["owner_seal_utf8"].encode("utf-8"))==(raw,delta),
                "signed replay differs")
    else:
        require(not dest.exists(),"immutable test")
        receipt=f.pinned(STAGING/"seal.json",args.seal)
        files={key:f.plain(STAGING/"project"/key,single=True).read_bytes() for key in BRFILES}
        req=request(files,args.seal)
        if args.action=="plan":
            verify_owner(req,files,receipt)
            print(f.canonical(req).decode(),f.sha(f.canonical(req)))
            return
        raw,delta=replay(req,files,args.sha256,receipt)
        dest.mkdir()
        f.emit(dest/f.PACK,raw)
        f.emit(dest/"delta.json",delta)
    require({p.name for p in dest.iterdir()}=={f.PACK,"delta.json"},"unexpected artifacts")
    require(f.digest(dest/f.PACK)==f.sha(raw) and f.digest(dest/"delta.json")==f.sha(delta),"drift")
    print(LABEL,"delta",f.sha(delta),"pck",f.sha(raw),"marker",json.loads(delta)["qa_marker_sha256"])


if __name__=="__main__":
    main()
