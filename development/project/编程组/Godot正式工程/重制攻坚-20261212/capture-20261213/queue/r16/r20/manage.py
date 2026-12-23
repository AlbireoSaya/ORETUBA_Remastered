"""Keep the r18 identity and two-lane governor. Monitor X-local work."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("episode_guard",HERE.parent/"r18/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard
PINS={
    "../r18/manage.py":"92c137520c78e3bdb4e9c508b1f225acaef53767e5738453af222362ca0288d7",
    "local_fifth.py":"cb718bb9e1f1a446a142d7774843e817171d1ee9b1bdb6ffa7b8989ecf99aa09",
    "resume_safe.py":"9842aaf0b705c8d4c7256fed630afd497afd02450fdfe91c62ea9cec7bff22c6",
}


def install(pid,born,normal,repairs):
    old.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():sha for name,sha in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()
    guard.room_ok=lambda disks:disks[0]>=12 and disks[1]>=5


if __name__=="__main__":
    old.old.old.old.old.old.prior.prior.prior.prior.prior.prior.main(install)

