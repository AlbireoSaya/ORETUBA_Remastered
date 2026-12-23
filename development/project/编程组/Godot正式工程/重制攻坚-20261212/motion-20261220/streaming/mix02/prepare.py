"""Isolated split for the original type-6, mode-0 midpoint camera effect."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from candidates import ADAPTER, replace
import probe as p
import report as r

MIX01 = "21f5580f623bae1369e9d76cad1230dddbafb403faed24a9bd7474976984aed8"
FOREGROUND = '''
# The mode-zero kernel samples exactly one page at a time. Keep that
# half-time cut and the two native compositions. Filter only the scenery.
func _filter_bodies(frame: Dictionary, scene: String) -> bool:
	var layers: Dictionary = frame.get("layers",{})
	if layers.is_empty() or layers.size() > 6:
		return false
	for slot: Variant in layers:
		if str(slot) not in ["0","1","2","3","4","5"]:
			return false
		if _bound_pose(layers[slot].get("asset",{}),scene).is_empty():
			return false
	return true


func _split_foreground(page: Dictionary, front: bool) -> void:
	var group := Control.new()
	group.mouse_filter = Control.MOUSE_FILTER_IGNORE
	group.clip_contents = true
	group.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	group.size = Vector2(CANVAS)
	group.visible = front
	overlay.add_child(group)
	_filter_pose_pages.append(group)
	# Entries are in original z order. Preserve original cropping, tint and
	# opacity. Neither group registers with the live portrait service.
	for entry: Dictionary in page.entries:
		if not entry.has("slot"):
			continue
		var node: TextureRect = stage._texture_node(group)
		node.set_meta(&"_source_pose_slot",entry.slot)
		node.texture = entry.texture
		node.position = Vector2(entry.rect.position)
		node.size = Vector2(entry.rect.size)
		node.modulate.a = entry.opacity
	page.entries.resize(1)


func _cut_foreground(to_next: bool) -> void:
	_filter_pose_pages[0].visible = not to_next
	_filter_pose_pages[1].visible = to_next
	_pose_new = to_next


'''


def make():
    source = r.HERE/"project"/ADAPTER
    assert r.sha(source) == MIX01
    s = source.read_text("utf8")
    s = replace(s, "var _pose_new := false", "var _pose_new := false\nvar _filter_pose_pages: Array[Control] = []")
    s = replace(s, "func _pose_plan(", FOREGROUND + "func _pose_plan(")
    s = replace(s, '\tif recipe.get("kind") not in ["cross","rule"]:', '''	var midpoint: bool = recipe.get("kind") == "filter" and recipe.get("filter_type") == 6 \\
			and recipe.get("mode") == 0 and recipe.get("swap_at") == "end"
	if not midpoint and recipe.get("kind") not in ["cross","rule"]:''')
    s = replace(s, '''	var order: Array = _ordered_layers(left)''', '''	if midpoint and (not _filter_bodies(prior,location.scene) or not _filter_bodies(following,location.scene)):
		return {}
	var order: Array = _ordered_layers(left)''')
    s = replace(s, '\treturn {"slots":slots,"pure":pure}', '\treturn {"slots":slots,"pure":pure,"midpoint":midpoint}')
    s = replace(s, "\tif plan.pure:", '''	if plan.midpoint:
		_pose_deadline = ceili(float(recipe.duration_ms) * 0.5)
		return
	if plan.pure:''')
    s = replace(s, '\toverlay.size=box.size', '''	overlay.size=box.size
	for group: Control in _filter_pose_pages:
		group.scale = overlay.size / Vector2(CANVAS)''')
    s = replace(s, "\t_pose_layers.clear()", """	_pose_layers.clear()
	for group: Control in _filter_pose_pages:
		group.hide()
		group.queue_free()
	_filter_pose_pages.clear()""")
    s = replace(s, "\told_texture=_make_effect_page(old_page,catalog)", """	if plan.get("midpoint",false):
		_split_foreground(old_page,true)
		_split_foreground(new_page,false)
	old_texture=_make_effect_page(old_page,catalog)""")
    s = replace(s, "\t\tif _pose_layers.is_empty():", """		if not _filter_pose_pages.is_empty():
			if use_new != _pose_new:
				_cut_foreground(use_new)
		elif _pose_layers.is_empty():""")
    assert p.parser.parse(s).data == "start"
    assert all(word not in s for word in ("s02_13b","HIY","TEN02C","3668","3864","line-65","line-79","StreamDiag"))
    return s.encode("utf8")


def main():
    ap = argparse.ArgumentParser()
    args = ap.add_mutually_exclusive_group()
    args.add_argument("--write",action="store_true")
    args.add_argument("--verify",action="store_true")
    opt = ap.parse_args()
    data = make()
    dest = HERE/"project"/ADAPTER
    if opt.write or opt.verify:
        assert dest.resolve().is_relative_to(HERE)
        if opt.write:
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as f:
                f.write(data)
        assert dest.read_bytes() == data
    print(ADAPTER,len(data),p.sha(data))


if __name__ == "__main__":
    main()
