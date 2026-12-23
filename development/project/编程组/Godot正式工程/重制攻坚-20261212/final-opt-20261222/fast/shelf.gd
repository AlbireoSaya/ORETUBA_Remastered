extends Node
## Side-route scripts cost several frames at the first scene but have no
## per-save state. Load at most one at a time, only when the title is idle.
## Keep no route instance and no references to profiles, layers or sounds.
const ROUTES:=@ROUTES@
const PARENTS:=@PARENTS@
static var _issued:Dictionary={}
var _loaded:Dictionary={}
var _at:=0
var _work:=""
var _wait:=0.0


static func start(player:Node)->void:
	if DisplayServer.get_name()!="Windows" or OS.has_feature("nothreads") \
			or not OS.has_feature("template") or OS.get_processor_count()<6 \
			or OS.has_environment("WINGLESS_CAPTURE_MANAGED") or player.has_node("RouteScripts"):
		return
	var available:=int(OS.get_memory_info().get("available",-1))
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
	var free:=int(OS.get_memory_info().get("available",-1))
	if free>=0 and free<1024*1048576:
		set_process(false)
		return
	if ResourceLoader.load_threaded_request(file,"GDScript",false)==OK:
		_issued[file]=true
		if PARENTS.has(file):_issued[PARENTS[file]]=true
		_work=file


func _collect()->void:
	if ResourceLoader.load_threaded_get_status(_work)!=ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		var script:=ResourceLoader.load_threaded_get(_work) as Script
		if script!=null and script.resource_path==_work and script.can_instantiate():
			_loaded[_work]=script
	_issued.erase(_work)
	if PARENTS.has(_work):_issued.erase(PARENTS[_work])
	_work=""


func _exit_tree()->void:
	if not _work.is_empty():_collect()
