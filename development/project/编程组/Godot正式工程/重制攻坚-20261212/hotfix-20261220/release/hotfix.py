"""One PCK only. Explicit source list and hash-bound candidate. No engine or user profile."""
import argparse,hashlib,json,os,re,shutil,sys,uuid
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
Y=HERE.parent
G=Y.parent
ROOT=next(p for p in G.parents if (p/"Galgame.md").is_file())
if ROOT.drive.upper()!="X:" or not __debug__ or not sys.flags.isolated:
    raise SystemExit("Use python -B -I -X utf8 in X workspace")
R=G/"motion-20261220/release"
U=G/"ui-r40/release"
Z=ROOT/"临时/Wingless-Hotfix-20261220"
OUT=Z/"release"
PRE=ROOT/"备份/我们没有翅膀 重制版/pre-hotfix-20261220"
PIN="95bf49de2aab279d98bfa649040407098a46a64bc289067433157b4239b7c53b"
BASE="431ee42075b6045e500adc9eee9a5ef2a485715830eeedc450148fd88938f91d"
for p,pin in {
    U/"pck40.py":"398bdb9f9579b18543d70cc0665560bf6f5d0fd3fbc840b9bbc58c3bb5ac74b7",
    U/"r40paths.py":"4792793c6452bc6d4a82842da2ce043fea93df4cea8bb83bcde8c51643a5768f",
    R/"publication.py":"67b3da463d9be5046d53adf8c089266e85503638cdb47d45448f6c18a16e90f1",
    R/"assembly.py":"942ac51ed80def6c6f0b01f2324fc69e4fe49a429644e376194da0fe5059a41b",
    R/"foundation.py":"11c521c481c9d15fcbc33c4726c285c1ed1401b548aea6be2ce9ac83e1198d1c",
    R/"baseline.py":"1f0deb6e109eb90af196d4dafeca0f1791d98d030ec8cf479a29c48411bd8b09",
}.items():
    if p.resolve(strict=True)!=p or hashlib.sha256(p.read_bytes()).hexdigest()!=pin:
        raise SystemExit("frozen helper drift "+p.name)
sys.path[:0]=[str(U),str(R)]
import pck40 as pk
import publication as pub
import foundation as f
from foundation import require,plain,pinned,facts,sha,digest,canonical,emit,GAME,PACK
for key in ("TEMP","TMP","TMPDIR"):
    os.environ[key]=str(OUT)
meta=json.loads(pinned(HERE/"base.json",BASE))
fast=json.loads(pinned(HERE/"fast.json","97849429773ea6892199b0aeddedae285ec1cc2b42886c09312bd4e09115fc1d"))
BASELINE=meta["root"]
EXE=pub.EXE
require(BASELINE[PACK]["sha256"]==PIN and len(BASELINE)==15 and len(fast)==4,"base")
BUILDER=digest(HERE/"hotfix.py")


def inventory(expected,exe=None):
    dirs=[];files={}
    for item in plain(GAME,directory=True).iterdir():
        if item.is_dir():
            dirs.append(plain(item,directory=True).name)
        else:
            files[item.name]=exe if exe is not None and item.name==EXE else facts(item)
    require(sorted(dirs)==meta["directories"],"game directories changed")
    pub.compare(expected,files)
    for key,row in meta["registered"].items():
        require(facts(GAME/key)==row,"data drift: "+key)
    plain(GAME/PACK,single=True)


def fast_check(parts):
    for k,row in fast.items():
        require(sha(parts[k])==row["validator"] and
                sha("\n".join(sha(parts[path]) for path in row["code"]).encode())==row["expected_raw"],
                "fast path drift: "+k)


def source():
    raw=pinned(GAME/PACK,PIN)
    old=pk.parse(raw)
    require(len(old)==meta["members"] and
            sha(canonical({k:[len(b),sha(b)] for k,b in old.items()}))==meta["member_order"],
            "base contents")
    fast_check(old)
    return raw,old


def audit_base():
    inventory(BASELINE)
    raw,old=source()
    index=json.loads(pinned(OUT/"source-index.json",meta["extracted"]))
    paths={p.relative_to(Z/"base").as_posix() for p in (Z/"base").rglob("*") if p.is_file()}
    require(paths==index.keys() and len(index)==meta["source_count"],"base tree")
    for key,pin in index.items():
        p=Z/"base"/key
        require(pinned(p,pin)==old[key] and p.stat().st_file_attributes&1,"not a read-only source "+key)
    require(pk.verify_refs(old)==meta["references"] and pk.encode(raw,old)==raw,"PCK round trip")
    print("base",PIN,len(old),len(index),"four fast paths")


def scope(keys,old):
    require(keys and len(keys)==len(set(keys)),"empty or duplicate list")
    for k in keys:
        require(f.relative(k) in old and k.endswith(".gd") and k not in pk.FIXED,"not a replaceable script "+k)
        require(k not in fast and not any(k in r["code"] for r in fast.values()),"protected script "+k)


def description(label,keys,old):
    scope(keys,old)
    rows={};values={}
    for k in sorted(keys):
        raw=plain(Y/"project"/k,single=True).read_bytes()
        require(raw and raw!=old[k] and b"\x00" not in raw and
                not re.search(r"(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe",raw.decode("utf8")),
                "invalid replacement "+k)
        require(pinned(Z/"base"/k,sha(old[k]))==old[k],"snapshot drift "+k)
        rows[k]={"before":sha(old[k]),"sha256":sha(raw),"bytes":len(raw)}
        values[k]=raw
    return {"format":"wingless-hotfix-plan/1","base":PIN,"root":BASE,"label":f.version(label),
            "builder":BUILDER,"overlay":rows},values


def plan_file(label):
    return OUT/(f.version(label)+".plan.json")


def actual_plan(label,pin,old):
    raw=pinned(plan_file(label),pin)
    doc,values=description(label,list(json.loads(raw)["overlay"]),old)
    require(canonical(doc)==raw,"source or version drift")
    return doc,values


def validate(before,old,after,new,keys):
    scope(keys,old)
    require(list(old)==list(new) and {k for k in old if new[k]!=old[k]}==set(keys),"unexpected PCK delta")
    for k,row in keys.items():
        require(row=={"before":sha(old[k]),"sha256":sha(new[k]),"bytes":len(new[k])},"wrong script "+k)
    require(before[:32]==after[:32] and before[40:112]==after[40:112],"header drift")
    fast_check(new)
    return pk.verify_refs(new)


def candidate(args):
    raw,old=source()
    label=args.label
    plan,changes=actual_plan(label,args.plan,old)
    out=OUT/label
    blob=pk.encode(raw,{**old,**changes})
    if args.action=="check":
        require(pinned(out/PACK,args.pck,shared=True)==blob,"candidate drift")
    parts=pk.parse(blob)
    refs=validate(raw,old,blob,parts,plan["overlay"])
    delta=plan|{"format":"wingless-hotfix-candidate/1","pck":sha(blob),"bytes":len(blob),
                "plan_sha256":args.plan,"items":len(parts),"unchanged":len(parts)-len(changes),"references":refs}
    if args.action=="build":
        actual_plan(label,args.plan,old)
        require(digest(GAME/PACK)==PIN,"live source changed")
        out.mkdir()
        emit(out/PACK,blob)
        emit(out/"delta.json",canonical(delta))
    pin=sha(canonical(delta))
    require(args.action=="build" or args.delta==pin,"wrong delta")
    require(pinned(out/"delta.json",pin)==canonical(delta) and
            pinned(out/PACK,delta["pck"],shared=True)==blob,"candidate readback")
    print(label,"pck",delta["pck"],"delta",pin,"unchanged",delta["unchanged"])

    return delta


def archived(args):
    # Do not require the candidate, project, staging images or source snapshot for rollback.
    label=f.version(args.label)
    raw=pinned(PRE/label/"delta.json",args.delta)
    d=json.loads(raw)
    require(raw==canonical(d) and d["format"]=="wingless-hotfix-candidate/1"
            and d["base"]==PIN and d["root"]==BASE and d["builder"]==BUILDER
            and d["label"]==label and d["pck"]==args.pck and args.pck!=PIN,"archive identity")
    prior=pinned(PRE/PACK,PIN)
    current=pinned(GAME/PACK,args.pck)
    old=pk.parse(prior)
    new=pk.parse(current)
    refs=validate(prior,old,current,new,d["overlay"])
    plan={k:d[k] for k in ("base","root","builder","label","overlay")}
    plan["format"]="wingless-hotfix-plan/1"
    require(pinned(PRE/label/"plan.json",d["plan_sha256"])==canonical(plan)
            and d["references"]==refs and d["bytes"]==len(current)
            and d["items"]==len(old) and d["unchanged"]==len(old)-len(d["overlay"])
            and pk.encode(prior,new)==current,"archive recheck")
    return d


def reserve(args):
    folder=f.subdirectory(PRE.parent,PRE.name)
    backup=folder/PACK
    if not os.path.lexists(backup):
        pub.durable_copy(GAME/PACK,backup,BASELINE[PACK])
    pinned(backup,PIN)
    require(not backup.samefile(GAME/PACK),"live backup alias")
    child=f.subdirectory(folder,args.label)
    for name,path,pin in [("plan.json",plan_file(args.label),args.plan),
                           ("delta.json",OUT/args.label/"delta.json",args.delta)]:
        data=pinned(path,pin)
        if not os.path.lexists(child/name):
            emit(child/name,data)
        require(pinned(child/name,pin)==data,"old archive drift")
    return backup


def swap(tx,current,target,src,undo,exe):
    ready=tx/"new.pck"
    pub.durable_copy(src,ready,target[PACK])
    inventory(current,exe)
    pub.move_one(GAME/PACK,current[PACK],target[PACK],ready,None)
    try:
        inventory(target,exe)
        emit(tx/"verified.json",canonical(target))
    except BaseException:
        pub.durable_copy(undo,tx/"revert.pck",current[PACK])
        pub.move_one(GAME/PACK,target[PACK],current[PACK],tx/"revert.pck",None)
        inventory(current,exe)
        raise


def release(args):
    forward=args.action in ("preflight","install")
    if forward:
        d=candidate(argparse.Namespace(**(vars(args)|{"action":"check"})))
    else:
        d=archived(args)
    changed=BASELINE|{PACK:{"bytes":d["bytes"],"sha256":args.pck}}
    current,target=(BASELINE,changed) if forward else (changed,BASELINE)
    pub.stopped(GAME)
    with pub.locked(GAME/EXE,BASELINE[EXE]) as exe:
        pub.stopped(GAME)
        inventory(current,exe)
        pub.exclusive_or_absent(GAME/PACK,current[PACK])
        if args.action=="installed":
            print("installed",args.pck)
            return
        if forward:
            plain(PRE.parent,directory=True)
            if os.path.lexists(PRE):
                plain(PRE,directory=True)
                if os.path.lexists(PRE/PACK):
                    pinned(PRE/PACK,PIN)
                if os.path.lexists(PRE/args.label):
                    pinned(PRE/args.label/"delta.json",args.delta)
                    pinned(PRE/args.label/"plan.json",args.plan)
        plain(OUT,directory=True)
        require(GAME.stat().st_dev==OUT.stat().st_dev==PRE.parent.stat().st_dev
                and shutil.disk_usage(OUT).free>3*max(d["bytes"],BASELINE[PACK]["bytes"]),"staging space")
        if args.action=="preflight":
            print("preflight",args.pck,"unchanged live package")
            return
        tx=f.subdirectory(OUT,"tx-"+args.label+"-"+args.action+"-"+uuid.uuid4().hex)
        emit(tx/"intent.json",canonical({"operation":args.action,"delta":args.delta,
                                        "from":current[PACK],"to":target[PACK]}))
        if forward:
            undo=reserve(args)
            src=OUT/args.label/PACK
        else:
            src=PRE/PACK
            undo=tx/"withdrawn.pck"
            pub.durable_copy(GAME/PACK,undo,current[PACK])
        swap(tx,current,target,src,undo,exe)
        print(args.action,target[PACK]["sha256"],tx.name)


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    commands=parser.add_subparsers(dest="action",required=True)
    commands.add_parser("baseline")
    for op in ("plan","build","check","preflight","install","installed","rollback"):
        sub=commands.add_parser(op,allow_abbrev=False)
        sub.add_argument("label",type=f.version)
        if op=="plan":
            sub.add_argument("--file",action="append",required=True)
        elif op not in ("installed","rollback"):
            sub.add_argument("--plan",required=True)
        if op not in ("plan","build"):
            sub.add_argument("--delta",required=True)
            sub.add_argument("--pck",required=True)
    args=parser.parse_args()
    if args.action=="baseline":
        audit_base()
    elif args.action=="plan":
        raw,old=source()
        doc,_=description(args.label,args.file,old)
        data=canonical(doc)
        emit(plan_file(args.label),data)
        print(data.decode(),sha(data))
    elif args.action in ("build","check"):
        candidate(args)
    else:
        release(args)


if __name__=="__main__":
    main()
