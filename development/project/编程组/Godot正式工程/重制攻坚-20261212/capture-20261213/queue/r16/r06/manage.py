"""Same governor, E-admission version only."""
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r05"))
spec=importlib.util.spec_from_file_location("eligible_guard",HERE.parent/"r05/manage.py")
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
guard=prior.guard
PINS={
    "../r05/manage.py":"d3b110e511574aaff9cfdb04db1bfa16a95c32c7c3247d0b9d323b9f9906982c",
    "budget.py":"a6dc2727113dc1bcd13de50951f986ee26b04ffb2b56a6406e94d54d5c2f7782",
    "resume_safe.py":"f2e5c7e4cf0b3f8f0d7d789837308ec6a7ec12c0f09ed540eca6f27e6a320ef0",
}


def install(pid,born,normal,repairs):
    prior.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    prior.main(install)

