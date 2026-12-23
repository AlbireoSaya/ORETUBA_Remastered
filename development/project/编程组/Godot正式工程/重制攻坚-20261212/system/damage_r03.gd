extends SceneTree
## A1 light.py, throwaway profile required. No live player path is accepted.
const Store = preload("res://formal/player_storage.gd")
const Hub = preload("res://system/hub.gd")
var checks := {}
var hub := Hub.new()
var slots
var mode: String

class Feedback:
	var values := {"quick_count":3}
	var text := ""
	func storage_feedback(message: String) -> void:
		text = message


func _initialize() -> void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/system/light/"):
		quit(2)
		return
	run.call_deferred()


func mark(id: String,ok: bool) -> void:
	checks[id] = ok
	if not ok:
		print("NOT_OK ",id)


func seed_revisions(key: String,count: int) -> Array[Dictionary]:
	var records: Array[Dictionary] = []
	for i in range(1,count+1):
		var ok := Store.write(key,{"n":i},{"saved_msec":100+i,"line":"r%d"%i,"backup_recovered":true,"damaged_peer":true})
		var saved := Store.metadata(key)
		mark("%s_seed%d"%[key,i],ok and saved.sequence==i and not saved.backup_recovered and not saved.damaged_peer)
		records.append(saved)
	return records


func truncate_file(path: String, size := 1) -> void:
	var stream := FileAccess.open(path,FileAccess.READ_WRITE)
	stream.resize(size)
	stream.close()


func archive(key: String, records: Array[Dictionary]) -> void:
	var dir := Store.save_root().path_join("before-row-history-v4").path_join(key)
	DirAccess.make_dir_recursive_absolute(dir)
	for row in records:
		var target := dir.path_join(str(row.path).get_file())
		mark("archive_%s_%d"%[key,row.sequence],DirAccess.rename_absolute(row.path,target)==OK)
		row.path = target
	var done := FileAccess.open(dir.path_join("complete"),FileAccess.WRITE)
	done.close()


func test_pair(key: String,newer: bool,history := false,cycles := 2,truncated_size := 1) -> void:
	var records := seed_revisions(key,cycles)
	var pair: Array[Dictionary] = [records[-2],records[-1]]
	if history:
		archive(key,pair)
	var dead: Dictionary = pair[1 if newer else 0]
	var intact: Dictionary = pair[0 if newer else 1]
	truncate_file(dead.path, truncated_size)
	var digest := [FileAccess.get_sha256(dead.path),FileAccess.get_sha256(intact.path)]
	var info := Store.metadata(key)
	var read := Store.read_slot(key,{})
	mark(key+"_healthy",info.get("sequence")==intact.sequence and info.get("line")==intact.line and read.get("payload",{}).get("n")==intact.sequence and Store.read(key).get("n")==intact.sequence)
	mark(key+"_status",not info.get("backup_recovered",true) and info.get("damaged_peer",false) and not read.get("backup_recovered",true) and read.get("damaged_peer",false))
	mark(key+"_notice",hub.recovery_text(read).contains("无法判断先后") and not hub.recovery_text(read).contains("备份"))
	for field in ["protected","starred","remove","memo"]:
		mark(key+"_reject_"+field,not Store.annotate(key,field,true,intact.sequence,mode))
	mark(key+"_refuse_write",not Store.write(key,{"n":99}) and Store.has_revision(key))
	mark(key+"_two_hashes",digest==[FileAccess.get_sha256(dead.path),FileAccess.get_sha256(intact.path)] and Store.read(key).get("n")==intact.sequence)
	mark(key+"_no_marks",not FileAccess.file_exists(Store.save_root().path_join(key+".marks.cfg")))


func run() -> void:
	var stage := Control.new()
	root.add_child(stage)
	stage.size = Vector2(1280,960)
	current_scene = stage
	stage.add_child(hub)
	hub.ui = Feedback.new()
	mode = Store.active_mode()
	hub.load_latest()
	mark("clean_empty",hub.ui.text.contains("还没有") and hub.unavailable_quick().status=="empty")
	var lone := seed_revisions("quick",1)
	truncate_file(lone[0].path)
	hub.load_latest()
	mark("only_damage",hub.latest_slot().is_empty() and hub.latest_quick().is_empty() and hub.ui.text.contains("损坏") and hub.unavailable_quick().status=="failed" and hub.unavailable_quick().message.contains("损坏"))
	mark("one_broken",Store.has_revision("quick") and Store.metadata("quick").is_empty() and not Store.write("quick",{"n":2}))
	test_pair("slot-01",true)
	test_pair("slot-02",false)
	test_pair("slot-03",true,true)
	test_pair("slot-04",false,true)
	test_pair("slot-05",true,false,3,0)
	test_pair("slot-06",false,false,3,12)
	test_pair("quick-02",true)
	test_pair("quick-03",false)
	test_pair("auto-01",true)
	test_pair("auto-02",false)
	mark("rotation",hub.next_quick().is_empty() and hub.latest_quick()=="quick-03" and hub._pick([2],true)=="auto-03")
	var clash_a := seed_revisions("slot-07",1)
	var clash_b := seed_revisions("slot-08",2)
	var other_path: String = clash_b[1].path
	var other := FileAccess.open(other_path,FileAccess.READ)
	var bytes := other.get_buffer(other.get_length())
	other.close()
	var size := bytes.decode_u32(4)
	var header: Dictionary = bytes_to_var(bytes.slice(12,12+size))
	header.sequence = 1
	var amended := var_to_bytes(header)
	var conflict_path := str(clash_a[0].path).replace(".a.save",".b.save")
	var conflict := FileAccess.open(conflict_path,FileAccess.WRITE)
	conflict.store_32(Store.FORMAT)
	conflict.store_32(amended.size())
	conflict.store_32(bytes.decode_u32(8))
	conflict.store_buffer(amended)
	conflict.store_buffer(bytes.slice(12+size))
	conflict.close()
	mark("equal_sequence_conflict",Store.has_revision("slot-07") and Store.metadata("slot-07").is_empty() and Store.read("slot-07").is_empty() and Store.ranking_headers("slot-07").is_empty() and not Store.write("slot-07",{"n":3}))
	var mixed := seed_revisions("slot-09",2)
	archive("slot-09",[mixed[0]])
	truncate_file(mixed[0].path)
	mark("mixed_active_archive",Store.metadata("slot-09").damaged_peer and Store.read("slot-09").n==2 and not Store.annotate("slot-09","remove",true,2,mode))
	var reversed := seed_revisions("slot-10",2)
	archive("slot-10",[reversed[0]])
	truncate_file(reversed[1].path)
	mark("mixed_archive_active",Store.metadata("slot-10").damaged_peer and Store.read("slot-10").n==1 and not Store.annotate("slot-10","remove",true,1,mode))
	var repeat := seed_revisions("slot-11",2)
	mark("healthy_clear",Store.annotate("slot-11","remove",true,2,mode) and not Store.has_revision("slot-11") and Store.write("slot-11",{"n":3}) and Store.read("slot-11").n==3)
	var last := Store.metadata("slot-11")
	truncate_file(repeat[1].path)
	mark("reused_peer",Store.metadata("slot-11").damaged_peer and not Store.annotate("slot-11","remove",true,last.sequence,mode) and Store.read("slot-11").n==3)
	var d := seed_revisions("slot-12",2)
	truncate_file(d[0].path)
	truncate_file(d[1].path)
	mark("two_broken",Store.has_revision("slot-12") and Store.metadata("slot-12").is_empty() and not Store.write("slot-12",{"n":3}))
	slots = load("res://formal/ui/storage.tscn").instantiate()
	stage.add_child(slots)
	slots.bind_numbered_slots(func(i: int) -> Dictionary: return Store.metadata(slots.key_at(i)),func() -> bool: return false)
	slots.open_storage("save",[],0,true)
	await process_frame
	mark("cannot_save",slots._primary.disabled and slots._remove.disabled and slots._star.disabled and slots._memo.disabled and slots._lock.disabled and slots._detail_time.text.contains("仅供读取"))
	slots._switch_mode()
	await process_frame
	mark("can_still_read",not slots._primary.disabled and slots._remove.disabled and slots._rows[0].get_node("SlotTime").text.contains("部分损坏"))
	slots.close()
	var result := {"ok":not checks.values().has(false),"checks":checks,"display":DisplayServer.get_name(),"profile":OS.get_user_data_dir()}
	var file := FileAccess.open(OS.get_environment("APPDATA").path_join("damage-r03.json"),FileAccess.WRITE)
	file.store_line(JSON.stringify(result,"  "))
	file.close()
	print("DAMAGE_R03 ",result.ok," ",checks.size()," checks")
	quit(0 if result.ok else 1)
