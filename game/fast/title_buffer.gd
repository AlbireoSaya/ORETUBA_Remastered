extends Node
## One short-lived owner. It cannot accept choices, create a story visit,
## draw a game scene, play audio, load a save or take input.
const Backgrounds=preload("res://formal/ot_opening_background_decode.gd")
const Resources=preload("res://fast/pressure.gd")
const Paths=preload("res://formal/data_paths.gd")
const KEY:=&"wingless_opening_preflight"
var _root:=""
var _worker:Thread
var _images:={}
var _catalog
var _adopted:=false
var _expires:=0
var _active:=false
var _next:=0
var _preparing:=false

static func try_start(boot:Node)->void:
	if OS.has_feature("nothreads") or OS.get_processor_count()<4 or OS.has_environment("WINGLESS_CAPTURE_MANAGED"):return
	if boot.has_node("TitleBuffer") or not _space():return
	var task:=new()
	task.name="TitleBuffer"
	boot.add_child(task)

static func _space()->bool:
	var free:=Resources.headroom()
	return free<0 or free>=1536*1048576

func _ready()->void:
	_root=Paths.root().simplify_path()
	_expires=Time.get_ticks_msec()+30000
	_worker=Thread.new()
	if _worker.start(Backgrounds.initial_pictures.bind(_root),Thread.PRIORITY_LOW)!=OK:
		_worker=null

func _process(_dt:float)->void:
	if _worker!=null:
		if _worker.is_alive():return
		_images=_worker.wait_to_finish()
		_worker=null
	var now:=Time.get_ticks_msec()
	if now<_next:return
	var host:=get_tree().current_scene
	if now>_expires:
		_retire()
		return
	if host==null or host.scene_file_path!="res://formal/player.tscn" or not host._title_data_initialized:return
	if _active:
		# Do not release an approaching opening during its first source actions.
		if not _catalog.has_meta(KEY) or host._presentation._catalog!=_catalog or (host._playing and host._current_product!="main") or not _space():
			_retire()
		else:_next=now+500
		return
	if not host._available or not host._presentation_is_full or host._playing or not _space() or host._presentation._catalog.root.simplify_path()!=_root:
		_retire()
		return
	_catalog=host._presentation._catalog
	if not _adopted:
		if _catalog._pictures==null:
			_retire()
			return
		if not _images.is_empty() and _catalog._pictures._first_images.is_empty():
			_catalog._pictures._first_images=_images
			_adopted=true
		_images={}
	var win:=get_window()
	if not win.has_meta(&"wingless_maker"):
		# A skipped logo never waits for the preflight. Decoded pictures
		# still go through the store's normal identity and raster checks.
		if _adopted and _catalog._pictures._first_images.size()>0:
			_next=now+350
			return
		_retire()
		return
	var logo=win.get_meta(&"wingless_maker")
	if logo._leaving or logo._movie.stream_position<10.04:return
	if logo._movie.stream_position>11.60 or now-logo._entered>11600:return
	if _preparing:return
	_preparing=true
	var warm=load("res://formal/ot_opening_source_wait.gd")
	if warm!=null and warm.reserve(_catalog):
		_active=true
		_expires=Time.get_ticks_msec()+90000
		_next=now+400
	else:_retire()

func _retire()->void:
	set_process(false)
	if is_instance_valid(_catalog):
		if _active and _catalog.has_meta(KEY):_catalog.remove_meta(KEY)
		if _adopted and _catalog._pictures!=null:_catalog._pictures._first_images={}
	_catalog=null
	_images={}
	queue_free()

func _exit_tree()->void:
	if _worker!=null:
		_worker.wait_to_finish()
		_worker=null
