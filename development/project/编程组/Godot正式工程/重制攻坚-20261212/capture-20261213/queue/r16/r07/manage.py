"""Keep the prior governor, binding only the r07 controller."""
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("budget_guard",HERE.parent/"r06/manage.py")
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
guard=prior.guard
PINS={
    "../r06/manage.py":"eeb8b8e543d6fa985632a88d54b95d37510f8f76f9de05c2a3e2966f2e266ed3",
    "headroom.py":"46b86c43e5fed9c2d2edadaec24b9947150ea7330c3e98a0f54656b5cf6572ad",
    "resume_safe.py":"b7d234d20cf32fb366e143f65e551c329c855ab725923822c633248c041b8de3",
}


def install(pid,born,normal,repairs):
    prior.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    prior.prior.main(install)
