"""Keep r23's original 12 GiB threshold for the second recording lane."""
from pathlib import Path
import sys,hashlib,importlib.util
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PINS={
    "../r23/manage.py":"74aaf5bb5a97121c75b1588950553f945e52856a67438953b1652e01d1e7ae09",
    "resume_safe.py":"ea3c3bd1919748f2f1f6fa702f803355183304b54912985f4a690a86514edf7d",
    "solo.py":"db79b9953b3b8534af83795f4c385a47944e931f1d40eca25310ef10b1dd6f65",
}
for name,digest in PINS.items():
    if hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=digest:
        raise RuntimeError("Changed controller "+name)
spec=importlib.util.spec_from_file_location("sixth_guard",HERE.parent/"r23/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard


def install(pid,born,normal,repairs):
    old.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():sha for name,sha in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    old.old.old.old.old.old.old.old.old.old.prior.prior.prior.prior.prior.prior.main(install)
