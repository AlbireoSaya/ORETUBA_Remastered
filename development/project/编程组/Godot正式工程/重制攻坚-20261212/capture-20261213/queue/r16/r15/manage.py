"""Bind the r15 controller and preserve the r14 governor."""
import importlib.util,sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("continue_guard",HERE.parent/"r14/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard
PINS={
    "../r14/manage.py":"601d34788c1e5221e7a3819ae4b8d169e02b2243b96ed83da8bcec9454a252b4",
    "placement_fix.py":"79f140ed62e4380d984adb6cded749051b4c70d48b38998fe1d4bc675257162a",
    "resume_safe.py":"89fdba67cf93cd7e3c87b4319f405427e3d058fa0dfa9ea887641cd41e1347f6",
}


def install(pid,born,normal,repairs):
    old.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():v for name,v in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    old.old.prior.prior.prior.prior.prior.prior.main(install)
