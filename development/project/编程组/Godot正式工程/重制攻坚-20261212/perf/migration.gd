extends Node
## Entry scene used only by migration.py in its throwaway profiles.
var storage: Script = preload("res://formal/player_storage.gd")
var errors := []

func _ready() -> void:
	var mode := OS.get_environment("PERF_MODE")
	var profile := OS.get_environment("APPDATA").replace("\\", "/").path_join("Wingless/")
	var actual := OS.get_user_data_dir().replace("\\", "/")
	var expected := "Formal-Windows-Player" if mode == "seed" else "Candidate-20261212"
	if actual != profile.path_join(expected) or not FileAccess.file_exists(profile.path_join("BENCH")):
		get_tree().quit(8)
		return
	var keys := PackedStringArray(["quick"])
	for idx in range(1,121):
		keys.append("slot-%02d" % idx)
	for idx in range(2,13):
		keys.append("quick-%02d" % idx)
	for idx in range(1,7):
		keys.append("auto-%02d" % idx)
	if mode == "seed":
		var cfg := ConfigFile.new()
		cfg.set_value("formal_ui","brightness",0.93)
		if cfg.save("user://settings.cfg") != OK: errors.append("settings")
		for key in keys:
			var slot := {"schema":"wingless-formal-slot/1","bookmark":{"runtime":{
				"schema":"wingless-session/1","reference":{"source":"OT","scene":"s01_01a.sob","step":"line-13"}
				},"presentation":{}},"history":{},"progress":{},"verification_key":key}
			if not storage.write(key,slot): errors.append("write "+key)
	elif mode == "default":
		if DirAccess.dir_exists_absolute("user://formal-saves") or DirAccess.dir_exists_absolute("user://.personal-import-v1"):
			errors.append("unsolicited import")
	elif mode == "read":
		for key in keys:
			var slot: Dictionary = storage.read(key)
			if key == "slot-119":
				if not slot.is_empty(): errors.append("resurrected")
			elif slot.get("verification_key") != key: errors.append("read "+key)
		if storage.write("slot-120", {"unexpected":true}): errors.append("protected")
		if storage.slot_marks("slot-119").get("removed") != 1: errors.append("removed watermark")
		if storage.slot_marks("slot-120").get("protected") != true: errors.append("protection")
		if not FileAccess.file_exists("user://settings.cfg"): errors.append("settings")
	else:
		errors.append("unexpected mode")
	print("TEST ", JSON.stringify({"domain":expected,"mode":mode,"keys":keys.size(),"errors":errors}))
	get_tree().quit(0 if errors.is_empty() else 8)
