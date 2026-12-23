"""Attach the reviewed r14 resource policy to the r15 controller."""
import argparse
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("r14_manage",HERE.parent/"r14/manage.py")
previous=importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
guard=previous.guard
PINS={
    "../r14/manage.py":"ebbf8bb694c21d6340d667f8e41823ae2749afcc2c5158d2c6336f1bd1e8f60a",
    "../reclaim.py":"d79804d86b69fc5c82cc789f0a6c157a494ff0ec869954e4c33556c90d5f012e",
    "../r04/run_next.py":"0a6e3d1bc9ce16e46a36cc720eed0fcad50e9c50b2b3ca52f2f12bf2309ce46b",
    "resume_safe.py":"be609bd51c1870d746e88b120663e2b7d73a4023bee281223df061576c037cb4",
    "binding.py":"425563fe499154145550852841fce11eda6c2f84e4e79bf5a8d9f3cd67760bf2",
    "named_queue.py":"6c4acf11df2b05b11924f3f885336011d6685efae5c0e080731a29aecac5f64f",
    "deliver.py":"b25ece338d8f358f8fa3a3c97776be8d8520e62aae25bf82885fd7d8c568d6d4",
}


def install(pid,born):
    previous.install(pid,born)
    guard.PINNED.update({(HERE/name).resolve():sha for name,sha in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--pid",type=int,required=True)
    parser.add_argument("--expect",type=int,choices=range(1,10),required=True)
    parser.add_argument("--manage",action="store_true")
    args=parser.parse_args()
    try:
        install(args.pid,round(guard.psutil.Process(args.pid).create_time()*1000))
        guard.Governor(args.expect).run(args.manage)
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

