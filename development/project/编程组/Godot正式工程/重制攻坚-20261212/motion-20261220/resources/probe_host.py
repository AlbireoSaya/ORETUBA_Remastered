"""Private-seat test preparation. Only the seat owner invokes --run."""
import argparse
import json
import os
import sys
import zlib
import _winapi
import pack as pkg
from pack import read, ensure, TEMP, ROOT, HERE, BUNDLE, FORMAL
from verify import sha_file

I=TEMP.parent
M=HERE.parent/"metrics"
RELEASE=HERE.parent/"release"
BIN=ROOT/"临时/Wingless-Settings-20261220/qa/host"
sys.path.insert(0,str(M))
import seat
sys.path.pop(0)
ensure(seat.I==I and sys.dont_write_bytecode and ROOT.drive.upper()=="X:", "isolated seat required")

def current():
    st=read(TEMP/"selftest.json")
    ensure(sha_file(TEMP/BUNDLE)==st["pack_sha256"],"motion pack changed")
    for key,pin in st["code"].items():
        ensure(sha_file(HERE/"project"/key)==pin, key)
    return st

def prepare(label):
    st=current()
    sys.path.insert(0,str(RELEASE))
    import motion_pack
    sys.path.pop(0)
    for key in ("TEMP","TMP","TMPDIR"):
        os.environ[key]=str(TEMP)
    overlay={k:(HERE/"project"/k).read_bytes() for k in st["code"]}
    overlay["motion/resource_check.gd"]=(HERE/"test/probe.gd").read_bytes()
    overlay["motion/resource_check.tscn"]=b"""[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://motion/resource_check.gd" id="1"]

[node name="ResourceCheck" type="Node"]
script = ExtResource("1")
"""
    table=json.loads(overlay["motion/resources/index.json"])
    checks={}
    with (TEMP/BUNDLE).open("rb") as f:
        for k,rec in table["regions"].items():
            f.seek(rec[6])
            checks[k]=pkg.digest(zlib.decompress(f.read(rec[7])))
    overlay["resource_check.json"]=pkg.encode(checks)
    packet=motion_pack.diagnostic("resources",label,overlay)
    area=seat.confined(TEMP/label)
    host=area/"host"
    host.mkdir()
    base=read(I/"base/root.json")
    for name,rec in base.items():
        if not name.endswith((".exe",".dll")):
            continue
        src=BIN/name
        ensure(src.resolve(strict=True)==src and sha_file(src)==rec["sha256"] and
               not src.samefile(FORMAL.parent/name), "isolated binary required")
        os.link(src,host/name)
    # Only the read-only subtree used by the native face lookup, never a game profile.
    data=host/"formal_data"
    data.mkdir()
    native=FORMAL/"image-library"
    ensure(native.resolve(strict=True)==native,"native path")
    _winapi.CreateJunction(str(native),str(data/"image-library"))
    ensure((data/"image-library").resolve(strict=True)==native,"native link")
    os.link(packet,host/"Wingless.pck")
    os.link(TEMP/BUNDLE,host/BUNDLE)
    (host/"override.cfg").write_bytes(b'[application]\nrun/main_scene="res://motion/resource_check.tscn"\n')
    receipt={"scope":"private-diagnostic-only","delivery":st,"files":{f.name:sha_file(f) for f in host.iterdir() if f.is_file()},
             "source":sha_file(HERE/"test/probe.gd"),"seat":sha_file(M/"seat.py"),"runner":sha_file(HERE/"probe_host.py")}
    seat.write(area/"request.json",receipt)
    print(sha_file(area/"request.json"),sha_file(packet),sha_file(HERE/"probe_host.py"))

def run(label,pin):
    import re
    ensure(re.fullmatch(r"[a-z][a-z0-9_-]{0,47}",label),"bad label")
    area=seat.confined(TEMP/label,TEMP)
    host=seat.confined(area/"host",area)
    packet=area/"request.json"
    ensure(sha_file(packet)==pin and not (area/"seat.json").exists(),"pin or reused run")
    r=read(packet)
    ensure(r["scope"]=="private-diagnostic-only" and r["delivery"]==current(),"delivery changed")
    ensure(r["runner"]==sha_file(HERE/"probe_host.py") and r["seat"]==sha_file(M/"seat.py"),"changed runner")
    def check():
        ensure({p.name:sha_file(p) for p in host.iterdir() if p.is_file()}==r["files"],"host drift")
        ensure((host/"formal_data/image-library").resolve(strict=True)==FORMAL/"image-library","bad game root")
    check()
    env={}
    for key,value in [("APPDATA","roaming"),("LOCALAPPDATA","local"),("USERPROFILE","home"),("TEMP","temp"),("TMP","temp")]:
        (area/value).mkdir(exist_ok=True)
        env[key]=str(seat.confined(area/value,area))
    cmd=[str(host/"Wingless.exe"),"--audio-driver","Dummy","--log-file",str(area/"game.log")]
    receipt=seat.run(cmd,host,env,area,timeout=42)
    check()
    data=read(area/"probe.json")
    ensure(receipt["returncode"]==0 and data["pid"]==receipt["pid"] and data["result"]=="ok","incomplete")
    ensure(data["regions"]==r["delivery"]["regions"] and data["after"]["bytes"]==0 and
           data["after"]["entries"]==0 and data["warm"]["peak"]<=8388608,"invalid resource counts")
    print(data["result"], data["regions"],data["warm"]["peak"],data["title"]["decoded"])

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("label")
    cli.add_argument("--run",metavar="PRIVATE_SEAT_PIN")
    arg=cli.parse_args()
    if arg.run:
        run(arg.label,arg.run)
    else:
        prepare(arg.label)
