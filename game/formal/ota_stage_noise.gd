extends RefCounted
## OTA op58 installs a persistent mode-1 effect in the back page's attached slot (+154).

const FIELD := "noise"
const VIEW := Vector2i(800, 600)
const SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform int first;
uniform float opacity;
void fragment() {
	ivec2 at = min(ivec2(floor(UV * vec2(800.0, 600.0))), ivec2(799, 599));
	int p = (at.y * 800 + at.x + first) % 480000;
	COLOR = vec4(texelFetch(TEXTURE, ivec2(p % 800, p / 800), 0).rgb, opacity);
}
"""

var _layers: Array[TextureRect] = [null, null]


func apply(stage, pc: int, values: Array, location: Dictionary, args: Dictionary, enabled: bool) -> Dictionary:
	if values.size() != 4 or values[0] not in [64, 128, 192] or values.slice(1) != [0, 1, 1]:
		return stage._fail(pc, "ota_original_noise_recipe_unbound")
	var asset: Dictionary
	if enabled:
		asset = stage._resource(location, args, "background_noise_texture")
		if asset.is_empty() or asset.get("asset_key") != "ota:sys.lpk:noise.elg":
			return stage._fail(pc, "ota_original_noise_texture_unbound")
		var texture: Texture2D = stage._catalog.texture(asset)
		if texture == null or Vector2i(texture.get_size()) != VIEW:
			return stage._fail(pc, "ota_original_noise_texture_geometry")
	stage._complete_display()
	var index: int = stage._page(1)
	stage._clear_attached_effect(index)
	var page: Dictionary = stage._pages[index]
	if page.get("object_quake", {}).get("duration_ms") == 0:
		page.erase("object_quake")
		stage._layout()
	page.effects[FIELD] = {"mode": 1, "enabled": enabled, "asset": asset, "opacity": values[0],
		"first": randi_range(0, VIEW.x * VIEW.y - 1) if enabled else 0}
	stage._draw(index)
	return stage._ok(pc, "registered" if enabled else "effect_setting_off").merged({
		"page": index, "slot": "+154", "task_active": enabled, "opacity": values[0]})


func configured(stage, index: int) -> bool:
	return stage._pages[index].effects.has(FIELD)


func clear_page(stage, index: int) -> void:
	stage._pages[index].effects.erase(FIELD)
	_hide(index)


func paint(stage, index: int) -> void:
	var effect: Dictionary = stage._pages[index].effects.get(FIELD, {})
	if not effect.get("enabled", false):
		_hide(index)
		return
	var texture: Texture2D = stage._catalog.texture(effect.asset)
	if texture == null:
		_hide(index)
		return
	var layer := _layers[index]
	if not is_instance_valid(layer):
		layer = TextureRect.new()
		layer.name = "OTAOriginalBackgroundNoise"
		layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
		layer.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		layer.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		layer.size = Vector2(VIEW)
		var material := ShaderMaterial.new()
		var shader := Shader.new()
		shader.code = SHADER
		material.shader = shader
		layer.material = material
		stage._page_roots[index].add_child(layer)
		_layers[index] = layer
	layer.texture = texture
	layer.material.set_shader_parameter("opacity", float(effect.opacity) / 255.0)
	layer.material.set_shader_parameter("first", effect.first)
	layer.show()


func tick(stage) -> void:
	for index in 2:
		var layer := _layers[index]
		if not is_instance_valid(layer) or not layer.visible:
			continue
		var effect: Dictionary = stage._pages[index].effects.get(FIELD, {})
		if not effect.get("enabled", false):
			_hide(index)
			continue
		effect.first = randi_range(0, VIEW.x * VIEW.y - 1)
		layer.material.set_shader_parameter("first", effect.first)


func _hide(index: int) -> void:
	var layer := _layers[index]
	if is_instance_valid(layer):
		layer.hide()
		layer.texture = null
