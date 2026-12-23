extends RefCounted
## The route already owns the four plans for the duration of a session.
## Decode independent tables concurrently. Keep nothing after transfer.
const Ledger=preload("res://fast/ledger.gd")
const TABLES:=["formal_data/stage-program.candidate.json","formal_data/character-program.candidate.json",
	"formal_data/presentation-otv-bgm-program-v1.json","formal_data/presentation-otv-se-program-v1.json"]
var _path:=""
var _job:=-1
var _value:Variant
var _pin:=""
var _key:=""
var _audio:=false


static func policy()->int:
	if not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count()<4:return 0
	var free:=int(OS.get_memory_info().get("available",-1))
	if free<1024*1048576 or OS.has_environment("WINGLESS_CAPTURE_MANAGED"):
		return 0 if free>=0 and free<512*1048576 else 1
	return 2


func begin(path:String,mode:int)->void:
	if mode==0 or not Thread.is_main_thread() or not _path.is_empty():return
	var pos:=path.rfind("/formal_data/")
	if pos<=0:return
	_key=path.substr(pos+1)
	if not _key in TABLES:return
	_audio=_key in [TABLES[2],TABLES[3]]
	if _audio and (mode==1 or OS.get_processor_count()<6):return
	var row:Array=Ledger.ROWS.get(_key,[])
	if row.size()!=5 or row[3]>8*1048576:return
	_path=path
	_pin=row[0]
	_job=WorkerThreadPool.add_task(_decode.bind(row),false,"Misaki stage table")


func _decode(row:Array)->void:
	_value=Ledger._fetch(row)
	if _audio and _value is Dictionary:Ledger.seal(_value)


func join()->void:
	if _job>=0:
		if WorkerThreadPool.wait_for_task_completion(_job)!=OK:_value=null
		_job=-1


func take(path:String)->Variant:
	join()
	if path==_path and _value is Dictionary and _pin==Ledger.ROWS[_key][0]:
		if Ledger.Archive.get_sha256(path)==_pin:
			var table:Dictionary=_value
			_value=null
			return table
	_value=null
	return Ledger.document(path)
