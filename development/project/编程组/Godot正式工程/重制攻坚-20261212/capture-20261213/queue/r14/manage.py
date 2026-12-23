"""r14 governor or attach-only LANES management for the running r12."""
import argparse
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("r13_manage", HERE.parent/"r13/manage.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
guard = previous.guard
restart_room = guard.room_ok
PINS = {
    "../r13/manage.py":"465da101ff2c515fc6d6e82d53a2400bca3dd4b174bdb56ff92550066f0806a3",
    "resume_safe.py":"890a8b6c69ea81a616abf50d125d43fb40b15e60786a4392f9582d10ae492faf",
    "placement.py":"6132e49fdfa1f42748b9bd35122c5a0f08b5c7cf15f3feaf87629f22c7083733",
}


def live_room(space):
    # This is an emergency limit only. The controller still charges the actual
    # X encode budget and both volumes' live commitments for every admission.
    return min(space)>=8


def install(pid,born,controller="r14"):
    guard.need(controller in ("r12","r14"),"未知控制器")
    previous.install(pid,born)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET = HERE.parent/controller/"resume_safe.py"
    guard.COMMAND[4] = str(guard.TARGET)
    guard.INITIAL = guard.COMMAND.copy()
    guard.room_ok = live_room

    class Governor(guard.Governor):
        def offline(self):
            super().offline()
            guard.need(restart_room(guard.disks()),"恢复启动仍需 X 24 GiB、E 16 GiB")

        def recover(self,code):
            if controller=="r12":
                self.record("r12-detached",code=code)
                return
            super().recover(code)
    guard.Governor = Governor


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--controller",choices=("r12","r14"),default="r14")
    parser.add_argument("--pid",type=int,required=True)
    parser.add_argument("--expect",type=int,choices=range(1,10),required=True)
    parser.add_argument("--manage",action="store_true")
    args = parser.parse_args()
    try:
        install(args.pid,round(guard.psutil.Process(args.pid).create_time()*1000),args.controller)
        guard.Governor(args.expect).run(args.manage)
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

