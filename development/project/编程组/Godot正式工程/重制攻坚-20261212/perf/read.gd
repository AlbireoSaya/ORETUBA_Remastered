extends Node
# Diagnostic entry point for an isolated template. Do not overwrite an abort
# returned by PersonalProgressImport before this scene has even run.
var storage: Script = preload("res://formal/player_storage.gd")

func _ready() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var base := OS.get_environment("APPDATA").replace("\\","/")+"/Wingless/"
	var actual := OS.get_user_data_dir().replace("\\","/")
	if not FileAccess.file_exists(base.path_join("BENCH")):
		get_tree().quit(5)
		return
	var result := {}
	if actual == base.path_join("Formal-Windows-Player"):
		for key in ["slot-01","slot-02","slot-01"]:
			var rev: int = 2 if key=="slot-01" and result.has(key) else 1
			var slot := {"schema":"wingless-formal-slot/1","bookmark":{"runtime":{
				"schema":"wingless-session/1","reference":{"source":"OT","scene":"s01_01a.sob","step":"line-13"}
				},"presentation":{}},"history":{},"progress":{},"verification_key":key+"-"+str(rev)}
			if not storage.write(key,slot):
				get_tree().quit(8)
				return
			result[key]=rev
		var root := actual.path_join("formal-saves")
		var named := "slot-01.a.save"
		var file := FileAccess.open(actual.path_join("complete.fixture"),FileAccess.WRITE)
		file.store_var({named:FileAccess.get_sha256(root.path_join(named))})
		file.close()
	elif actual == base.path_join("Candidate-20261212"):
		for key in ["slot-01","slot-02"]:
			var meta: Dictionary = storage.metadata(key,"",false)
			var got: Dictionary = storage.read(key)
			result[key]={"read":got.get("verification_key",""),"marks":storage.slot_marks(key),
				"backup":meta.get("backup_recovered",false),"damaged":meta.get("damaged_peer",false)}
	else:
		get_tree().quit(7)
		return
	print("IMPORT-CHECK ",JSON.stringify(result))
	get_tree().quit(0)
