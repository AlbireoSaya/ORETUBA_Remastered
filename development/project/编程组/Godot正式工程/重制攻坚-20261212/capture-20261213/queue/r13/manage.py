"""Attach the unchanged r12 governor to the isolated r13 controller."""
import argparse
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("r12_manage", HERE.parent/"r12/manage.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
guard = previous.guard
PINS = {
    "../r12/manage.py":"fda734d00696de6391f3deadc3cfb05c6029e1b866e68dffe021e2659900c259",
    "../r05/run_fast.py":"e8838188351c000238d4411c71d95d7de584fb52fff7346a8e3ba2bf3eb47754",
    "resume_safe.py":"55b5374b6454ab23fc327a405392ce073df80465280a5fa51d890e2212479da2",
    "reserve.py":"6e1ada4acda25a1e48bb4805adf16d783360373a709c1f213259cdc64b3f221b",
}


def install(pid,born):
    previous.install(pid,born)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET = HERE/"resume_safe.py"
    guard.COMMAND[4] = str(guard.TARGET)
    guard.INITIAL = guard.COMMAND.copy()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--pid",type=int,required=True)
    parser.add_argument("--expect",type=int,choices=range(1,10),required=True)
    parser.add_argument("--manage",action="store_true")
    args = parser.parse_args()
    try:
        install(args.pid,round(guard.psutil.Process(args.pid).create_time()*1000))
        guard.Governor(args.expect).run(args.manage)
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

