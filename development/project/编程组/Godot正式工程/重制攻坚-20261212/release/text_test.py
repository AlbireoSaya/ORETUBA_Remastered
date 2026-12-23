"""Short-lived script-only integration on top of a verified import. Re-use only frozen data."""
import argparse,re,_winapi,shutil,json
from hashlib import sha256
from common import STAGE,W,LIVE,require,digest,save,pack
from light import changes,OWNERS
from prepare import BASE_DIRS,receipt
from pck import write_pack

def overlay(base,dest,owners,only):
    current=base/"Wingless.pck"
    prior=json.loads((base/"verified.json").read_bytes())
    reader=pack.recipe()[4]
    payload=reader.bundle(current,prior["sha256"])
    files,_=changes(owners)
    if only:
        files={n:files[n] for n in only}
    delta={n:f for n,f in files.items() if f.suffix==".gd" and f.read_bytes()!=payload.get(n)}
    require(delta and all(n in payload for n in delta),"Only existing raw scripts may be patched")
    dest.mkdir()
    updates={}
    for name,source in delta.items():
        captured=dest/"project"/name
        captured.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,captured)
        payload[name]=captured.read_bytes()
        updates[name]=sha256(payload[name]).hexdigest()
    package=dest/"test-host"
    package.mkdir()
    for n,h in receipt()["windows_binaries"].items():
        shutil.copyfile(LIVE/n,package/n)
        require(digest(package/n)==h,f"Changed runtime {n}")
    for n in BASE_DIRS:
        _winapi.CreateJunction(str(base/"test-host"/n),str(package/n))
    write_pack(current,payload,package/"Wingless.pck")
    pck=digest(package/"Wingless.pck")
    save(dest/"verified.json",{"parent":base.name,"base_sha256":prior["sha256"],"parent_receipt":digest(base/"verified.json"),
        "sha256":pck,"updates":updates,"scope":"script-only isolated test host","entries":len(payload)})
    print(dest.name,pck,list(updates))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("revision")
    parser.add_argument("owners",nargs="+",choices=OWNERS)
    parser.add_argument("--only",nargs="+",default=[])
    p=parser.parse_args()
    require(all(re.fullmatch("joint-[a-z0-9-]+",v) for v in [p.base,p.revision]),"Unsafe revision")
    overlay(STAGE/p.base,STAGE/p.revision,p.owners,p.only)
