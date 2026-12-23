"""r16 guard for the exact mixed command, with both immutable hosts."""
import argparse
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("r16_manage",HERE.parent/"manage.py")
previous=importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
guard=previous.guard
PINS={
    "../manage.py":"b5856e53220cc24baf24770fb0496af955f8d5d4f79dff96f58bf510d0b81d7f",
    "../r01/holds.py":"fb572ccc44cd2b8007962622fa401787cab2e41753e3d3f9243435f3f61d019e",
    "visual.py":"8f226a14fed023fdc294ab7f1009dba0d3504e1e334f14802da29116f1140bcb",
    "pins.py":"bb802f9c59d27adcea6efee4bb1d2b2afcbee27202a9919314e77b471fdba643",
    "resume_safe.py":"0b807ae7d32cd06cee43f8830dd1fd8dbac010b0bc88830242df59b466fbc072",
}


def install(pid,born,normal,repairs):
    import visual,pins
    visual.install()
    previous.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.PINNED.update({pins.HOST/name:digest for name,digest in visual.clock.PINS.items()})
    guard.PINNED[pins.STORY]=pins.SCOPE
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

