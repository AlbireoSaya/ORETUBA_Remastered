"""Reproduce the delivery against breath01. Run with isolated, no-bytecode Python."""
from pathlib import Path
from hashlib import sha256
import json, sys
P = Path(__file__).resolve().parent
Y = P.parents[1]
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
root = next(r for r in P.parents if (r/'Galgame.md').is_file())
pck = root/'临时/Wingless-CGBreath-20261220/release/breath01/Wingless.pck'
def digest(data):return sha256(data).hexdigest()
data = pck.read_bytes()
assert digest(data) == 'f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
pack = parse(data)
rt = 'formal/otr_aya06_runtime.gd'
tp = 'motion/actors/transition_pages.gd'
assert digest(pack[rt])=='159d46d689a628b03e5e5c2a7a896dd9566172841dfd4c3696d3b2c12735befe'
assert tp not in pack
src = pack[rt].decode('utf8')
def edit(before, after):
    global src
    assert src.count(before)==1, before
    src=src.replace(before,after)
def append(before,extra):edit(before, before+'\n'+extra)

append('const HazeShader = preload("res://formal/otr_06a_haze_preview.gdshader")',
'''var _haze_rows := preload("res://formal/otr_06a_haze_rows.gd").new()
var _live_pages := preload("res://motion/actors/transition_pages.gd").new()''')
append('material.set_shader_parameter("source_strength_word",float(floori(512.0 * clampf(elapsed/1000.0,0,1))))',
       '\t_haze_rows.publish(material, elapsed)')
append('\t\t\t_haze_start = _clock','\t\t\t_haze_rows = preload("res://formal/otr_06a_haze_rows.gd").new()')

edit('func _drop_overlay() -> void:', 'func _drop_overlay(commit := false) -> void:\n\t_live_pages.release(commit)')
edit('\t_drop_overlay()\n\tif ages.is_empty():','\t_drop_overlay(true)\n\tif ages.is_empty():')
edit('func _original(asset: Dictionary, host) -> Texture2D:', '''# The physical proof, recipe, original digest and native geometry are
# checked by the existing catalog. Never use a neighbouring expression,
# and keep tone/flip jobs on their exact original pixel path.
func _actor_view(frame: Dictionary, entry: Dictionary, host) -> Dictionary:
	var asset: Dictionary = entry.asset
	if asset.has("aya06_tone") or _actor_color(frame,entry) != 0:
		return asset
	var request: Dictionary = asset.get("image_selection_request",{})
	if request.get("source") != "OTR" or request.get("scene") != _owner.get("scene") \\
			or request.get("role") != "character_image" or request.get("asset_key") != asset.get("asset_key"):
		return asset
	return host._catalog.admit_pc_portrait(asset,request)


func _original(asset: Dictionary, host) -> Texture2D:
	if asset.has("scoped_pc_portrait"):
		return host._catalog.texture(asset)''')
append('\tvar sprites: Dictionary = {}','\tvar views := {}')
edit('\t\tvar sprite := _texture(entry.asset,host)','\t\tvar view := _actor_view(f,entry,host)\n\t\tvar sprite := _texture(view,host)')
edit('chapter_frame.layers[key]["asset"] = _prepared_gray(entry.asset,host)','chapter_frame.layers[key]["asset"] = _prepared_gray(view,host)\n\t\tviews[key] = view')
edit('stage._actor_target(node,entry.asset,key)','stage._actor_target(node,views[key],key)')
edit('\tfor entry: Dictionary in layers:\n\t\tvar tx := _texture(entry.asset,host)', '''	var views: Array[Dictionary] = []
	for entry: Dictionary in layers:
		var view := _actor_view(frame,entry,host)
		views.append(view)
		var tx := _texture(view,host)''')
edit('actors[slot] = {"node":viewport.get_child(-1),"asset":layers[i].asset}', 'actors[slot] = {"node":viewport.get_child(-1),"asset":views[i],"word":_actor_color(frame,layers[i])}')
append('\t_begin_poses(host,before,after,site,render)', '''	if effect == -1 and (not before.is_empty() or not after.is_empty()):
		_live_pages.begin(host._stage,before,after,_pose_targets)
		if not _live_pages._bindings.is_empty():
			for page: SubViewport in _surfaces:
				page.render_target_update_mode = SubViewport.UPDATE_ALWAYS''')
edit('\t\t_cut_poses()\n','\t\t_cut_poses(host)\n')
edit('func _cut_poses() -> void:', 'func _cut_poses(host) -> void:')
edit('\t_pose_targets.clear()\n\tfor surface: SubViewport in _surfaces:', '\t_live_pages.cut_to_target(host._stage)\n\t_pose_targets.clear()\n\tfor surface: SubViewport in _surfaces:')
edit('# own z order and material. Never register the frozen copies as live speakers.', '# own z order and material. A pair may share one live track during a dissolve.')
def check(path, payload):
    if '--emit' in sys.argv:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb')as out:out.write(payload)
    assert path.read_bytes()==payload
check(P/'project'/rt,src.encode('utf8'))
check(P/'project'/tp,(P/'transition_pages.gd.in').read_bytes())
print({k:digest((P/'project'/k).read_bytes())for k in (rt,tp)})
