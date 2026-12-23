"""Attach the original resource guard to the exact r16.4 invocation."""
import argparse
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
FIRST=HERE.parent/"r02"
spec=importlib.util.spec_from_file_location("wave_one_guard",FIRST/"manage.py")
first=importlib.util.module_from_spec(spec)
spec.loader.exec_module(first)
guard=first.guard
PINS={
    "../r02/manage.py":"52669c1b44ef80a08a9ae0844c128bc8478081a09dd78cf3b6a1a6f73c466104",
    "../r03/deferred.py":"2348cc857bcdd93e232211bc2f5759f0ed40e71b8000564979096b52682d36e0",
    "../r03/deferred.json":"4475db9967542f791416a1dd4406a608e98167a20e2b0968f1ca8f2f3f211ffd",
    "b02.py":"751547e6f5e44ed04d54985121cffccdf0414305188a68fe2f278b5464f164f5",
    "legacy024.py":"cb3cf32cb9c2baef46a880721f631f11d4f9784cbe6e471c3288123df07f0214",
    "resume_safe.py":"b7d457582221da8b5f8e3107f026bf9e0040de509baf60dad6be8248381fed4c",
    "second.py":"52860af266b05dfdda5572f65dd7084321ac200001d1a7313d3bfc155dec1fa1",
}


def install(pid,born,normal,repairs):
    import second as s
    import pins
    s.install()
    first.previous.install(pid,born,normal,repairs)
    for folder,files in ((FIRST,first.PINS),(HERE,PINS),(s.v.clock.HOST,s.v.clock.PINS),(s.clock.HOST,s.clock.PINS)):
        guard.PINNED.update({(folder/name).resolve():digest for name,digest in files.items()})
    guard.PINNED[pins.STORY]=pins.SCOPE
    guard.PINNED[s.b02.STORY]=s.b02.SCOPE
    guard.PINNED[s.legacy024.SHEET]=s.legacy024.SHA
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--pid",type=int,required=True)
    parser.add_argument("--expect",type=int,choices=range(1,10),required=True)
    parser.add_argument("--manage",action="store_true")
    parser.add_argument("--continue-main",action="store_true")
    parser.add_argument("--repair",action="append",default=[])
    a=parser.parse_args()
    try:
        install(a.pid,round(guard.psutil.Process(a.pid).create_time()*1000),a.continue_main,a.repair)
        guard.Governor(a.expect).run(a.manage)
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

