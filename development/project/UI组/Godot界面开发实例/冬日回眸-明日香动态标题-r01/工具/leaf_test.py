"""Targeted ASU-LEAF-01 tests. Use the existing guarded private desktop and only the original package."""
import argparse
import hashlib
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
HOME = HERE.parent
R02 = HOME.parent / "夏日风信-明日香动态标题-r02"
sys.path.insert(0, str(R02 / "工具"))
import private as driver
import preview

ROOT = driver.ROOT
assert HOME == driver.STUDY and driver.TOOLS == R02 / "工具"
SEED = R02 / "证据/冻结清单.sha256"
assert driver.digest(SEED) == "0d252960052f135b893aa73139ccc72afd15732566101afa152825b620647650"
BASE = {k:v for v,k in (line.split("  ",1) for line in SEED.read_text("utf8").splitlines())}
ORIGINAL_RUN = driver.TEMP
TEMP = ROOT / "临时/Wingless-AsukaLeaves/release"
EVIDENCE = HOME / "证据/夏日飞叶"
driver.TEMP = preview.TEMP = TEMP
driver.HOST = TEMP / "sdk"
ALLOWED = {"air/summer_air.gd","stage.gd","summer/summer.gd","summer/tresses.gdshader"}
NEW = {"air/leaf_source.gd","air/leaf_source.gd.uid"}


def changes():
    src = driver.source()
    assert {"project/"+k for k in src if k not in NEW} == {k for k in BASE if k.startswith("project/")}
    diff = {k:v for k,v in src.items() if BASE.get("project/"+k) != v}
    assert set(diff) <= ALLOWED | NEW, diff
    return diff


def prepare(mode):
    source = (R02 / "工具/probe.gd").read_text("utf-8")
    at = '\tmatch test:\n'
    assert source.count(at)==1
    code = source.replace(at,at+'\t\t"leaves":\n\t\t\tawait _leaf_series()\n\t\t"switches":\n\t\t\tawait _leaf_controls()\n')
    code += (HERE / "leaf_probe.gdinc").read_text("utf-8")
    if mode in ("leaves","switches"):
        code = code.replace('var test := OS.get_environment("ASUKA_CASE")', 'var test := "'+mode+'"')
    if mode == "movie":
        old = '\t\tvar im := root.get_texture().get_image()\n\t\tif test == "replay":'
        assert code.count(old)==1
        code = code.replace(old, '\t\tif i % 6 == 0:\n\t\t\t_observe_leaves(i)\n'+old)
        code += """
func _observe_leaves(frame_index: int) -> void:
	var layer := main.get_node_or_null("Summer/Stage/summer_air")
	if not is_instance_valid(layer):
		errors.append("Missing summer air layer")
		return
	if not details.has("flight"):
		details.flight = {}
	var marks := {}
	for node in layer.get_children():
		if node is ColorRect and str(node.name).begins_with("Leaf"):
			var centre: Vector2 = node.position + node.pivot_offset
			marks[str(node.name)] = [centre.x, centre.y, node.rotation, node.material.get_shader_parameter("roll"), node.material.get_shader_parameter("opacity")]
	details.flight[frame_index] = marks
"""
    if mode == "perf":
        code = code.replace('var packed = load(', 'var begun := Time.get_ticks_usec()\n\tvar packed = load(')
        code = code.replace('current_scene = main\n\tawait _frames(5)',
            'current_scene = main\n\tdetails["ready_us"] = Time.get_ticks_usec()-begun\n'
            '\tawait _frames(1)\n\tdetails["first_draw_us"] = Time.get_ticks_usec()-begun\n'
            '\tdetails["first_frame_from_engine_us"] = Time.get_ticks_usec()\n\tawait _frames(4)')
        code = code.replace('await _performance()', 'await _leaf_timing()')
        code += (HERE / "leaf_timing.gdinc").read_text('utf8')
    folder = TEMP / ("probe-" + hashlib.sha256(code.encode()).hexdigest()[:12])
    path = folder / "probe.gd"
    folder.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        path.write_bytes(code.encode())
    assert path.read_bytes() == code.encode()
    driver.TOOLS = folder


def main(args):
    diff = changes()
    if args.mode == "encode":
        run = TEMP / args.label
        flags,_ = preview.prepare(run,args.frames)
        preview.encode(run/"leaves.mp4",flags+["-vf",preview.COLOR],args.frames,(1440,1080))
        return
    if args.mode == "export":
        assert diff and driver.digest(HOME/"Windows/AsukaMotion.pck") == BASE["Windows/AsukaMotion.pck"]
    prepare(args.mode)
    cfg = argparse.Namespace(**vars(args))
    if args.mode in ("leaves","switches"):
        cfg.mode = "gallery"
    driver.run(cfg)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices="leaves switches perf movie native import export gallery encode".split())
    parser.add_argument("label")
    parser.add_argument("actions",nargs="*")
    parser.add_argument("--timeout",type=int,default=90,choices=range(5,901),metavar="SECONDS")
    parser.add_argument("--frames",type=int,default=840)
    parser.add_argument("--capture",action="store_true")
    args=parser.parse_args()
    main(args)

