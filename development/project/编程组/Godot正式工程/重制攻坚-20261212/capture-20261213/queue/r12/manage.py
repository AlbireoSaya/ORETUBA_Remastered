"""Bind the reviewed r10.1 governor and r11 checks to one exact r12 process."""
import argparse
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("r11_manage", HERE.parent/"r11/manage.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
guard = previous.guard
PINS = {
    "../r11/manage.py":"647dd3d1e1bf92e8d853fef7e80f52cc69c377d91378f0dd8a45bf56d9a041de",
    "dispatch.py":"357a236d9bd729ba900545cc58c5a29f521a49dbda27604c55b72cc756743a5d",
    "resume_safe.py":"359f33dd7820cb13a18b21f4c369745e7f6d3d9dc56153de8cab0ff27aca3481",
    "encode_checks.py":"92cc5cff90d76c13c080ab03b0183640a9c254f3c17ceb065f74f06bd9fbbdca",
    "../../encode/gpu/render-r04.py":"e45b809458dfcc80dd80432fd9d441c7fbc8dd89a49e14469df168228a3c8a1e",
}


def unique(pid=None):
    previous.unique(pid)
    if pid is not None:
        return
    for proc in guard.psutil.process_iter(["name"]):
        if (proc.info["name"] or "").lower() not in ("python.exe","pythonw.exe"):
            continue
        try:
            for arg in proc.cmdline()[1:]:
                if Path(arg).name.lower()=="render-r04.py":
                    guard.need(not (Path(proc.cwd())/arg).resolve().is_relative_to(guard.QUEUE.parent),
                               "r04 编码进程仍在运行")
        except guard.psutil.NoSuchProcess:
            continue


def install(pid,born):
    previous.install(pid,born)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET = HERE/"resume_safe.py"
    guard.COMMAND[4] = str(guard.TARGET)
    guard.INITIAL = guard.COMMAND.copy()
    guard.unique = unique


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--pid",type=int,required=True)
    parser.add_argument("--expect",type=int,choices=range(1,10),required=True)
    parser.add_argument("--manage",action="store_true")
    args = parser.parse_args()
    try:
        install(args.pid,round(guard.psutil.Process(args.pid).create_time()*1000))
        guard.Governor(args.expect).run(args.manage)
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

