extends RefCounted
const SixGate := preload("res://formal/prelude_six_chapter_gate.gd")
const PRODUCT := "prelude-intake"
const REGISTRY := "resource-review/full-flow-shell-next/registry.json"

static func roots(data_root: String) -> Dictionary:
	var source_root := data_root.get_base_dir().path_join("prelude-source")
	var opening_root := data_root
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--prelude-candidate-root="):
			var explicit := argument.trim_prefix("--prelude-candidate-root=")
			if explicit.is_absolute_path():
				source_root = explicit.simplify_path()
		elif argument.begins_with("--prelude-opening-root="):
			var explicit := argument.trim_prefix("--prelude-opening-root=")
			if explicit.is_absolute_path():
				opening_root = explicit.simplify_path()
	if not FileAccess.file_exists(source_root.path_join(REGISTRY)) \
			or not FileAccess.file_exists(opening_root.path_join("prelude-opening.json")):
		return {}
	return {"source": source_root, "opening": opening_root}

static func chapter_entry_available(chapter_root: String, row: int, scene: String) -> bool:
	var gate := SixGate.new()
	return not scene.is_empty() and gate.bind(chapter_root) and gate.entry(row).get("scene") == scene

const Shelf:=preload("res://fast/shelf.gd")
const OPENING:="res://formal/prelude_opening.gd"
const DIRECTORY:="res://formal/prelude_directory_checkpoint.gd"

static func create(directory:bool=false)->Node:
	var script:=Shelf.obtain(DIRECTORY if directory else OPENING)
	return script.new() if script!=null else null
