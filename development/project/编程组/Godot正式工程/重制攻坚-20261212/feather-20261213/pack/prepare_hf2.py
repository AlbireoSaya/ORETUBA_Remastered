"""Prepare a private, non-launchable HF2 installation from RC01 and B2."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import shutil, sys

HERE = Path(__file__).resolve().parent
HF1 = HERE.parents[1] / "opening-fix-20261213/pack"
sys.path.insert(0, str(HF1))
import stage as old
from stage import (PCK, EXE, DOC, CMD, RC01, BASE, RELEASE, T, require, save, digest, verify,
                   plain, stream_copy, initial, plan)

WORK = T / "D4/pack"
STAGE = Path("E:/Wingless-20261213-HF2-stage")
FINAL = Path("E:/Wingless-20261213-HF2")
PARENT = T / "C3/pack/r02"
PIN = "a14d4d6839b2f8a25b814e33dbba5e3d49793e3fcb673b595c5ab83c394ea246"
PLAN = "bc9cb29fcf73359273cfe04f49f07ffc01ef1cc1f5ae7e59ef3db5f40a9df6ca"

def parent_plan():
    import json
    path = PARENT / "install-plan.json"
    require(digest(path) == PLAN, "Wrong parent inventory")
    files = json.loads(path.read_bytes())["sha256"]
    require(files == {**plan(), PCK:PIN, DOC:digest(HF1/DOC)}, "HF1 differs from RC02 sidecars")
    return files

def stage():
    parent_plan()
    files = initial()
    require(not FINAL.exists() and not STAGE.exists() and not (WORK/"staged.json").exists(),
            "Fresh staging directory required")
    require(shutil.disk_usage(STAGE.parent).free > 14_000_000_000, "Need 14 GB")
    STAGE.mkdir()
    plain(STAGE, True)
    old.STAGE = STAGE
    with ThreadPoolExecutor(max_workers=2) as pool:
        for _ in pool.map(old.copy_file, files, files.values(), buffersize=20):
            pass
    inventory = verify(STAGE, files)
    save(WORK/"staged.json", {"source":PLAN,"inventory":inventory,
                              "tools":{n:digest(path) for n,path in
                                       (("stage.py", HF1/"stage.py"),("prepare_hf2.py",Path(__file__)))}})
    print(inventory)

if __name__ == "__main__":
    stage()
