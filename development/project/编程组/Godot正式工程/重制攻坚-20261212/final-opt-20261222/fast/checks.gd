extends RefCounted
## A single synchronous restoration owns a short queue of new reads.
## Speculation accesses only canonical object paths already admitted by the
## scene index. It cannot select a row, update the texture cache or claim
## success from a previous restoration.
const Art:=preload("res://fast/art.gd")
const MAX_FILES:=192
const MAX_ACTIVE:=5
const MIB:=1048576
var _scope:Dictionary
var _root:=""
var _paths:Array[String]=[]
var _at:=0
var _limit:=0
var _queued:={}
var _done:={}
var hits:=0
var started:=0


class Check extends RefCounted:
	var file:String
	var info:Array
	var job:int
	var good:=false

	func run()->void:
		good=Art.verified(file,info,true)


func _open(root:String,checked:Dictionary,workers:int)->bool:
	if workers<=0 or not Thread.is_main_thread() or root.is_empty() or not _root.is_empty() or OS.has_feature("nothreads"):return false
	_root=root
	_scope=checked
	var free:=int(OS.get_memory_info().get("available",-1))
	if free>=0 and free<384*MIB:return false
	_limit=mini(2 if Art._capture else MAX_ACTIVE,maxi(1,OS.get_processor_count()/2))
	return _limit>=2


func begin(root:String,ordered:Array,checked:Dictionary,workers:int)->void:
	if ordered.size()<4 or not _open(root,checked,workers):return
	var seen:={}
	for triple:Array in ordered:
		var row:Dictionary=triple[2]
		if row.get("gate_policy",{}).get("kind")!="exact_original_dispatch":continue
		var rendition:Dictionary=row.rendition
		if rendition.get("operation") not in ["file","replace_rgba"] or rendition.get("binding_provider") not in ["r09","exact-source-art-gap-r01"]:continue
		for part:Dictionary in rendition.parts:
			var k:String=part.sha256
			if seen.has(k) or k.length()!=64:continue
			if part.path!="objects/%s/%s.png"%[k.left(2),k]:continue
			seen[k]=true
			var path:=root.path_join(part.path)
			if not checked.has(path):_paths.append(path)
			if _paths.size()>=MAX_FILES:break
		if _paths.size()>=MAX_FILES:break
	_prime()


## Only consider the exact selections returned by the native OTV gate.
## The caller keeps ownership of their order and all diagnostic messages.
func begin_parts(root:String,parts:Array,checked:Dictionary,workers:int)->void:
	if parts.size()<4 or not _open(root,checked,workers):return
	var seen:={}
	for part:Variant in parts:
		if not part is Dictionary:continue
		var key:Variant=part.get("sha256")
		if not key is String or key.length()!=64 or seen.has(key):continue
		if part.get("path")!="objects/%s/%s.png"%[key.left(2),key]:continue
		var file:=root.path_join(part.path)
		seen[key]=true
		if checked.has(file) or Art._running.has(file) or Art._resident.has(file) or Art._wire.has(file):continue
		_paths.append(file)
		if _paths.size()>=MAX_FILES:break
	_prime()


func _prime()->void:
	if _paths.size()<4:
		_paths.clear()
		return
	_fill()


func _fill()->void:
	while _queued.size()<_limit and _at<_paths.size():
		var path:=_paths[_at]
		_at+=1
		if _scope.has(path):continue
		var row:=Art.info(path)
		if row.is_empty() or row[8]!=0 or row[4]>12*MIB:continue
		var task:=Check.new()
		task.file=path
		task.info=row
		# A waiting restore depends on these short reads. Avoid queueing
		# them behind speculative WebP decodes from unrelated pictures.
		task.job=WorkerThreadPool.add_task(task.run,true,"Current picture check")
		if task.job>=0:
			_queued[path]=task
			started+=1


func _take(path:String)->void:
	var item:Check=_queued[path]
	_queued.erase(path)
	if WorkerThreadPool.wait_for_task_completion(item.job)==OK and item.good:
		_done[path]=item.info


func verified(path:String,row:Array,checked:Dictionary,renew:=true)->bool:
	if not _root.is_empty() and is_same(_scope,checked):
		if _queued.has(path):_take(path)
		if _at<_paths.size():
			for k:String in _queued.keys():
				if WorkerThreadPool.is_task_completed(_queued[k].job):_take(k)
			_fill()
		if _done.has(path) and is_same(_done[path],row):
			_done.erase(path)
			hits+=1
			return true
	# An unpredicted file, a missed read or a different owner always takes
	# the direct path, including a fresh read of the donor of any patch.
	return Art.verified(path,row,renew)


func close()->void:
	for item:Check in _queued.values():
		WorkerThreadPool.wait_for_task_completion(item.job)
	_queued.clear()
	_done.clear()
	_paths.clear()
	_scope={}
	_at=0
	_root=""
	_limit=0
