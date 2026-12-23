"""Mutually exclusive one-off tests. No build without an exact approved request fingerprint."""
from pathlib import Path
import argparse,json,re,sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from context07 import (f,m,a,require,DOC06,BRFILES,SHADER,STORE,P06,D06,Q06,LABEL06,
                       read_parent,route04,legacy,policy,old,BRIDGE,STAGE,ADAPTER,RULE06,actors05)

DOMAIN={"coldshader01":frozenset([SHADER]),"coldbridge01":frozenset(BRFILES)}
SIDES=RULE06["sidecars"]
HERE=Path(__file__).resolve().parent
require(f.digest(HERE/"context07.py")=="d57a213524b0060325d53d0cfd076e6dcf08f9b30afdadf5f455bed2bb2a5463",
        "unapproved parent rules")


def request(label,source,files):
    permitted=DOMAIN[label]
    require(set(files)==permitted,"wrong keys for this isolated test")
    if label=="coldshader01":
        require(re.fullmatch(r"I/actors/[a-z0-9_-]{1,40}/project",source),"not an isolated actor project")
    else:
        require(source=="F/bridge/staging/r11/project","not the isolated bridge project")
    rows={}
    for k,data in sorted(files.items()):
        original=DOC06["overlay"][k]
        pin=f.sha(data)
        require(original["sha256"]!=pin and data and b"\0" not in data,"unchanged or empty input "+k)
        text=data.decode("utf-8-sig")
        require(not re.search(r"(?i)(?:\b[a-z]:[\\/]|file:///)",text),"absolute reference")
        policy.guard_member(original["owner"],k,data)
        rows[k]={"before":original["sha256"],"sha256":pin,"bytes":len(data)}
    return {"label":label,"parent":LABEL06,"parent_pck":P06,"parent_delta":D06,"qualification":Q06,
            "qa_patch":rows,"source":source,"diagnostic":True,"publishable":False}


def files_for(label,source):
    scope,leaf=source.split("/",1)
    root=(f.I if scope=="I" else f.F)/f.relative(leaf)
    require((label=="coldshader01" and re.fullmatch(r"I/actors/[a-z0-9_-]{1,40}/project",source))
            or (label=="coldbridge01" and source=="F/bridge/staging/r11/project"),"unapproved staged source")
    return {k:f.plain(root/k,single=True).read_bytes() for k in DOMAIN[label]}


def assemble(req,files,pin):
    require(pin==f.sha(f.canonical(req)),"unapproved request")
    src,parent=read_parent()
    _,base=m.snapshot()
    merged=parent|files
    patch=req["qa_patch"]
    overlay={k:(row if k not in patch else {**row,"sha256":patch[k]["sha256"],"bytes":patch[k]["bytes"]})
             for k,row in DOC06["overlay"].items()}
    raw_parts={k:merged[k] for k in overlay}
    with route04.extension():
        legacy.exact_members(base,merged,overlay)
        require(legacy.guard_pack(merged,base)==RULE06["fast"],"fast path changed")
        route04.bridge_api(merged)
    actors05.direct_calls(raw_parts,RULE06["functions"])
    old.link_checks(raw_parts,base)
    a.validate_links(raw_parts,merged.keys())
    marker=f.canonical(req)
    raw,refs=m.compose(src,parent,files|{m.MARKER:marker},testing=True)
    packed=m.pk.parse(raw)
    require({k for k,b in packed.items() if parent.get(k)!=b}==set(patch)|{m.MARKER},"unexpected patch")
    require(merged.keys()==parent.keys() and packed.keys()==parent.keys()|{m.MARKER},"unknown member")
    meta={**req,"format":"wingless-motion-combined-diagnostic/1","base":f.PIN,
          "pck":f.sha(raw),"bytes":len(raw),"controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},
          "sidecars":SIDES,"modules":DOC06["modules"],"modules_scope":"parent only","overlay":overlay,
          "qa_marker_sha256":f.sha(marker),"request_sha256":pin,"members":len(packed),"refs":refs,
          "tool_sha256":f.digest(Path(__file__)),"diagnostic_marker":m.MARKER}
    for name,side in SIDES.items():
        require(f.facts(f.ROOT/side["source"])=={"sha256":side["sha256"],"bytes":side["bytes"]},name)
    return raw,f.canonical(meta)


def main():
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    sub=cli.add_subparsers(dest="action",required=True)
    for action in ("plan","build","check"):
        op=sub.add_parser(action,allow_abbrev=False)
        op.add_argument("label",choices=sorted(DOMAIN))
        if action!="check":
            op.add_argument("source")
        if action!="plan":
            op.add_argument("--sha256",required=True)
    args=cli.parse_args()
    dest=STORE/args.label
    if args.action=="check":
        delta=f.pinned(dest/"delta.json",args.sha256)
        meta=json.loads(delta)
        raw=f.pinned(dest/f.PACK,meta["pck"],shared=True)
        pack=m.pk.parse(raw)
        files={k:pack[k] for k in DOMAIN[args.label]}
        req=request(args.label,meta["source"],files)
        verify=assemble(req,files,meta["request_sha256"])
        require(verify==(raw,delta),"replay mismatch")
    else:
        files=files_for(args.label,args.source)
        req=request(args.label,args.source,files)
        require(not dest.exists(),"test label is immutable")
        if args.action=="plan":
            print(f.canonical(req).decode(),f.sha(f.canonical(req)))
            return
        raw,delta=assemble(req,files,args.sha256)
        dest.mkdir()
        f.emit(dest/f.PACK,raw)
        f.emit(dest/"delta.json",delta)
    require({p.name for p in dest.iterdir()}=={f.PACK,"delta.json"},"unexpected test artifact")
    require(f.digest(dest/f.PACK)==f.sha(raw) and f.digest(dest/"delta.json")==f.sha(delta),"write drift")
    print(args.label,"delta",f.sha(delta),"pck",f.sha(raw),"marker",json.loads(delta)["qa_marker_sha256"])


if __name__=="__main__":
    main()
