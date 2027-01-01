extends Node
## Side-route scripts cost several frames at the first scene but have no
## per-save state. Load at most one at a time, only when the title is idle.
## Keep no route instance and no references to profiles, layers or sounds.
const ROUTES:=["res://formal/ui/gallery.gd","res://formal/prelude_opening.gd","res://formal/prelude_directory_checkpoint.gd","res://formal/flow_guide_run.gd","res://formal/ota_notice_view.gd","res://formal/r24_stage.gd","res://formal/np_r10_presentation.gd","res://formal/np_r10_audio.gd","res://formal/otr_visual_live_presentation.gd","res://formal/ota_original_stage.gd", "res://formal/otv_route_owner.gd", "res://candidate_stage_02.gd", "res://candidate_stage_03.gd", "res://candidate_stage_p01.gd", "res://candidate_stage_p020304.gd", "res://candidate_stage_buru01.gd", "res://candidate_stage_buru234.gd", "res://candidate_stage_p04zoom.gd", "res://candidate_stage_p04trans69.gd", "res://candidate_stage_03fill.gd", "res://candidate_stage_staff.gd"]
const PARENTS:={"res://candidate_stage_02.gd": "res://prelude_stage02_next.gd", "res://candidate_stage_03.gd": "res://prelude_stage_03.gd", "res://candidate_stage_p01.gd": "res://prelude_stage_p01.gd", "res://candidate_stage_p020304.gd": "res://prelude_stage_chapters_wide.gd", "res://candidate_stage_buru01.gd": "res://prelude_stage_r03.gd", "res://candidate_stage_buru234.gd": "res://prelude_stage_buru234_paper.gd", "res://candidate_stage_p04zoom.gd": "res://prelude_stage_zoom.gd", "res://candidate_stage_p04trans69.gd": "res://prelude_stage_trans69.gd", "res://candidate_stage_03fill.gd": "res://prelude_stage_03_fill.gd", "res://candidate_stage_staff.gd": "res://prelude_stage_staff.gd"}
static var _issued:Dictionary={}
static var _pending:Dictionary={}
static var _classes:Dictionary={}

# A synchronous click must consume the same request. A task started by
# another owner stays with that owner. No instances are kept across games.
static func obtain(file:String)->GDScript:
	if not Thread.is_main_thread() or file not in ROUTES:return null
	if _classes.has(file):return _classes[file]
	var ticket:WeakRef=_pending.get(file)
	var script:GDScript
	if ticket!=null:
		var shelf:Variant=ticket.get_ref()
		if is_instance_valid(shelf) and shelf._work==file:
			shelf._collect()
			script=shelf._loaded.get(file)
	if script==null:script=ResourceLoader.load(file,"GDScript") as GDScript
	if script==null or script.resource_path!=file or not script.can_instantiate():return null
	_classes[file]=script
	return script

var _loaded:Dictionary={}
var _at:=0
var _work:=""
var _wait:=0.0


static func start(player:Node)->void:
	if DisplayServer.get_name()!="Windows" or OS.has_feature("nothreads") \
			or not OS.has_feature("template") or OS.get_processor_count()<6 \
			or OS.has_environment("WINGLESS_CAPTURE_MANAGED") or player.has_node("RouteScripts"):
		return
	var available:=preload("res://fast/pressure.gd").headroom()
	if available>=0 and available<1536*1048576:return
	var shelf:=new()
	shelf.name="RouteScripts"
	player.add_child(shelf)


func _process(delta:float)->void:
	if not _work.is_empty():
		if ResourceLoader.load_threaded_get_status(_work)==ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return
		_collect()
	if _at>=ROUTES.size():
		set_process(false)
		return
	_wait-=delta
	if _wait>0.0:return
	var player:=get_parent()
	if not player._available or player._playing or not player._opening_handoff.is_empty():
		_wait=1.0
		return
	var file:String=ROUTES[_at]
	_at+=1
	if _issued.has(file) or ResourceLoader.has_cached(file):return
	var free:=preload("res://fast/pressure.gd").headroom()
	if free>=0 and free<1024*1048576:
		set_process(false)
		return
	if ResourceLoader.load_threaded_request(file,"GDScript",false)==OK:
		_issued[file]=true
		_pending[file]=weakref(self)
		if PARENTS.has(file):_issued[PARENTS[file]]=true
		_work=file


func _collect()->void:
	if ResourceLoader.load_threaded_get_status(_work)!=ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		var script:=ResourceLoader.load_threaded_get(_work) as Script
		if script!=null and script.resource_path==_work and script.can_instantiate():
			_loaded[_work]=script
	_issued.erase(_work)
	_pending.erase(_work)
	if PARENTS.has(_work):_issued.erase(PARENTS[_work])
	_work=""


func _exit_tree()->void:
	if not _work.is_empty():_collect()


## Use idle title draws for the existing reader, transition and clip shaders.
## One variant per frame. Never defer an input or force the display to swap.
const STORY_PROGRAMS:=["res://r40/reading/reader.gdshader","res://ot_transition_basics.gdshader",
	"res://ot_transition_approx.gdshader","res://fast/clip.gdshader"]


func _ready()->void:
	# A one-file reservation belongs to WinglessBoot, which has no Player state.
	if _at>=ROUTES.size():return
	_prepare_story.call_deferred()


func _prepare_story()->void:
	for path:String in STORY_PROGRAMS:
		if not is_inside_tree():return
		var player:=get_parent()
		if not player._available or player._playing or not player._opening_handoff.is_empty() or player._has_pending_main_start():return
		var shader:=ResourceLoader.load(path,"Shader") as Shader
		if shader==null:continue
		_loaded[path]=shader
		var tile:=SubViewport.new()
		tile.size=Vector2i(8,8)
		tile.gui_disable_input=true
		tile.disable_3d=true
		tile.transparent_bg=true
		tile.render_target_update_mode=SubViewport.UPDATE_ONCE
		var image:=Image.create_empty(8,8,false,Image.FORMAT_RGBA8)
		image.fill(Color(0.25,0.25,0.25,1.0))
		var tex:=ImageTexture.create_from_image(image)
		var mat:=ShaderMaterial.new()
		mat.shader=shader
		if path.begins_with("res://ot_transition_"):
			for key:String in ["old_page","new_page","index_mask"]:mat.set_shader_parameter(key,tex)
		var item:=TextureRect.new()
		item.texture=tex
		item.size=Vector2(8,8)
		item.material=mat
		tile.add_child(item)
		add_child(tile)
		RenderingServer.frame_post_draw.connect(tile.queue_free,CONNECT_ONE_SHOT)
		await RenderingServer.frame_post_draw
		if not is_inside_tree():return
		await get_tree().process_frame


static func reserve(boot:Node, file:String)->void:
	if boot==null or not Thread.is_main_thread() or not boot.is_inside_tree():return
	if file not in ["res://formal/ui/gallery.gd","res://formal/prelude_opening.gd","res://formal/flow_guide_run.gd"]:return
	if _classes.has(file) or _issued.has(file) or ResourceLoader.has_cached(file):return
	if OS.has_feature("nothreads") or OS.get_processor_count()<4 or OS.has_environment("WINGLESS_CAPTURE_MANAGED"):return
	var free:=preload("res://fast/pressure.gd").headroom()
	if free>=0 and free<1024*1048576:return
	if ResourceLoader.load_threaded_request(file,"GDScript",false)!=OK:return
	var ticket:=new()
	ticket._at=ROUTES.size()
	ticket._work=file
	_issued[file]=true
	_pending[file]=weakref(ticket)
	boot.add_child(ticket)
