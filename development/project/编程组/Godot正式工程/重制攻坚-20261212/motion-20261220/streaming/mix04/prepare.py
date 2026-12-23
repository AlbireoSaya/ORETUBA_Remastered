"""Read the current OT source action only, including UI fast reading.
This path never registers an actor, acquires art, or changes the original clock.
"""
from pathlib import Path
import argparse
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from candidates import ADAPTER, replace
import probe as p
import report as r

MIX03 = "3c96941777fb323fd847c6e34f2e581aa447c45ceacc58e2f93d4d6089790a15"
SOURCE = HERE.parent/"mix03/project"/ADAPTER
DEST = HERE/"project"/ADAPTER


def make():
    assert r.sha(SOURCE) == MIX03
    before = SOURCE.read_text("utf8")
    original = "var current := MotionBridge.stock_context(stage)"
    current = "var current := MotionBridge.cut_context(stage)"
    after = replace(before, original, current)
    assert after.replace(current,original) == before
    assert "MotionBridge." not in after.replace(current,"")
    assert p.parser.parse(after).data == "start"
    assert all(name not in after for name in ("PortraitHooks", "watch_stock", "_direct_slot", "s01_02a", "line-942", "41348"))
    return after.encode("utf8")


if __name__ == "__main__":
    args=argparse.ArgumentParser()
    options=args.add_mutually_exclusive_group()
    options.add_argument("--write",action="store_true")
    options.add_argument("--verify",action="store_true")
    ns=args.parse_args()
    result=make()
    if ns.write:
        assert DEST.resolve().is_relative_to(HERE)
        DEST.parent.mkdir(parents=True,exist_ok=True)
        with DEST.open("xb") as f:
            f.write(result)
    if ns.write or ns.verify:
        assert DEST.read_bytes()==result
    print(ADAPTER,len(result),p.sha(result))
