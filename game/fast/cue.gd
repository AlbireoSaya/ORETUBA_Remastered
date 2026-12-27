extends RefCounted
## One pending song per live OTV presentation. Scene, mixer, fade and seek
## state never enter the worker. A stream is handed off once, after a join
## and a fresh check of the physical input. There is no global stream cache.
const Data:=preload("res://fast/data.gd")
const Pressure:=preload("res://fast/pressure.gd")
const MIB:=1048576
const LIMIT:=40*MIB
var _pending:Song
var _desired:Song
var _job:=-1
var started:=0
var served:=0
var late:=0
var retired:=0
var rejected:=0
var standby_bytes:=0
var peak_bytes:=0

class Song extends RefCounted:
	var path:String
	var key:String
	var info:Array
	var stream:AudioStreamWAV
	func prepare()->void:
		# This is a new, private WAV. The player and loop fields are
		# exclusively assigned later by the presentation on the main thread.
		stream=Data.playback_stream(Data.pcm_packet(path+".zst",info,key))


func schedule(catalog,plan,scene:String,completed:Dictionary)->void:
	if not Thread.is_main_thread():return
	if catalog==null or plan==null or not plan.scenes.has(scene):
		discard()
		return
	for rec:Dictionary in plan.scenes[scene].rows:
		var action:Dictionary=rec.action
		if completed.has(action.id) or action.args.operation!="play":continue
		var track:Dictionary=plan.tracks.get(str(int(action.args.cue)),{})
		if track.is_empty():break
		var path:String=catalog.physical_path(track.file)
		if _desired!=null and _desired.path==path and _desired.key==track.sha256:return
		var row:=Data.wave_info(path)
		if row.size()!=8 or row[5]!=16 or row[0]<46 or row[0]>LIMIT or row[1]<1 or row[1]>32*MIB \
				or int(track.bytes)!=int(row[0]) or path.get_file().get_basename()!=track.sha256 \
				or int(track.frames)!=int(row[6]) or int(track.channels)!=int(row[3]) or int(track.sample_rate)!=int(row[4]):break
		if OS.has_feature("nothreads") or OS.get_processor_count()<4 or not ClassDB.class_exists(&"WinglessRaster"):break
		var next:=Song.new()
		next.path=path
		next.key=track.sha256
		next.info=row.duplicate()
		_desired=next
		poll()
		return
	discard()


func _join()->void:
	if _job>=0:
		WorkerThreadPool.wait_for_task_completion(_job)
		_job=-1


func _drop()->void:
	_pending=null
	standby_bytes=0


func poll()->void:
	if _desired==_pending:return
	if _pending!=null:
		if _job>=0 and not WorkerThreadPool.is_task_completed(_job):return
		_join()
		retired+=1
		_drop()
	if _desired==null:return
	var floor_bytes:=(1024 if OS.has_environment("WINGLESS_CAPTURE_MANAGED") else 512)*MIB
	if Pressure.headroom()<floor_bytes+int(_desired.info[0])*3+int(_desired.info[1]):
		_desired=null
		return
	_pending=_desired
	_job=WorkerThreadPool.add_task(_pending.prepare,false,"OTV next soundtrack")
	if _job<0:
		_desired=null
		_drop()
		return
	started+=1
	standby_bytes=int(_pending.info[0])
	peak_bytes=maxi(peak_bytes,standby_bytes)


func take(path:String,row:Array)->AudioStreamWAV:
	if _desired==null or _desired.path!=path or _desired.info!=row:return Data.wave(path)
	if _pending!=_desired:
		_desired=null
		return Data.wave(path)
	var current:=_pending
	_desired=null
	# Read and validate the actual encoded file again. Metadata and size
	# alone would admit an in-place edit made between staging and playback.
	var good:=not Data.wave_header(path,row).is_empty()
	if _job>=0 and not WorkerThreadPool.is_task_completed(_job):late+=1
	_join()
	_drop()
	if not good:
		rejected+=1
		return null
	if current.stream==null:return Data.wave(path)
	served+=1
	return current.stream


func discard()->void:
	_desired=null
	poll()


func close()->void:
	_desired=null
	if _pending!=null:
		_join()
		retired+=1
		_drop()


func _notification(what:int)->void:
	# At zero references we can no longer call close() on self. Join the
	# worker directly before the engine releases the remaining Song fields.
	if what==NOTIFICATION_PREDELETE and _job>=0:
		WorkerThreadPool.wait_for_task_completion(_job)
