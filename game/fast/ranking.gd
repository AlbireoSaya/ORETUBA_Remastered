extends RefCounted
## Advisory order only. The hub still asks player_storage for a verified,
## readable candidate at the head of the list, retrying lower caps when a
## newer generation is rejected or has been replaced.
const Store=preload("res://formal/player_storage.gd")
var inputs:PackedStringArray
var flags:Dictionary
var folder:String
var chunks:Array
var total:int

static func _stamp(record: Dictionary) -> int:
	if record.get("saved_msec") is int:
		return record.saved_msec
	if record.get("time") is String and record.time.length() >= 19:
		return Time.get_unix_time_from_datetime_string(record.time)*1000 - Time.get_time_zone_from_system().bias*60000
	return FileAccess.get_modified_time(record.path)*1000


static func _cap(view:Store.DirectoryView,root:String,key:String,bits:int)->int:
	# A single directory listing identifies the ordinary A/B files. Never
	# shortcut a slot with an archive or marks (clear watermark). The slow
	# path also covers interrupted listings and keys with ambiguous names.
	if bits>=1 and bits<=3:
		var directory:=view.find(root)
		if directory!=null:
			var best:=-1
			var prior:Dictionary={}
			for i in 2:
				if (bits&(1<<i))==0:continue
				var name:=key+(".a.save" if i==0 else ".b.save")
				if directory.is_link(name) or directory.dir_exists(name):continue
				var header:=Store._read_metadata(root.path_join(name))
				if header.is_empty():continue
				if not prior.is_empty() and prior.sequence==header.sequence and prior.hash!=header.hash:
					return -1
				best=maxi(best,_stamp(header))
				prior=header
			return best
	var cap:=-1
	for header in Store.view_headers(view,key):
		cap=maxi(cap,_stamp(header))
	return cap


func _batch(index:int)->void:
	var view:=Store.DirectoryView.new()
	var values:=PackedInt64Array()
	for i in range(index,inputs.size(),total):
		var key:=inputs[i]
		values.append(_cap(view,folder,key,flags.get(key,0)))
	chunks[index]=values


func ranked(keys:PackedStringArray,roster:Dictionary,threads:=-1)->Array[Dictionary]:
	var result:Array[Dictionary]=[]
	if keys.is_empty():return result
	inputs=keys
	flags=roster
	folder=Store.save_root()
	total=1
	if threads>=0:
		total=clampi(threads,1,6)
	elif keys.size()>=32 and Thread.is_main_thread() and not OS.has_environment("WINGLESS_CAPTURE_MANAGED"):
		total=mini(4,mini(ceili(keys.size()/32.0),maxi(1,OS.get_processor_count()/2)))
	chunks.resize(total)
	var group:=-1
	if total>1:
		group=WorkerThreadPool.add_group_task(_batch,total,total,false,"Slot headers")
	if group>=0:
		WorkerThreadPool.wait_for_group_task_completion(group)
	else:
		for index in total:_batch(index)
	# Keep natural slot order, including equal timestamps. Never depend
	# on the order in which the workers finish.
	var fallback:=Store.DirectoryView.new()
	for i in inputs.size():
		var key:=inputs[i]
		var column:Variant=chunks[i%total]
		var cap:int
		if column is PackedInt64Array and column.size()>i/total:
			cap=column[i/total]
		else:
			cap=_cap(fallback,folder,key,0)
		if cap>=0:result.append({"key":key,"cap":cap,"order":i})
	return result


func latest(keys: PackedStringArray, roster: Dictionary) -> String:
	var candidates := ranked(keys, roster)
	# Godot's sort is unstable. Even unrelated, older files could change
	# which slot won a tie between saves from the same second.
	candidates.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.order < b.order if a.cap == b.cap else a.cap > b.cap)
	var selected := ""
	var best := 0
	var order := keys.size()
	for item in candidates:
		# A rejected generation can fall back to an older timestamp. A
		# later candidate with that cap can still win on natural order.
		if not selected.is_empty() and (item.cap < best or (item.cap == best and item.order >= order)):
			break
		var actual := Store.metadata(item.key, "", false)
		if actual.is_empty():
			continue
		var stamp := _stamp(actual)
		if selected.is_empty() or stamp > best or (stamp == best and item.order < order):
			selected = item.key
			best = stamp
			order = item.order
	return selected
