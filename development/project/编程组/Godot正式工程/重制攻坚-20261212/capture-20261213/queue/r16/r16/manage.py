"""Retain the governor's identity, resource and shutdown checks, with one slot maximum."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("placement_guard",HERE.parent/"r15/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard
PINS={
    "../r15/manage.py":"3cda5718470439f1c2f25c81c712fde97b4f79bb276bc88909326fd27fab7da8",
    "single.py":"579f846f1f04dc360380437f13fdd29f61966a70ca507fa6e791a108e8e3584a",
    "resume_safe.py":"8b23ebbd5821a6669d6afa6d0f1d80a3a2d984915f3bab04f7bd82118c382916",
}


def install(pid,born,normal,repairs):
    old.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():sha for name,sha in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.need(guard.COMMAND[5:7]==["--lanes","9"],"Unknown inherited arguments")
    guard.COMMAND[6]="1"
    guard.INITIAL=guard.COMMAND.copy()

    class SinglePolicy(guard.Policy):
        def next(self,now,value,*args):
            guard.need(value==1,"LANES must already be 1")
            return min(1,super().next(now,value,*args))
    guard.Policy=SinglePolicy


if __name__=="__main__":
    old.old.old.prior.prior.prior.prior.prior.prior.main(install)
