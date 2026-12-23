extends RefCounted
## Short-lived OTV scene preflight. Paths and cues belong to the main
## catalog. Workers only inspect exact compressed bytes and RIFF metadata.
const Pcm:=preload("res://formal/otv_pcm_preflight.gd")
var _issued:={}
var _tasks:Array[Request]=[]
var _group:=-1
var _closed:=false
var hits:=0


class Request extends RefCounted:
	var path:String
	var row:Dictionary
	var frames:int
	var length:int
	var ok:=false


func _add(catalog,plan,scene:String,music:bool)->void:
	if plan==null or not plan.scenes.has(scene):return
	for rec:Dictionary in plan.scenes[scene].rows:
		var args:Dictionary=rec.action.args
		if args.operation!="play":continue
		var key:=str(int(args.cue))
		if not plan.tracks.has(key):continue
		var track:Dictionary=plan.tracks[key]
		var uri:String=track.get("file" if music else "path","")
		var frames:=int(track.get("frames" if music else "effective_frames",0))
		if uri.is_empty() or _issued.has(uri) or frames<=0:continue
		var path:String=catalog.physical_path(uri)
		var info:=Pcm.FastData.wave_info(path)
		if info.is_empty() or info[1]>32*1048576:continue
		var request:=Request.new()
		request.path=path
		request.length=info[1]
		request.frames=frames
		request.row=track.duplicate(true)
		_issued[uri]=request
		_tasks.append(request)


func begin(catalog,scene:String,bgm,se)->void:
	if catalog==null or _closed or _group>=0 or not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count()<4:return
	_add(catalog,bgm,scene,true)
	_add(catalog,se,scene,false)
	if _tasks.is_empty():return
	var free:=int(OS.get_memory_info().get("available",-1))
	if free>=0 and free<384*1048576:return
	var workers:=mini(3,OS.get_processor_count()/3)
	if OS.has_environment("WINGLESS_CAPTURE_MANAGED"):workers=1
	_group=WorkerThreadPool.add_group_task(_check,_tasks.size(),mini(workers,_tasks.size()),false,"Misaki audio preflight")


func _check(index:int)->void:
	var task:=_tasks[index]
	task.ok=Pcm.matches_path(task.path,task.row,task.frames)


func finish()->void:
	if _group>=0:
		WorkerThreadPool.wait_for_group_task_completion(_group)
		_group=-1
	_closed=true


func available(catalog,track:Dictionary,music:bool)->bool:
	if not _closed or catalog==null:return false
	var uri:String=track.get("file" if music else "path","")
	var record:Request=_issued.get(uri)
	if record==null or not record.ok or track!=record.row:return false
	var count:=int(track.get("frames" if music else "effective_frames",0))
	if count!=record.frames or catalog.physical_path(uri)!=record.path or FileAccess.get_size(record.path+".zst")!=record.length:return false
	_issued.erase(uri)
	hits+=1
	return true
