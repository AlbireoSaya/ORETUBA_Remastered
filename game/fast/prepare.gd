extends Node
## Compile the existing actor materials once on a tiny private viewport.
## It has no world, source graphics, audio, input, scene clock or save access.
## Keep script resources alive, never an actor, profile or source texture.
const ACTORS := "res://motion/actors.gd"
var prepare_actors:=true
var chart_idle:Callable
var finish_input:Callable
var _pending := false
var _hold:Dictionary={}
var _next:=0
var _path:=""
const SCRIPTS:=[ACTORS,"res://motion/resources.gd","res://motion/voice.gd","res://motion/events.gd",
	"res://motion/asset_io.gd","res://motion/identity.gd","res://fast/geometry.gd",
	"res://motion/faces/companion.gd","res://fast/portraits.gd"]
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
	while finish_input.is_valid() and bool(finish_input.call()):
		await RenderingServer.frame_post_draw
		if not is_inside_tree():return
	finish_input=Callable()
	_render_once.call_deferred()


func _render_once() -> void:
	if not is_inside_tree():
		return
	var prepare_chart:=chart_idle.is_valid() and bool(chart_idle.call())
	chart_idle=Callable()
	if not prepare_actors and not prepare_chart:return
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
	if prepare_chart:_paper(tile,tex)
	var actor_shaders:=["motion/faces/portrait.gdshader","motion/actors/display.gdshader"] if prepare_actors else []
	for name:String in actor_shaders:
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
	if prepare_actors and OS.get_processor_count()>=4 and not OS.has_feature("nothreads"):
		_issue()
		set_process(_pending or _next<_limit())


func _limit()->int:
	if OS.has_environment("WINGLESS_CAPTURE_MANAGED") or OS.get_processor_count()<6:return 1
	return SCRIPTS.size()


func _issue()->void:
	if _pending or _next>=_limit():return
	if _next>0:
		var free:=preload("res://fast/pressure.gd").headroom()
		if free>=0 and free<1536*1048576:
			_next=SCRIPTS.size()
			return
	_path=SCRIPTS[_next]
	_next+=1
	if ResourceLoader.exists(_path,"Script"):
		_pending=ResourceLoader.load_threaded_request(_path,"Script",false)==OK


func _process(_delta:float)->void:
	if _pending:
		if ResourceLoader.load_threaded_get_status(_path)==ResourceLoader.THREAD_LOAD_IN_PROGRESS:return
		_finish(true)
	_issue()
	if not _pending and _next>=_limit():
		set_process(false)


func _finish(prepare:bool)->void:
	_pending=false
	if ResourceLoader.load_threaded_get_status(_path)==ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		return
	var lib:Variant=ResourceLoader.load_threaded_get(_path)
	if not prepare or not lib is Script or lib.resource_path!=_path or not lib.can_instantiate():
		return
	_hold[_path]=lib
	# These are pinned directory reads only. The player will still evaluate
	# all live permissions, profile, path and source file checks at the draw.
	match _path:
		"res://motion/asset_io.gd":lib._ready_table()
		"res://motion/identity.gd":lib._ready_index()
		"res://fast/geometry.gd":lib.warm_index()
		"res://motion/faces/companion.gd":lib._load_rows()
		"res://fast/portraits.gd":lib._table("speech")


func _exit_tree() -> void:
	if RenderingServer.frame_post_draw.is_connected(_after_title):
		RenderingServer.frame_post_draw.disconnect(_after_title)
	if _pending:
		_finish(false)


# The stage uses a textured triangle array for the deformable body. OpenGL
# generates a separate array-attribute program even for an identical material.
class BodySample extends Node2D:
	var base:ImageTexture
	func _draw()->void:
		RenderingServer.canvas_item_add_triangle_array(get_canvas_item(),
			PackedInt32Array([0,1,2,0,2,3]),PackedVector2Array([Vector2.ZERO,Vector2(8,0),Vector2(8,8),Vector2(0,8)]),
			PackedColorArray([Color.WHITE]),PackedVector2Array([Vector2.ZERO,Vector2.RIGHT,Vector2.ONE,Vector2.DOWN]),
			PackedInt32Array(),PackedFloat32Array(),base.get_rid())


# A first chart also needs the default antialiased polygon path. Tiny,
# off-screen primitives exercise the real pipeline without opening the graph.
class EdgeSample extends Control:
	func _draw()->void:
		draw_circle(Vector2(4,4),3,Color.WHITE,true,-1,true)
		draw_dashed_line(Vector2.ZERO,Vector2(7,7),Color.WHITE,1.5,2)
		draw_rect(Rect2(1,1,6,6),Color.WHITE,false,1.25,true)
		draw_polyline(PackedVector2Array([Vector2(1,1),Vector2(3,6),Vector2(7,1)]),Color.WHITE,2,true)


func _paper(tile:SubViewport,tex:ImageTexture)->void:
	if OS.has_environment("WINGLESS_CAPTURE_MANAGED") or OS.get_processor_count()<6:return
	for name:String in ["res://formal/ui/h12_paper.gdshader","res://fast/chart.gdshader"]:
		var paint:=ResourceLoader.load(name,"Shader") as Shader
		if paint==null:continue
		_shaders.append(paint)
		var mat:=ShaderMaterial.new()
		mat.shader=paint
		mat.set_shader_parameter("city",tex)
		if name.ends_with("h12_paper.gdshader"):mat.set_shader_parameter("paper",tex)
		var sample:=ColorRect.new()
		sample.size=Vector2(8,8)
		sample.material=mat
		tile.add_child(sample)
	var outline:=EdgeSample.new()
	outline.size=Vector2(8,8)
	tile.add_child(outline)
