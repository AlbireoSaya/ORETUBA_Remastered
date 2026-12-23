"""Retain r20's guard and exact CLI."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("local_guard",HERE.parent/"r20/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard
PINS={
    "../r20/manage.py":"91b8fc18cacf1cc8eaadfb383f49bb255b44cbc0e6f1534003f825baae98758c",
    "tail.py":"b650ce89a8ecfc909a302514197ad0bc64273c48fd2bf8f7f75fe1ee59d92ad8",
    "resume_safe.py":"c0a18d0d13287705a905dabdf267af89f8f97ef0c9676c6fb2dee44a966a7b33",
}


def install(pid,born,normal,repairs):
    old.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():sha for name,sha in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    old.old.old.old.old.old.old.prior.prior.prior.prior.prior.prior.main(install)
