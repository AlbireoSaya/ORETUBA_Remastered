"""Attach the unchanged r10.1 policy to a named r11 PID with its exact command."""
import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r10"))
import stable
from stable import guard

ORIGINAL = guard.unique
PINS = {
    "controller.py":"1ad8a78277ac457aca3c9505bdf8bf6e9a5d6de1e6b535a4d02f1058c7a2869a",
    "tickets.py":"bcaaba3e88d35d7ebaf85d4a7a9fa5389dc9c5bc87034d6456a21244aa358c9b",
    "resume_safe.py":"53256b25086db5cccfeed081b9e9f955dd0dc7253ab2903bdbf5c790d36358be",
    "../r10/stable.py":"19c2626bb721709cdacc2eb3f07731dd386f9c237dd4f0d90104def9f186b3ea",
    "../../encode/gpu/render-r03.py":"8e2ab7781f8956cb216d5678b3c74acf057f45bf826a8470e58180ab3918d96a",
}


def unique(pid=None):
    ORIGINAL(pid)
    if pid is not None:
        return
    for proc in guard.psutil.process_iter(["name"]):
        if (proc.info["name"] or "").lower() not in ("python.exe","pythonw.exe"):
            continue
        try:
            for arg in proc.cmdline()[1:]:
                if Path(arg).name.lower()=="render-r03.py":
                    guard.need(not (Path(proc.cwd())/arg).resolve().is_relative_to(guard.QUEUE.parent),
                               "新版编码进程仍在运行")
        except guard.psutil.NoSuchProcess:
            continue


def install(pid,born):
    stable.install()
    guard.PINNED.update({(HERE/name).resolve():value for name,value in PINS.items()})
    guard.TARGET = HERE/"resume_safe.py"
    guard.COMMAND = [*guard.COMMAND[:4],str(guard.TARGET),*guard.COMMAND[5:]]
    guard.INITIAL = guard.COMMAND.copy()
    guard.START = pid,born
    guard.unique = unique


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--pid",type=int,required=True)
    parser.add_argument("--expect",type=int,choices=range(1,10),required=True)
    parser.add_argument("--manage",action="store_true")
    args = parser.parse_args()
    install(args.pid,round(guard.psutil.Process(args.pid).create_time()*1000))
    guard.Governor(args.expect).run(args.manage)


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

