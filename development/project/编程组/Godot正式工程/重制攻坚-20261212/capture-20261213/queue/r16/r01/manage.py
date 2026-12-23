"""Use the r16 guard with the exact r16.1 target and additional pinned sources."""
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
    "holds.py":"fb572ccc44cd2b8007962622fa401787cab2e41753e3d3f9243435f3f61d019e",
    "resume_safe.py":"6dbb8269dbf7a6e62ba98387b01acadafe47289b38c460ce1e92f624ac593412",
}


def install(pid,born,normal,repairs):
    import holds
    holds.install()
    previous.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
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

