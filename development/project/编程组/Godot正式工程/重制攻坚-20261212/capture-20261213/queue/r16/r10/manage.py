"""Bind the E codec and publisher while retaining the r09 controller policy."""
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("record_guard",HERE.parent/"r09/manage.py")
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
guard=prior.guard
PINS={
    "../r09/manage.py":"8159be2ba45a76bea4e213e0440ec881f97cb34ca4f2515077ed8f22cda9cb5e",
    "spill_queue.py":"38b53b7c1b74d81d1feb286395a352c1e0ef3bd819dd2a250f97226dce268bcf",
    "resume_safe.py":"8b006afa3fff8a0fcfb4024e137f1ddaf04be42a1a842a86ecbc12e37af6c7a6",
    "publisher/deliver.py":"48b7f518a9175eb44494ec8e08cdde5498b25d70ff8a9b69450fc704d298b4ff",
    "../../../encode/gpu/render-r05.py":"e69aaf69dc4af694a476bd343add249071bda27e9761b02fabf7d8c498c043d3",
}


def install(pid,born,normal,repairs):
    prior.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    prior.prior.prior.prior.main(install)
