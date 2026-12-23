"""Only read the requested module history, shared unchanged files and optional signed bundle."""
import argparse
import json
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assembly as a
import foundation as f


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seal",help="name:version:sha256")
    cli.add_argument("--archive",required=True,help="relative to F/<module>, e.g. history/r01/project")
    cli.add_argument("--require",action="append",default=[],help="a file that must exist in this archive")
    cli.add_argument("--bundle",nargs=2,metavar=("LABEL","DELTA_SHA"))
    args = cli.parse_args()
    name,tag,pin=a.signature(args.seal)
    root=f.F/name
    archive=f.plain(root/f.relative(args.archive),directory=True)
    seal=f.pinned(root/"seals"/(tag+".json"),pin)
    original=json.loads(seal)
    f.require(original["module"]==name and original["version"]==tag and original["base"]==f.PIN
              and original["index"]==f.INDEX and f.canonical(original)==seal,name)
    packed=None
    if args.bundle:
        import motion_pack as m
        label,digest=args.bundle
        bundle=f.RUNS/f.version(label)
        delta=json.loads(f.pinned(bundle/"delta.json",digest))
        f.require(delta["label"]==label and args.seal in delta["modules"] and delta["base"]==f.PIN, "bundle")
        f.require(f.pinned(bundle/"seals"/(name+".json"),pin)==seal,name)
        packed=m.pk.parse(f.pinned(bundle/f.PACK,delta["pck"],shared=True))
    stored=set()
    old=f.index()
    for key,row in original["files"].items():
        local=archive/f.relative(key)
        if local.exists():
            stored.add(key)
            f.plain(local,single=True)
        else:
            local=root/"project"/key
        f.require(f.facts(local)=={"bytes":row["bytes"],"sha256":row["sha256"]} and
                  old.get(key,{}).get("sha256")==row["before"],key)
        if packed is not None:
            f.require(packed[key]==local.read_bytes(),key)
    f.require(stored and set(args.require)<=stored, "empty history or missing required original files")
    for key,row in original["sidecars"].items():
        f.require(key in f.SIDES.get(name,()) and f.facts(f.relative_source(name,row["source"]))==
                  {"bytes":row["bytes"],"sha256":row["sha256"]},key)
    print(name,tag,"history",len(stored),"shared",len(original["files"])-len(stored),
          "sidecars",len(original["sidecars"]),"package",bool(packed))


if __name__=="__main__":
    main()
