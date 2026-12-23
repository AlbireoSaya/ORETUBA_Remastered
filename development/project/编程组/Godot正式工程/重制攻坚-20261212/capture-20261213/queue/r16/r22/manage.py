"""Use only in a reviewed live extension with an actual controller PID."""
from pathlib import Path
import hashlib,importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PINS={
    "../r21/manage.py":"c3fb918f0767628e9bf0e2dd814c698338d9d868c3619493b079a59eb5cd85dc",
    "bgm70.py":"a6f6449dfbc18b70a73c6222085d46d2040c383839796ae0301f05429f2cf423",
    "resume_safe.py":"363b4d17c7c1edc2b630a148b5562eff3768417cc028cf74e0e7877acf055b0c",
    "music_pins.py":"aa08b54d257475ece41221974a5efac6359aaf4b1f5ea05b9b62d28af62c5fa6",
    "legacy.json":"5fe0b11d025b9a77c8e76ea6f5ff2a56665060e561e144ff0570d8dc3f4c8697",
}
for name,digest in PINS.items():
    if hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=digest:
        raise RuntimeError("Changed controller "+name)
from music_pins import HOST,PINS as HOST_PINS
spec=importlib.util.spec_from_file_location("tail_guard",HERE.parent/"r21/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard


def install(pid,born,normal,repairs):
    old.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():sha for name,sha in PINS.items()})
    guard.PINNED.update({HOST/name:sha for name,sha in HOST_PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    old.old.old.old.old.old.old.old.prior.prior.prior.prior.prior.prior.main(install)
