"""HF1 physical staging from RC01 and frozen B2 sidecars. Never open RC02."""
import sys, json, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
RELEASE = HERE.parents[1] / "release"
sys.path.insert(0, str(RELEASE))
from common import T, require, digest, save
from prepare import TARGET as RC01, plain, stream_copy
from candidate import verify

BASE = T / "B2/release/rc02b"
WORK = T / "C3/pack"
STAGE = Path("E:/Wingless-20261213-HF1-stage")
FINAL = Path("E:/Wingless-20261213-HF1")
PIN = "cd9a9e9281356a3cce31677ec34e992310a2b18483c4560f870df7e315f9608f"
PLAN = "5286a9e315058fbf32d7f3573fc0c884ff15ad1483146a0dd3e26938cd71b98e"
EXE, PCK, DOC = "Wingless.exe", "Wingless.pck", "成品说明.md"
CMD = "从RC01导入个人进度.cmd"

def plan():
    data = (BASE / "install-plan.json").read_bytes()
    from hashlib import sha256
    require(sha256(data).hexdigest() == PLAN, "RC02 manifest changed")
    files = json.loads(data)["sha256"]
    require(files[PCK] == PIN and len(files) == 48348, "Invalid RC02 inventory")
    return files

def initial():
    return {n:h for n,h in plan().items() if n not in (EXE,PCK,DOC,CMD)}

def copy_file(n, h):
    src = BASE/"frozen/sidecars"/n if n in CHANGED else RC01/n
    plain(src)
    require(src.resolve() == src, "Unexpected source link " + n)
    require(stream_copy(src, STAGE/n) == h, "Source mismatch " + n)
    plain(STAGE/n, unique=True)

CHANGED = {"formal_data/manuscript-r01/" + n for n in ("index.json","readings.json","scenes/ot/s01_01a.json")}

if __name__ == "__main__":
    files = initial()
    require(not FINAL.exists() and not STAGE.exists(), "Fresh staging directory required")
    require(shutil.disk_usage(STAGE.parent).free > 14_000_000_000, "Need 14 GB")
    STAGE.mkdir()
    plain(STAGE, True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for _ in pool.map(copy_file, files, files.values(), buffersize=20):
            pass
    inventory = verify(STAGE, files)
    save(WORK/"staged.json", {"source":PLAN,"inventory":inventory,"script":digest(HERE/"stage.py")})
    print(inventory)
