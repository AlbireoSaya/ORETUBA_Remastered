"""Preserve the r04 guard with the exact new executable and its visual scope."""
import argparse
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("second_guard",HERE.parent/"r04/manage.py")
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
guard=prior.guard
PINS={
    "../r04/manage.py":"5ca9ff280631243c4a7abee461d7daa139add25d9db5d3802e12379558c82d6b",
    "eligible.py":"81eaca86ff3aea5e428ae9720e480c02be50ebe12c8bef1c630cdc6056165198",
    "resume_safe.py":"b75182437e898bf24e09b366141658a1d9044ae62ef0444f47be5df7264d42a3",
}


def install(pid,born,normal,repairs):
    import eligible
    prior.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.PINNED[eligible.SHEET]=eligible.SHA
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


def main(setup):
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--pid",type=int,required=True)
    parser.add_argument("--expect",type=int,choices=range(1,10),required=True)
    parser.add_argument("--manage",action="store_true")
    parser.add_argument("--continue-main",action="store_true")
    parser.add_argument("--repair",action="append",default=[])
    a=parser.parse_args()
    try:
        setup(a.pid,round(guard.psutil.Process(a.pid).create_time()*1000),a.continue_main,a.repair)
        guard.Governor(a.expect).run(a.manage)
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)


if __name__=="__main__":
    main(install)

