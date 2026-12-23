extends Node
## Speculative CPU decodes for the confirmed chapter directory. The caller
## still admits every picture, checks the actual files and creates the upload.
## No worker sees an input event, stage, profile or Texture2D.
const Art:=preload("res://fast/art.gd")
const Data:=preload("res://fast/data.gd")
const Pressure:=preload("res://fast/pressure.gd")
const FOLDERS:=["image-library","gallery-catalog","portrait-reuse"]
const MIB:=1048576
const TIMEOUT:=12000
static var _table:Dictionary
static var _offer:WeakRef
var _jobs:Dictionary={}
var _queue:Array=[]
var _drain:Array=[]
var _budget:=0
var _parallel:=0
var _at:=0
var _root:=""
var _chapter:=""
var _deadline:=0
var _committed:=false
var _bytes:=0
var counts:={"began":0,"started":0,"picked":0,"completed":0,"dropped":0,"peak":0}


func _ready()->void:
	set_process(false)


static func _load()->void:
	if _table.is_empty() and Data.Pins.TABLES.has("arrivals"):
		_table=Data.table("arrivals")


func prepare(chapter:String,root:String)->void:
	if not Thread.is_main_thread():return
	discard()
	if not is_inside_tree() or chapter.is_empty() or Art._capture or OS.has_feature("nothreads"):return
	var cpu:=OS.get_processor_count()
	if cpu<4 or not OS.has_feature("template"):return
	var free:=Pressure.headroom()
	if free<1024*MIB:return
	_load()
	var keys:Variant=_table.get(chapter)
	if not keys is Array or keys.is_empty() or keys.size()>12:return
	_root=root.simplify_path()
	if _root!=OS.get_executable_path().get_base_dir().path_join("formal_data").simplify_path():return
	_chapter=chapter
	_parallel=mini(4,maxi(1,cpu/3))
	_budget=(112 if free>=4096*MIB else (64 if free>=2048*MIB else 32))*MIB
	_queue=keys
	_deadline=Time.get_ticks_msec()+TIMEOUT
	counts.began+=1
	set_process(true)
	_issue()


func _issue()->void:
	var live:=_drain.size()+Art._running.size()
	for item:Variant in _jobs.values():
		if not WorkerThreadPool.is_task_completed(item.id):live+=1
	while live<_parallel and _at<_queue.size():
		var key:Variant=_queue[_at]
		_at+=1
		if not key is String or key.length()!=64 or not key.is_valid_hex_number(false):continue
		var row:Array=Art._table.get(key,[])
		if row.size()<9 or int(row[8]) not in [0,1,2]:continue
		var path:=_root.path_join(FOLDERS[int(row[8])]).path_join("objects").path_join(key.left(2)).path_join(key+".png")
		if _jobs.has(path) or Art._resident.has(path) or Art._running.has(path) or not is_same(row,Art.info(path)):continue
		var pixels:=int(row[1])*int(row[2])*4
		if pixels<65536 or pixels>48*MIB or (int(row[4])<24576 and row[6]==""):continue
		# Count the donor's scratch as well for patches, even when a worker
		# can take a COW reference to the already admitted base picture.
		var cost:=pixels+(pixels if row[6]!="" else 0)
		if _bytes+cost+Art._budget>_budget:continue
		var task:=Art.DecodeTask.new()
		task.path=path
		task.row=row
		task.cost=cost
		if row[6]!="":task.prepared=Art.cached_image(Art._parent(path,row[6]))
		task.id=WorkerThreadPool.add_task(Art._work.bind(task),false,"Prepare chapter picture")
		if task.id<0:continue
		_jobs[path]=task
		_bytes+=cost
		counts.peak=maxi(counts.peak,_bytes)
		counts.started+=1
		live+=1


func admit(chapter:String)->void:
	if _committed or _chapter.is_empty() or _chapter!=chapter or Time.get_ticks_msec()>=_deadline:
		discard()
		return
	_committed=true
	_offer=weakref(self)


static func _owner()->Variant:
	if not Thread.is_main_thread() or _offer==null:return null
	var owner:Variant=_offer.get_ref()
	return owner if owner!=null and owner._committed else null


static func staged(path:String)->bool:
	var owner:Variant=_owner()
	return owner!=null and owner._jobs.has(path)


static func warm(path:String,batch:=false)->bool:
	if staged(path):return false
	return Art.warm(path,batch)


static func decode(path:String)->Image:
	var owner:Variant=_owner()
	if owner!=null and not Art._resident.has(path) and not Art._running.has(path):
		owner._transfer(path)
	return Art.decode(path)


func _transfer(path:String)->void:
	var item:Art.DecodeTask=_jobs.get(path)
	if item==null or item.path!=path or not is_same(Art.info(path),item.row):return
	# Hand the exact task to the ordinary demand path. It owns the single
	# wait, packet promotion, byte accounting, validation and COW copy.
	_jobs.erase(path)
	_bytes-=item.cost
	counts.picked+=1
	if WorkerThreadPool.is_task_completed(item.id):counts.completed+=1
	Art._running[path]=item
	Art._budget+=item.cost
	Art._stats.started+=1


func discard()->void:
	if _offer!=null and _offer.get_ref()==self:_offer=null
	_committed=false
	_chapter=""
	_queue=[]
	_at=0
	for task:Art.DecodeTask in _jobs.values():
		_drain.append(task)
		counts.dropped+=1
	_jobs.clear()
	_reap(false)
	set_process(not _drain.is_empty())


func _reap(force:bool)->void:
	for i in range(_drain.size()-1,-1,-1):
		var task:Art.DecodeTask=_drain[i]
		if force or WorkerThreadPool.is_task_completed(task.id):
			WorkerThreadPool.wait_for_task_completion(task.id)
			_bytes-=task.cost
			_drain.remove_at(i)


func _process(_delta:float)->void:
	_reap(false)
	if _chapter.is_empty():
		if _drain.is_empty():set_process(false)
		return
	if Time.get_ticks_msec()>=_deadline:
		discard()
		return
	if _at<_queue.size():_issue()


func _exit_tree()->void:
	discard()
	_reap(true)
