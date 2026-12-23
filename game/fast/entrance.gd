extends RefCounted
## A speculative pass only for independent controllers. Work on fresh
## instances. The caller consumes results in its original decision order,
## after the live flow and all required script checks have succeeded.
const Archive=preload("res://fast/archive.gd")
const NAMES:=["otr_state_write_caps","otr_aya06_program","session_cues_pre_r17","otr_chapter_donor_tails","ota_eyecatch_control","otr_visual_live_session"]
var readers:Array=[]
var inputs:Array=[]
var accepted:Array[bool]=[]
var group:=-1
static var stats:={"issued":0,"received":0,"refused":0,"workers":0,"delay_us":0,"directories":0,"warm_hosts":0}
var _book:RefCounted
var _book_task:=-1
var _book_ok:=false


func start_flow(original:RefCounted,folder:String)->bool:
	if group<0 or OS.get_processor_count()<4 or not Thread.is_main_thread():return false
	if original==null or not original.has_method("_install_directory"):return false
	_book=original.get_script().new()
	_book_task=WorkerThreadPool.add_task(_parse_flow.bind(folder),true,"Chapter directory")
	return _book_task>=0


func _parse_flow(folder:String)->void:
	_book_ok=_book.call("load_catalog",folder)==true


func publish_flow(original:RefCounted)->bool:
	if _book_task<0:return false
	WorkerThreadPool.wait_for_task_completion(_book_task)
	_book_task=-1
	if not _book_ok or original.get_script()!=_book.get_script():return false
	stats.directories+=1
	# Transfer the new indexes, including this call's newly generated
	# placement tokens. No playback, history, progress or visit data.
	var table:Variant=_book
	return original.call("_install_directory",table._nodes,table._edges,table._views,table._ot_close,table._slot_tokens)==true

func _configure(index:int)->void:
	accepted[index]=readers[index].callv("configure",inputs[index])==true


func start(root:String,index:Dictionary,fingerprint:String)->void:
	if not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count()<3:return
	if WorkerThreadPool.get_caller_task_id()!=-1 or WorkerThreadPool.get_caller_group_id()!=-1:return
	var limit:=int(ProjectSettings.get_setting("threading/worker_pool/max_threads",-1))
	var cap:=2 if OS.has_environment("WINGLESS_CAPTURE_MANAGED") else 5
	var workers:=mini(cap,OS.get_processor_count()-1)
	if limit>=0:workers=mini(workers,limit)
	if workers<2:return
	inputs=[[root,index],[root,fingerprint],[root.path_join("pre-ot-r17"),index],[root,fingerprint],[root],[root,fingerprint]]
	for leaf:String in NAMES:
		var script:=load("res://formal/"+leaf+".gd") as Script
		if script==null or not script.can_instantiate():
			readers.clear()
			return
		readers.append(script.new())
	accepted.resize(readers.size())
	group=WorkerThreadPool.add_group_task(_configure,readers.size(),workers,true,"Chapter setup")
	if group<0:
		readers.clear()
		return
	stats.workers=workers
	stats.issued+=readers.size()


func collect()->void:
	if group<0:return
	var tick:=Time.get_ticks_usec()
	WorkerThreadPool.wait_for_group_task_completion(group)
	stats.delay_us+=Time.get_ticks_usec()-tick
	group=-1
	inputs.clear()


func take(index:int,original:RefCounted)->RefCounted:
	if group>=0 or readers.is_empty():return null
	var parsed=readers[index]
	if not accepted[index] or original.get_script()!=parsed.get_script():
		stats.refused+=1
		return null
	stats.received+=1
	readers[index]=null
	return parsed
