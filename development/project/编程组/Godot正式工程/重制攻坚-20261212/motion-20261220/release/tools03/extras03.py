"""Replay only the three proposed edits. This output is not a measurement approval."""
import argparse
import sys
sys.dont_write_bytecode=True
from policy03 import f,m,AUTHORITY,EXPERIMENTS,guard_member,require
from gates03 import OUT,guard_pack

PATHS={
    "system/hub.gd":("startup","0caa5ffbc6e50e7495c2dcf10a2e5f0fe4d29040ecacedcf1434f488e958185a"),
    "formal/main_opening_preparation.gd":("startup","4907b899c644ddc32b75155f560d30f99c882cc9eb7acf420f84634502952575"),
    "formal/ot_approx_transition_adapter.gd":("streaming","21f5580f623bae1369e9d76cad1230dddbafb403faed24a9bd7474976984aed8"),
}


def verify():
    _,base=m.snapshot()
    require(set(PATHS)==set(EXPERIMENTS),"experimental paths")
    result={"base":f.PIN,"qualifies_for_publication":False,"inputs":{}}
    edits={}
    for key,(owner,pin) in PATHS.items():
        require(AUTHORITY[key]=="performance","experimental owner")
        source=f.F/owner/"project"/key
        raw=f.pinned(source,pin,shared=True)
        guard_member("performance",key,raw)
        require(base[key]!=raw,"unchanged candidate")
        edits[key]=raw
        result["inputs"][key]={"source":source.relative_to(f.F).as_posix(),
                               "old":f.sha(base[key]),"candidate":pin}
    result["ordered"]=guard_pack(base|edits,base)
    return result


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--record")
    args=cli.parse_args()
    data=f.canonical(verify())
    if args.record:
        f.emit(OUT/(f.version(args.record)+".json"),data)
    print(f.sha(data))
