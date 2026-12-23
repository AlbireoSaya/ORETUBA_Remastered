"""Retain r16 exact single-slot monitoring and recovery limits."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("single_guard",HERE.parent/"r16/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard
PINS={
    "../r16/manage.py":"794ce20f69899d823aa1b54d222a718461f13996bb29acddf1377d467ce9ec5f",
    "resume049.py":"300fa07aa6bc6df76d7572ef805b3d2ee2f78efe3a282e60d72f8fda05f608e9",
    "resume_safe.py":"5db7d6c2ae38e41d4ec43d8b34a4833cb78c97c52c073a3dfce0a296bc5a39c1",
}


def install(pid,born,normal,repairs):
    old.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():sha for name,sha in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    old.old.old.old.prior.prior.prior.prior.prior.prior.main(install)
