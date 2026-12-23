extends RefCounted
## Overlap immutable lookup decoding with the device checks and the shell's
## independent adapter loads. All cursor and stage initialization stays on the
## caller thread. The installed tables are still checked against current files
## on every use, even immediately after these workers finish.
const Ledger:=preload("res://fast/ledger.gd")
const AudioTable:=preload("res://formal/prelude_audio_admitted_catalog.gd")
const ADAPTERS:=["res://prelude_stage_r03.gd", "res://prelude_stage_buru234_paper.gd", "res://prelude_stage_p01.gd", "res://prelude_stage_chapters_wide.gd", "res://prelude_stage_zoom.gd", "res://prelude_stage_trans69.gd", "res://prelude_stage02_next.gd", "res://prelude_stage_03.gd", "res://prelude_stage_03_fill.gd", "res://prelude_stage_staff.gd"]
static var _scripts:Dictionary={}
var _pending:Array[String]=[]
var _pictures:={}
var _sound:={}
var _workers:Array[int]=[]
const RESERVE:=384*1048576


func begin(opening:String,finish:String,full:bool)->void:
	if not Thread.is_main_thread() or OS.has_feature("nothreads"):return
	var available:=preload("res://fast/pressure.gd").headroom()
	var cpus:=OS.get_processor_count()
	if cpus<4 or (available>=0 and available<RESERVE):return
	if Ledger._artwork.is_empty():
		var id:=WorkerThreadPool.add_task(_read_pictures,false,"Prelude picture map")
		if id>=0:_workers.append(id)
	if full and AudioTable._accepted.is_empty() and AudioTable._score.is_empty():
		var binding:=finish.path_join("prelude-chapter-audio-bindings-r01.json")
		if FileAccess.file_exists(binding):
			var id:=WorkerThreadPool.add_task(_read_sound.bind(opening,binding),false,"Prelude sound index")
			if id>=0:_workers.append(id)
	if not OS.has_feature("template") or cpus<6 or OS.has_environment("WINGLESS_CAPTURE_MANAGED"):return
	for name:String in ADAPTERS:
		if _scripts.has(name) or preload("res://fast/shelf.gd")._issued.has(name) or ResourceLoader.has_cached(name):continue
		if ResourceLoader.load_threaded_request(name,"GDScript",false)==OK:
			_pending.append(name)


func _read_sound(opening:String,binding:String)->void:
	var tables:=AudioTable.load_current(opening.path_join("audio-program.jsonl"),opening.path_join("voice-roles.json"),binding,true)
	if not tables.is_empty():
		Ledger.seal(tables)
		_sound=tables


func _read_pictures()->void:
	var table:Variant=Ledger._fetch(Ledger.ROWS[Ledger.MAPPING])
	if table is Dictionary and not table.is_empty():
		Ledger.seal(table)
		_pictures=table


func finish()->void:
	for id:int in _workers:WorkerThreadPool.wait_for_task_completion(id)
	_workers.clear()
	if Ledger._artwork.is_empty() and not _pictures.is_empty():Ledger._artwork=_pictures
	if AudioTable._accepted.is_empty() and AudioTable._score.is_empty() and not _sound.is_empty():
		if _sound.has("reader"):AudioTable._score=_sound
		else:AudioTable._accepted=_sound
	for name:String in _pending:
		if ResourceLoader.load_threaded_get_status(name)!=ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
			var script:=ResourceLoader.load_threaded_get(name) as Script
			if script!=null and script.resource_path==name and script.can_instantiate():_scripts[name]=script
	_pending.clear()
