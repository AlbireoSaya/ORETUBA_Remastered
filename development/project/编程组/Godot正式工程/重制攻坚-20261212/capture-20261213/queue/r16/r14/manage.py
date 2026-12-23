"""Same governor. No inherited retake arguments."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("episode_guard",HERE.parent/"r12/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard
PINS={
    "../r12/manage.py":"ca75f89d6331a58164d5d5f1d337a4b9c75d52ac2a05e9b92c556db898f3cd47",
    "continuation.py":"cc38e68b4036835a612fcbfe9d72fbd88ac0c923f34c8743e3459ae5e3e29b3f",
    "resume_safe.py":"c211edd72e919aeb8558722f490f929c5ea85ff1b73f53aafc80ba1652951576",
}


def install(pid,born,normal,repairs):
    guard.need(normal and not repairs,"No retakes in this window")
    old.prior.install(pid,born,True,[])
    for folder,pins in ((old.HERE,old.PINS),(HERE,PINS)):
        guard.PINNED.update({(folder/n).resolve():v for n,v in pins.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    old.prior.prior.prior.prior.prior.prior.main(install)
