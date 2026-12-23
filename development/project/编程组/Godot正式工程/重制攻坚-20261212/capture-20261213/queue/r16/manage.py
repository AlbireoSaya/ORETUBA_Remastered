"""Bind exact correction flags and the combined active set to r15's LANES guard."""
import argparse
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("r15_manage",HERE.parent/"r15/manage.py")
previous=importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
guard=previous.guard
PINS={
    "../r15/manage.py":"85d2615c724a074ac7afc36c53bbbdcf642970fed86fb2a11e67ec46e0d6002c",
    "policy.py":"d80d65715e8e7e98e9a537dfb11f188a85799dc3b730b364f69e6e2a5359d73a",
    "repairs.py":"440448ac987a839fd3903d319bb4c53aad54e2e3588aeba499c77561f91fa387",
    "resume_safe.py":"f02d49abd2d8b90cd2b5364ab64e66eaccad328da43b3d190d88ca6d327be3b7",
}


def install(pid,born,normal,repairs):
    previous.install(pid,born)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    if normal:
        guard.COMMAND.append("--continue-main")
    for k in repairs:
        guard.COMMAND.extend(["--repair",k])
    guard.INITIAL=guard.COMMAND.copy()
    import policy as p
    guard.need((normal or repairs) and len(repairs)==len(set(repairs)),"须指定原主控补录范围")
    for k in repairs:
        p.correction(p.catalogue()["jobs"][k])
    guard.PINNED.update({p.HOST/name:digest for name,digest in p.PINS.items()})
    guard.PINNED[p.CATALOG]=p.CAT_SHA
    read=guard.read
    def combined(path):
        value=read(path)
        if path==guard.PROD/"state.json":
            corrections=value.get("r16_repairs",{})
            guard.need(not (corrections.keys() & value["jobs"].keys()),"补录与原件重号")
            value["jobs"].update(corrections)
        return value
    guard.read=combined

    class Governor(guard.Governor):
        def recover(self,code):
            # This batch deliberately retains failed historical evidence.
            self.record("r16-detached",code=code)
    guard.Governor=Governor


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

