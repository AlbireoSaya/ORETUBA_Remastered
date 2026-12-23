extends Node
## r12 touch.css. Display-only accessibility, never replace a transition or alter a clock.
const H = preload("res://formal/ui/h12.gd")
const FEATHER = '<path d="M2 28L5 20Q5 6 28 2L23 9L19 10L22 11L15 18L10 19L12 20L7 22Z" fill="#b0394e" stroke="#fff9ec" stroke-width="1.5"/><path d="M2 28Q9 15 23 6" stroke="#fff7ed" stroke-width="1.4" fill="none"/>'
const HOTSPOT := Vector2(2,28)
var host: Node
var cursor: Texture2D
var soft := false
var _film: ShaderMaterial


func apply_preferences(values: Dictionary) -> void:
	H.reduced = values.reduce_motion
	H.contrast = values.high_contrast
	_set_cursor(values.cursor_style == "羽毛")
	_set_light(values.reduce_flash)


func _set_cursor(feather: bool) -> void:
	if feather == (cursor != null):
		return
	cursor = H.svg(FEATHER,30,30,"0 0 30 30") if feather else null
	if DisplayServer.get_name() != "headless":
		for shape in [Input.CURSOR_ARROW,Input.CURSOR_POINTING_HAND]:
			Input.set_custom_mouse_cursor(cursor,shape,HOTSPOT if feather else Vector2.ZERO)


func _set_light(enabled: bool) -> void:
	if soft == enabled:
		return
	soft = enabled
	if enabled:
		if _film == null:
			_film = ShaderMaterial.new()
			_film.shader = Shader.new()
			_film.shader.code = """shader_type canvas_item;
void fragment() {
	vec3 c = COLOR.rgb;
	COLOR.rgb = mix(vec3(dot(c, vec3(.213, .715, .072))), c, .8) * .78;
}"""
		get_tree().node_added.connect(_added)
	elif get_tree().node_added.is_connected(_added):
		get_tree().node_added.disconnect(_added)
	if not is_instance_valid(host):
		return
	for kind in ["VideoStreamPlayer","ColorRect"]:
		for node in host.find_children("*",kind,true,false):
			_filter(node)


func _added(node: Node) -> void:
	if (node is VideoStreamPlayer or node is ColorRect) and host.is_ancestor_of(node):
		# NP assigns its _flash handle on return from add_child.
		_filter.call_deferred(node)


func _filter(node) -> void:
	if not is_instance_valid(node):
		return
	if node is VideoStreamPlayer:
		if soft and node.material == null:
			node.material = _film
		elif not soft and node.material == _film:
			node.material = null
	elif node is ColorRect:
		# OT names the pulse. NP and OTV hold it below a separate canvas.
		var layer: Node = node.get_parent()
		var stage: Node = layer.get_parent() if layer else null
		if node.name == &"OriginalFlash" or (stage and stage.get("_flash") == node):
			node.self_modulate.a = 0.32 if soft else 1.0


func _exit_tree() -> void:
	_set_cursor(false)
	_set_light(false)
