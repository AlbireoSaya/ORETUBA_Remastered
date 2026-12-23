"""Add the original input for already-filtered portraits. Verify-only unless --emit."""
from pathlib import Path
from hashlib import sha256
import json, sys
P = Path(__file__).resolve().parent
Y = P.parents[2]
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
root = next(r for r in P.parents if (r/'Galgame.md').is_file())
pck = root/'临时/Wingless-CGBreath-20261220/release/breath01/Wingless.pck'
def digest(data):return sha256(data).hexdigest()
data = pck.read_bytes()
assert digest(data) == 'f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
pack = parse(data)
catalog='formal/presentation_catalog.gd'
slot='motion/actors/slot.gd'
assert digest(pack[catalog])=='a95873143c4b15e5137d6e66eb8b21c3e3f41ab2c74c6f5e3808ccb692346e10'
assert digest(pack[slot])=='21b10395bf5ed4cbdb8f0236e40fe8ee9b8f9c04a395b4510d2d6e68b581fad3'
def edit(before, after):
    global src
    assert src.count(before)==1, before
    src=src.replace(before,after)
def check(name):
    path=P/'project'/name
    payload=src.encode()
    if '--emit' in sys.argv:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb')as out:out.write(payload)
    assert path.read_bytes()==payload
    print(name,digest(payload))
src=pack[catalog].decode('utf8')
edit('func texture(asset: Dictionary, picture_context: Dictionary = {}) -> Texture2D:', '''# The original canvas and CPU readers still receive the filtered image.
# Only a registered portrait can ask for its exact input before the tone.
# Keep a weak reference; do not add a second cache of full-size textures.
func _tone_source(asset: Dictionary, original: Texture2D, stamp: String) -> Callable:
	var owner: WeakRef = weakref(self)
	var held: WeakRef = weakref(original)
	var record := asset.duplicate(true)
	return func() -> Texture2D:
		var resident: Texture2D = held.get_ref()
		if resident != null:
			return resident
		var holder: RefCounted = owner.get_ref()
		return holder._picture_input(record,{},stamp) if holder != null else null


func texture(asset: Dictionary, picture_context: Dictionary = {}) -> Texture2D:
	return _picture_input(asset,picture_context,"")


func _picture_input(asset: Dictionary, picture_context: Dictionary, expected: String) -> Texture2D:''')
edit('\tif _textures.has(key):','''	if not expected.is_empty():
		return result if key == expected else null
	if _textures.has(key):''')
edit('\t_textures[key] = filtered','''	var word := int(asset["ot_portrait_effect_word"])
	if word > 0:
		filtered.set_meta(&"_baked_portrait_word",word)
		if word <= 6:
			filtered.set_meta(&"_baked_portrait_input",_tone_source(asset,result,key))
	_textures[key] = filtered''')
check(catalog)
src=pack[slot].decode('utf8')
edit('\tif not item.setup(row, data, prepared.get("source")):', '''	var source: Texture2D = prepared.get("source")
	var original := source
	var baked := int(source.get_meta(&"_baked_portrait_word",0)) if source else 0
	if baked > 0 and not data.get("facial",{}).is_empty():
		# A source-space blur cannot be reconstructed by the colour shader.
		# Never superimpose sharp external features on a blurred portrait.
		var read: Callable = source.get_meta(&"_baked_portrait_input",Callable())
		original = read.call() if read.is_valid() and baked <= 6 else null
		if not original or original.get_size() != source.get_size() or original.get_script() != null:
			_failure = "unverified_pre_tone_input"
			item.free()
			_cancel()
			return
	if not item.setup(row, data, original):''')
edit('\t_frame(item, row)','''	if original != source:
		# Keep the real stage texture as the identity of this view. Only the
		# mesh and its live eye/lip pass sample the original, before colour.
		item.source = source
		if item.facial:
			item.set_meta(&"_portrait_post_word",baked)
		else:
			item.base = source
	_frame(item, row)''')
edit('\t_shown = _next\n','\t_shown = _next\n\t_sync_tone()\n')
edit('var _word := 0','var _word := 0\nvar _canvas_word := 0')
edit('func place(target: CanvasItem, bounds: Rect2, material_source: ShaderMaterial) -> void:', '''func _sync_tone() -> void:
	var tone := int(_shown.get_meta(&"_portrait_post_word",_canvas_word)) if _shown else _canvas_word
	if tone != _word:
		_word = tone
		_paint.set_shader_parameter(&"pc_color_word",tone)


func place(target: CanvasItem, bounds: Rect2, material_source: ShaderMaterial) -> void:''')
edit('word != _word or gray != _gray','word != _canvas_word or gray != _gray')
edit('\t\t_word = word','\t\t_canvas_word = word\n\t\t_sync_tone()')
edit('\t\t_paint.set_shader_parameter(&"pc_color_word",word)\n','')
check(slot)
