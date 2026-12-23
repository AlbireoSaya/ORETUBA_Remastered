extends SceneTree
const Data := preload("res://formal/data_paths.gd")
const Bank := preload("res://formal/chapter_entry/bookmark_bank.gd")

func _initialize() -> void:
	var user := ProjectSettings.globalize_path("user://").replace("\\","/")
	if DisplayServer.get_name() != "headless" or not user.contains("/翼重制攻坚-20261212/chapters/light/"):
		quit(2)
		return
	var path: String = Data.root().path_join("chapter-entry/chapter-entry-r01.bin")
	if FileAccess.get_sha256(path) != Bank.SHA:
		quit(3)
		return
	var bank: Dictionary = bytes_to_var(FileAccess.get_file_as_bytes(path).slice(4))
	var row: Dictionary=bank.entries["OT:s03_15d.sob"]
	var mark: Dictionary=bytes_to_var(row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD))
	var stage: Dictionary=mark.presentation.stage
	trace(stage, "stage")
	for page: Dictionary in stage.ot_approx_stage.model.physical:
		for slot: Dictionary in page.slots:
			if slot.get("occupied")==true:
				print("ACTIVE ", slot.get("asset_key"))
	quit()


func trace(value: Variant, path: String) -> void:
	if value is Array:
		for i in value.size():
			trace(value[i], path+"/"+str(i))
	elif value is Dictionary:
		if value.has("files") and value.files is Dictionary:
			var uri: String = value.files.get("main",value.files.get("base",""))
			print("ASSET ",path," ",uri.get_file().left(10))
			return
		for key: Variant in value:
			trace(value[key], path+"/"+str(key))
