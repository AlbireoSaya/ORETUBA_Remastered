"""Check the stored private-window edge samples, without any image or profile access."""
from pathlib import Path
import json
import sys


def rgb(value):
    return list(bytes.fromhex(value))


def coverage(observed, target):
    # Orthogonal projection onto the colour segment from focus ink to row fill.
    start = rgb("36729c")
    vector = [end - base for end, base in zip(rgb(target), start)]
    delta = [val - base for val, base in zip(rgb(observed), start)]
    return sum(d*v for d, v in zip(delta, vector)) / sum(v*v for v in vector)


data = json.loads(Path(sys.argv[1]).read_text("utf-8"))
facts = data["facts"]
kyo = facts["kyo"]
assert kyo["stripe"] == [0, 0, 5, 60] and kyo["pixels"] == 300 and kyo["focused"]
print("flow", kyo["stripe"], kyo["pixels"])
for key in ["asuka", "kobato", "background", "cutin", "recall", "ending", "asuka_80"]:
    sample = facts["pixels_"+key]
    red, blue = sample["red_x2"], sample["blue_x6"]
    assert red == blue == list(range(red[0], red[-1]+1)), key
    if key != "asuka_80":
        assert sample["red_count"] == 5*len(red)
        assert all(n == (5 if y in red else 0) for y, n, _ in sample["rows"])
    print(key, sample["raster"], red[0], red[-1], len(red), sample["red_count"])

# Inspect the 1024 x 768 sample directly, including the fractional row and column.
grid = dict(facts["edges"]["subpixels"])
scaled = facts["pixels_asuka_80"]
lo, hi = scaled["red_x2"][0], scaled["red_x2"][-1]
assert all(grid[y][1:5] == grid[lo][1:5] for y in range(lo, hi+1))
assert all(grid[y][2:5] == ["bb4653"]*3 and grid[y][5] == "193857" for y in range(lo, hi+1))
assert all(grid[y][3] == grid[y][7] for y in grid if y < lo-1 or y > hi)
top = grid[lo-1]
red_alpha = coverage(top[3], "bb4653")
blue_alpha = coverage(top[7], "193857")
assert 0 < red_alpha < 1 and 0 < blue_alpha < 1 and abs(red_alpha-blue_alpha) < .015
start_x = 1-coverage(grid[lo][1], "bb4653")
print("first mixed row", lo-1, top[3], top[7], "coverage", red_alpha, blue_alpha)
print("left inset", start_x, "right coordinate", 4, "effective width", 4-start_x)
for name, passed in data["checks"].items():
    if name.endswith("_asuka_80"):
        print("source probe", name, passed)
print("vertical alignment: PASS")
