extends RefCounted
## Per-request stage file, independent of both the actor decoder and the
## execution store. The registry and adapter still perform their own checks.
const Data:=preload("res://fast/data.gd")
const REGISTRY:="@REG@"
const MANIFEST:=@MANIFEST@
const ROWS:=@ROWS@
var path:=""
var pin:=""
var _task:=-1
var _registration:Dictionary={}
var _stage:Dictionary={}


func begin(source:String,expected:String)->void:
	if _task>=0 or not path.is_empty():return
	path=source
	pin=expected
	_task=WorkerThreadPool.add_task(_parse,false,"Prelude stage instructions")


func _parse()->void:
	var size:=FileAccess.get_size(path)
	if size<1 or size>2*1048576:return
	var raw:=Data.bounded(path,size,pin)
	if raw.is_empty():return
	var parsed:Variant=JSON.parse_string(raw.get_string_from_utf8())
	if parsed is Dictionary and parsed.get("schema")=="prelude-source-stage-program/1":
		_registration=parsed
		# The running adapter must be free to change its rows without
		# touching the matching scene's step bindings or source receipts.
		_stage=parsed.duplicate(true)


func join()->void:
	if _task<0:return
	if WorkerThreadPool.wait_for_task_completion(_task)!=OK:
		_registration={}
		_stage={}
	_task=-1


func registration(file:String,expected:String)->Variant:
	join()
	if path!=file or pin!=expected or _registration.is_empty() or Data.document_sha(file)!=expected:return null
	var result:=_registration
	_registration={}
	return result


func stage(file:String)->Variant:
	if _task>=0 or not _registration.is_empty() or path!=file or _stage.is_empty() or Data.document_sha(file)!=pin:return null
	var result:=_stage
	_stage={}
	return result


static func read(file:String,ready:RefCounted=null)->Variant:
	if ready!=null:
		var prepared:Variant=ready.stage(file)
		if prepared!=null:return prepared
	return JSON.parse_string(FileAccess.get_file_as_string(file))
