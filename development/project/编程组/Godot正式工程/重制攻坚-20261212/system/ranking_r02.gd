extends SceneTree
## Isolated light.py only. Synthetic slots exercise the reader, not story progression.
const Store = preload("res://formal/player_storage.gd")
const Hub = preload("res://system/hub.gd")
var checks := {}
var details := {}


func _initialize() -> void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/system/light/"):
		quit(2)
		return
	run.call_deferred()


func check(tag: String, passed: bool) -> void:
	checks[tag] = passed
	if not passed:
		print("NOT_OK ",tag)


func run() -> void:
	var hub := Hub.new()
	root.add_child(hub)
	hub.ui = {"values":{"quick_count":6}}
	var before := Time.get_ticks_usec()
	var seeded := 0
	for i in range(1,121):
		var key := Store.slot_key(i)
		if Store.write(key,{"n":i},{"line":"isolated %d" % i,"saved_msec":i}):
			seeded += 1
	details.seed_ms = (Time.get_ticks_usec()-before)/1000.0
	check("manual_120",seeded==120)
	# No bulk validation on ranking. Only the leading generation is admitted.
	before = Time.get_ticks_usec()
	check("latest_120",hub.latest_slot()=="slot-120")
	details.ranking_ms = (Time.get_ticks_usec()-before)/1000.0
	details.cache_count = Store._verified_revisions.size()
	check("only_winner",details.cache_count==1 and str(Store._verified_revisions.keys()[0]).contains("/slot-120."))
	var key := "slot-120"
	var previous := Store.metadata(key)
	check("older_reachable",previous.sequence==1 and Store.read(key).n==120)
	check("newer",Store.write(key,{"n":121},{"saved_msec":130}))
	var newer := Store.metadata(key)
	var bad := FileAccess.open(newer.path,FileAccess.READ_WRITE)
	bad.seek_end(-1)
	var b := bad.get_8()
	bad.seek_end(-1)
	bad.store_8(b^1)
	bad.close()
	check("recover_after_cache",Store.metadata(key).sequence==1 and Store.read_slot(key,{}).get("backup_recovered")==true)
	check("clear_recovered",Store.annotate(key,"remove",true,1,Store.active_mode()) and not Store.has_revision(key))
	bad = FileAccess.open(newer.path,FileAccess.READ_WRITE)
	bad.seek_end(-1)
	bad.store_8(b)
	bad.close()
	check("retired_repaired_generation",Store.metadata(key).is_empty() and Store.read(key).is_empty() and hub.latest_slot()=="slot-119")
	check("reuse_above_frontier",Store.write(key,{"n":122},{"saved_msec":140}) and Store.metadata(key).sequence==3 and Store.read(key).n==122)
	var marks := Store.save_root().path_join(key+".marks.cfg")
	var anomalies := [{},{"revision":1},{"removed":-1},{"removed":"1"},{"protected":false},{"removed":1,"revision":1,"memo":"x"},{"revision":3,"protected":7},{"removed":1,"unknown":0}]
	for i in anomalies.size():
		var cfg := ConfigFile.new()
		cfg.set_value("slot","marks",anomalies[i])
		var ok := cfg.save(marks)==OK
		check("fail_closed_%d"%i,ok and Store.read(key).is_empty() and Store.metadata(key).is_empty() and Store.ranking_headers(key).is_empty() and not Store.write(key,{"n":123}))
	var result := {"ok":not checks.values().has(false),"checks":checks,"details":details,"display":DisplayServer.get_name(),"profile":OS.get_user_data_dir()}
	var file := FileAccess.open(OS.get_environment("APPDATA").path_join("ranking-r02.json"),FileAccess.WRITE)
	file.store_line(JSON.stringify(result,"  "))
	file.close()
	print("SYSTEM_RANKING ",result.ok," ",checks.size()," checks ", details)
	quit(0 if result.ok else 1)
