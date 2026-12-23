extends RefCounted
## Each verified-table row owns one result. Only the caller publishes a
## record. The ordered decision loop checks every result, including errors.
var rows:Array
var validate:Callable
var verified:Array[bool]=[]
var task:=-1
var count:=0

func _piece(first:int)->void:
	for i in range(first,rows.size(),count):
		verified[i]=validate.call(rows[i])==true


func begin(writes:Array,read:Callable)->void:
	if OS.has_feature("nothreads") or writes.size()<64 or OS.get_processor_count()<3:return
	if WorkerThreadPool.get_caller_task_id()!=-1 or WorkerThreadPool.get_caller_group_id()!=-1:return
	var limit:=int(ProjectSettings.get_setting("threading/worker_pool/max_threads",-1))
	var lanes:=mini(2 if OS.has_environment("WINGLESS_CAPTURE_MANAGED") else 4,OS.get_processor_count()-1)
	if limit>=0:lanes=mini(lanes,limit)
	if lanes<2:return
	rows=writes
	validate=read
	count=mini(rows.size(),lanes*3)
	verified.resize(rows.size())
	task=WorkerThreadPool.add_group_task(_piece,count,lanes,true,"Check gallery writes")
	if task<0:
		verified.clear()
		rows=[]
		validate=Callable()


func collect()->Array[bool]:
	if task>=0:
		WorkerThreadPool.wait_for_group_task_completion(task)
		task=-1
		rows=[]
		validate=Callable()
	return verified
