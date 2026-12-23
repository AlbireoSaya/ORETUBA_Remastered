extends RefCounted
## A one-call working set of CPU images, private to the opening's picture
## store. The normal service binding and picture verification still run,
## in order, before the store can consume anything. No GPU work on workers.
const Data := preload("res://fast/data.gd")
const FILE := "ot-opening-zh-cn-r01.json"
const SIZE := 19407
const SHA := "fb50fef6086ad1c925d4665333e1286308711ab8371079e3163947d3bf4e4ccd"

class Job extends RefCounted:
	var path:String
	var hash:String
	var size:int
	var extent:Vector2i
	var pixels:Image

var _group:=-1
var _jobs:Array[Job]=[]
var _paths:Dictionary={}

func begin(root:String)->bool:
	if not Thread.is_main_thread() or OS.has_feature("nothreads") or not _jobs.is_empty():
		return false
	var threads:=mini(5,OS.get_processor_count()-2)
	if OS.has_environment("WINGLESS_CAPTURE_MANAGED"):
		threads=mini(threads,2)
	if threads<2 or root.is_empty():return false
	var payload:=Data.bounded(root.path_join(FILE),SIZE,SHA)
	if payload.is_empty():return false
	# The sealed inventory has 40 entries, 37 different PNGs (under
	# 8 MiB RGBA). Modified/localized tables always take the original path.
	var catalog:Dictionary=JSON.parse_string(payload.get_string_from_utf8())
	for row:Dictionary in catalog.rows:
		var hash:String=row.sha256
		var full:=root.path_join("media/"+hash.left(2)+"/"+hash+".png")
		if _paths.has(full):continue
		var item:=Job.new()
		item.path=full
		item.hash=hash
		item.size=int(row.bytes)
		item.extent=Vector2i(int(row.raster_size[0]),int(row.raster_size[1]))
		_jobs.append(item)
		_paths[full]=item
	_group=WorkerThreadPool.add_group_task(_decode,_jobs.size(),threads,true,"Opening caption decode")
	return _group>=0

func _decode(index:int)->void:
	var job:=_jobs[index]
	var encoded:=Data.bounded(job.path,job.size,job.hash)
	if encoded.is_empty():return
	var image:=Image.new()
	if image.load_png_from_buffer(encoded)==OK and image.get_size()==job.extent:
		job.pixels=image

func _join()->void:
	if _group>=0:
		WorkerThreadPool.wait_for_group_task_completion(_group)
		_group=-1

func verified_image(part:Dictionary)->Image:
	if not Thread.is_main_thread():return null
	var job:Job=_paths.get(part.get("path",""))
	if job==null or part.get("sha256")!=job.hash or part.get("bytes")!=job.size:return null
	var wh:Variant=part.get("raster_size")
	if not wh is Array or wh.size()!=2 or wh[0]!=job.extent.x or wh[1]!=job.extent.y:return null
	return take(job.path)

func take(path:String)->Image:
	if not Thread.is_main_thread() or not _paths.has(path):return null
	_join()
	var job:Job=_paths.get(path)
	if job==null:return null
	_paths.erase(path)
	var image:=job.pixels
	job.pixels=null
	return image

func finish()->void:
	_join()
	_paths.clear()
	_jobs.clear()
