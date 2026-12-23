"""Retain the previous two-lane policy with the sixth-episode executable."""
from pathlib import Path
import sys,hashlib,importlib.util
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r22"))
PINS={
    "../r22/manage.py":"fc5b2e27bc4674c5f44d2d61dfe1d9c37c8731ae137184eada7bce5963c29a59",
    "resume_safe.py":"9fd89df6df3a0f1ef1afa8a8ee7554b9cfbafeea5e2f6907ad5518ce7a6f0f0f",
    "sixth.py":"2011d451f659d5ac1a3b98dbd17252bc76f53a88e5895bf2d62ad3a3dfc06b16",
    "templates.json":"34b8d16838d23551e1a7801202c0ea30db69364bd7acdcb67357dda7368de905",
    "../../../encode/gpu/render-r08.py":"0376552c6f7a6d4784a958eb1c662320786b99c1266c127406447f1c4da220ba",
}
for name,digest in PINS.items():
    if hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=digest:
        raise RuntimeError("Changed controller "+name)
spec=importlib.util.spec_from_file_location("music_guard",HERE.parent/"r22/manage.py")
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
    old.old.old.old.old.old.old.old.old.prior.prior.prior.prior.prior.prior.main(install)
