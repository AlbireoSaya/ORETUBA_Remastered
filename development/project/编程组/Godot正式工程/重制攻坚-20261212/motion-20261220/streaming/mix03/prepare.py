"""Keep same-actor pose changes sharp during OT mode-zero waves and mosaics."""
from pathlib import Path
import sys
import argparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from candidates import ADAPTER, replace
import report as r
import probe as p

MIX02 = "953b2c5fe8423a1ee383d3a5a995a52dd5d63101ff08347d48fe44c82c04067c"
SOURCE = HERE.parent/"mix02/project"/ADAPTER
DEST = HERE/"project"/ADAPTER

def make():
    assert r.sha(SOURCE) == MIX02
    src = SOURCE.read_text("utf8")
    src = replace(src, '''# The mode-zero kernel samples exactly one page at a time. Keep that
# half-time cut and the two native compositions. Filter only the scenery.''',
        '''# Keep the original background kernel and duration. A wave blends both
# backgrounds, while mosaic and horizontal blur switch at the midpoint.
# Verified pose changes always show one complete foreground at a time.''')
    src = replace(src, 'recipe.get("filter_type") == 6', 'recipe.get("filter_type") in [1,2,6]')
    src = replace(src, '''		_pose_deadline = ceili(float(recipe.duration_ms) * 0.5)''',
        '''		# A wave has no authored page cut. Keep the ordinary pose delay.
		if int(recipe.filter_type) != 1:
			_pose_deadline = ceili(float(recipe.duration_ms) * 0.5)''')
    assert p.parser.parse(src).data == "start"
    assert all(w not in src for w in ("s02_", "HIY", "line-244","11256","11464","StreamDiag"))
    return src.encode("utf8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    op = ap.add_mutually_exclusive_group()
    op.add_argument("--write", action="store_true")
    op.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    b = make()
    assert DEST.resolve().is_relative_to(HERE)
    if args.write:
        DEST.parent.mkdir(parents=True,exist_ok=True)
        with DEST.open("xb") as out:
            out.write(b)
    if args.write or args.verify:
        assert DEST.read_bytes() == b
    print(ADAPTER,len(b),p.sha(b))
