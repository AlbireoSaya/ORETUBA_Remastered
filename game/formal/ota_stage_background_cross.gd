extends RefCounted
## Original op60 alternates two live backgrounds, leaving the front base and actor rows intact.

const MODE := "background_cross"
const FILTER := """
shader_type canvas_item;
render_mode unshaded;
uniform int tone = 0;
uniform float amount = 0.0;
void fragment() {
	vec4 source = texture(TEXTURE, UV);
	ivec3 rgb = ivec3(round(source.rgb * 255.0));
	if (tone == 1) {
		rgb = ivec3((rgb.r * 29 + rgb.g * 150 + rgb.b * 77) >> 8);
	} else if (tone == 3) {
		rgb = ivec3(255) - rgb;
	}
	COLOR = vec4(vec3(rgb) / 255.0, source.a * amount);
}
"""

var _layers: Array[TextureRect] = [null, null]


func apply(stage, pc: int, values: Array) -> Dictionary:
	if values != [500, 3, 0, null]:
		return stage._fail(pc, "ota_original_background_cross_recipe_unbound")
	stage._complete_display()
	var index: int = stage._page(0)
	var peer: int = stage._page(1)
	if stage._backgrounds[index].texture == null or stage._backgrounds[peer].texture == null:
		return stage._fail(pc, "ota_original_background_cross_sources_unbound")
	stage._pages[index]["pan"] = {"mode": MODE, "duration": values[0], "repeats": values[1],
		"elapsed_ms": 0.0, "origin_ms": 0, "started": false, "peer": peer, "amount": 0}
	paint(stage, index)
	return stage._ok(pc, "registered").merged({"page": index, "peer": peer,
		"duration_ms": values[0], "repeats": values[1], "slot": "+150"})


func paint(stage, index: int) -> void:
	var pan: Dictionary = stage._pages[index].get("pan", {})
	var layer := _layers[index]
	if pan.get("mode") != MODE:
		if is_instance_valid(layer):
			layer.hide()
			layer.texture = null
		return
	var peer_index: int = pan.peer
	var peer: TextureRect = stage._backgrounds[peer_index]
	if not is_instance_valid(layer):
		layer = stage._texture_node(stage._page_roots[index])
		layer.name = "OTAOriginalCrossBackground"
		stage._page_roots[index].move_child(layer, stage._backgrounds[index].get_index() + 1)
		var shader := Shader.new()
		shader.code = FILTER
		var material := ShaderMaterial.new()
		material.shader = shader
		layer.material = material
		_layers[index] = layer
	layer.texture = peer.texture
	layer.position = peer.position
	layer.size = peer.size
	layer.scale = peer.scale
	var effects: Dictionary = stage._pages[peer_index].effects
	layer.material.set_shader_parameter("tone", int(effects.get("filter37", {}).get("mode", 0)))
	layer.material.set_shader_parameter("amount", float(pan.amount) / 255.0)
	layer.show()


func tick(stage, delta: float) -> void:
	for index in 2:
		var page: Dictionary = stage._pages[index]
		var pan: Dictionary = page.get("pan", {})
		if pan.get("mode") != MODE:
			if is_instance_valid(_layers[index]) and _layers[index].visible:
				paint(stage, index)
			continue
		if not pan.started:
			pan.started = true
		else:
			pan.elapsed_ms += delta * 1000.0
		if not advance(pan, floori(pan.elapsed_ms)):
			page.erase("pan")
		paint(stage, index)


static func advance(job: Dictionary, now: int) -> bool:
	var elapsed: int = now - job.origin_ms
	if elapsed >= job.duration:
		# One original callback can consume at most one cycle, even after a long stall.
		if job.repeats == 1:
			return false
		job.repeats -= 1
		job.origin_ms += job.duration
		elapsed %= int(job.duration)
	var middle: float = float(job.duration) * 0.5
	var amount := int(float(elapsed if elapsed < middle else elapsed - middle) * 255.0 / middle)
	job.amount = amount if elapsed < middle else 255 - amount
	return true
