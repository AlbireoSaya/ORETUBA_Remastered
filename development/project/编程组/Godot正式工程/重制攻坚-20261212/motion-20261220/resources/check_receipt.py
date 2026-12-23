"""Audit resources:r01 and the isolated resp01 result without starting the game."""
from pack import BUNDLE, HERE, TEMP, DEST, read, ensure
from verify import sha_file

SEAL = "f86057175848b98ffcaa3ad97c33c1d199b8fccfd5cecd833636ebd25b29d107"
FILES = {"request.json":"adb2d0479c2d039e25f392f5a60fbd200697cb05e995bad0274a4ffae15dd43d",
         "seat.json":"ff109b5bd8e51d5a67e6bf8dc11ff6c63facb17b7e1ecc2f37850100c5fd7761",
         "probe.json":"31271b497372c87384f649933b70e4631591badc027169b23cbb9325dea44650",
         "game.log":"80eec23145fc739886cd78cc5bc9c3de3148cac272e3befc25b3f8bc25f1c201"}

def check():
    case=TEMP/"resp01"
    manifest=HERE/"seals/r01.json"
    ensure(sha_file(manifest)==SEAL,"signature changed")
    for name,sha in FILES.items():
        ensure(sha_file(case/name)==sha,name+" changed")
    sig=read(manifest)
    r=read(case/"request.json")
    st=read(TEMP/"selftest.json")
    report=read(case/"probe.json")
    seat=read(case/"seat.json")
    delta=read(case/"diagnostic/delta.json")
    ensure(r["delivery"]==st and r["scope"]=="private-diagnostic-only","diagnostic only")
    ensure(sha_file(HERE/"test/probe.gd")==r["source"]==delta["overlay"]["motion/resource_check.gd"],"probe script")
    ensure(sha_file(HERE/"probe_host.py")==r["runner"],"runner")
    ensure(delta["publishable"] is False and delta["diagnostic"] is True and delta["base"]==sig["base"],"base")
    ensure(delta["pck"]==r["files"]["Wingless.pck"]==sha_file(case/"diagnostic/Wingless.pck"),"diagnostic PCK")
    ensure(st["code"].keys()==sig["files"].keys(),"member list")
    for member,sha in st["code"].items():
        ensure(sig["files"][member]["sha256"]==sha==delta["overlay"][member]==sha_file(HERE/"project"/member),member)
    ensure(r["files"][BUNDLE]==st["pack_sha256"]==sig["sidecars"][BUNDLE]["sha256"]==sha_file(TEMP/BUNDLE),"assets")
    end=seat["terminal"]
    ensure(end["pid"]==report["pid"] and end["returncode"]==0 and end["desktop_mode"]=="private" and
           end["cleanup_ok"] and end["desktop_closed"] and not end["timed_out"] and not seat["faults"] and
           not end["errors"] and not end["observer_errors"],"seat")
    ensure(report["result"]=="ok" and report["regions"]==st["regions"]==237,"regions")
    warm=report["warm"]
    ensure(warm["mode"]=="low" and 0<warm["peak"]<=warm["limit"]==8388608 and warm["misses"]==234,"cache")
    ensure(report["title"]["decoded"]==3 and report["title"]["peak"]<=warm["limit"],"titles")
    after=report["after"]
    ensure(after["mode"]=="static" and all(after[key]==0 for key in
           ["worker_count","pending","held_title","entries","bytes","failures","rejected"]),"reset")
    table=read(DEST/"index.json")
    profiles=HERE.parent/"identity/project/motion/identity"
    rows={k:r for f in profiles.glob("profile-*.json") for k,r in read(f).items()}
    for key,spec in table["regions"].items():
        row=rows[key]
        ensure(row["eligible"] is True and row["id"]==key and row["size"]==table["sizes"][key],"identity "+key)
        if spec[1]:
            ensure(not row.get("file") and row["recipe_id"]==spec[0],"recipe "+key)
        else:
            ensure(row["file"]=="res://motion/assets/"+spec[0]+".blob" and row.get("sha256",spec[0])==spec[0],
                   "texture "+key)
    print("resources:r01",SEAL,"profile_rows",len(rows),"regions",report["regions"],"cache_peak",warm["peak"],
          "private_desktop",end["desktop_closed"],"samples",len(seat["samples"]))
if __name__=="__main__":
    check()
