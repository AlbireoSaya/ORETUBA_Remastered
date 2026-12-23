extends Node
## Compile the existing actor materials once on a tiny private viewport.
## It has no world, source graphics, audio, input, scene clock or save access.
## Keep script resources alive, never an actor, profile or source texture.
const ACTORS := "res://motion/actors.gd"
var _pending := false
var _actors: Script
var _shaders: Array[Shader] = []


func _ready() -> void:
	set_process(false)
	RenderingServer.frame_post_draw.connect(_after_title,CONNECT_ONE_SHOT)


func _after_title() -> void:
	# The first swap can be the blank startup frame. Leave the title time to
	# present and submit the user's first input before drawing either shader.
	_begin.call_deferred()


func _begin() -> void:
	if not is_inside_tree():
		return
	for i in 4:
		await RenderingServer.frame_post_draw
		if not is_inside_tree():
			return
	_render_once.call_deferred()


func _render_once() -> void:
	if not is_inside_tree():
		return
	var tile := SubViewport.new()
	tile.size = Vector2i(8,8)
	tile.disable_3d = true
	tile.transparent_bg = true
	tile.gui_disable_input = true
	tile.render_target_update_mode = SubViewport.UPDATE_ONCE
	tile.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	var px := Image.create_empty(8,8,false,Image.FORMAT_RGBA8)
	px.fill(Color(0.25,0.25,0.25,1))
	var tex := ImageTexture.create_from_image(px)
	for name: String in ["motion/faces/portrait.gdshader","motion/actors/display.gdshader"]:
		var program := ResourceLoader.load("res://"+name,"Shader") as Shader
		if program==null:
			continue
		_shaders.append(program)
		var material := ShaderMaterial.new()
		material.shader = program
		if name.begins_with("motion/faces/"):
			material.set_shader_parameter(&"motion_size",Vector2(8,8))
		else:
			material.set_shader_parameter(&"portrait",tex)
			var body:=BodySample.new()
			body.base=tex
			body.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR
			body.texture_repeat=CanvasItem.TEXTURE_REPEAT_DISABLED
			body.material=material
			tile.add_child(body)
			continue
		var sprite := Sprite2D.new()
		sprite.centered=false
		sprite.texture=tex
		sprite.material=material
		tile.add_child(sprite)
	add_child(tile)
	RenderingServer.frame_post_draw.connect(tile.queue_free,CONNECT_ONE_SHOT)
	if OS.get_processor_count()>=4 and not OS.has_feature("nothreads") and ResourceLoader.exists(ACTORS,"Script"):
		_pending=ResourceLoader.load_threaded_request(ACTORS,"Script",false)==OK
		set_process(_pending)


func _process(_delta:float) -> void:
	if _pending and ResourceLoader.load_threaded_get_status(ACTORS)!=ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		_finish()


func _finish() -> void:
	set_process(false)
	_pending=false
	if ResourceLoader.load_threaded_get_status(ACTORS)!=ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		_actors=ResourceLoader.load_threaded_get(ACTORS) as Script


func _exit_tree() -> void:
	if RenderingServer.frame_post_draw.is_connected(_after_title):
		RenderingServer.frame_post_draw.disconnect(_after_title)
	if _pending:
		_finish()
