extends SceneTree
const Bank := preload("res://formal/chapter_entry/bookmark_bank.gd")
const Data := preload("res://formal/data_paths.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")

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
	var mapped := {}
	var count := 0
	for id: String in bank.entries:
		if not id.begins_with("OT:"):
			continue
		var row: Dictionary = bank.entries[id]
		var bm: Dictionary = bytes_to_var(row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD))
		var assets := []
		Pictures._collect_saved_picture_parts(bm.presentation.stage,assets)
		count += 1
		for asset: Dictionary in assets:
			var uri: String = asset.files.get("main", asset.files.get("base", ""))
			if not uri.begins_with("res://media/") or not uri.ends_with(".png"):
				continue
			var rel := uri.trim_prefix("res://media/")
			if FileAccess.file_exists(Data.root().path_join("media/"+rel)) or FileAccess.file_exists(Data.root().path_join("image-library/objects/"+rel)):
				continue
			var key := JSON.stringify(asset, "", true, true)
			if not mapped.has(key):
				mapped[key]={"asset":asset,"ids":[]}
			mapped[key].ids.append(id)
	var destination := Data.root().get_base_dir().path_join("old-pictures.json")
	var out := FileAccess.open(destination, FileAccess.WRITE)
	out.store_string(JSON.stringify(mapped.values(), "\t", true, true))
	out.close()
	print("BANK SHA ", Bank.SHA, " OT=", count, " missing recipe variants=",mapped.size())
	quit(0 if count>0 and mapped.size()>0 else 4)
