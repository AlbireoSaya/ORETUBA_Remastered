extends RefCounted

const ROOT_ARGUMENT := "--formal-data-root="
const DATA_DIRECTORY := "formal_data"
const EXECUTION_MANIFEST := "执行稿/r07/manifest.json"
const TEXT_DIRECTORY := "text"
const FLOW_DIRECTORY := "流程图"

# The portable launcher selects one validated installation before any worker
# or autoload starts. Keep save files and imported content in separate trees.
static var _selected := ""


static func argument_root() -> String:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with(ROOT_ARGUMENT):
			var override := argument.trim_prefix(ROOT_ARGUMENT)
			if override.is_absolute_path():
				return override.simplify_path()
	return ""


static func select_content(directory: String) -> bool:
	if not _selected.is_empty() or not directory.is_absolute_path():
		return false
	var candidate := directory.simplify_path().path_join(DATA_DIRECTORY)
	if not FileAccess.file_exists(candidate.path_join(EXECUTION_MANIFEST)):
		return false
	_selected = candidate
	return true


static func installed_content() -> String:
	var folder := OS.get_executable_path().get_base_dir()
	if OS.has_feature("mobile"):
		return OS.get_user_data_dir().path_join("content")
	if OS.get_name() == "macOS" and folder.ends_with(".app/Contents/MacOS"):
		return folder.get_base_dir().get_base_dir().get_base_dir()
	return folder


static func root() -> String:
	if not _selected.is_empty():
		return _selected
	var override := argument_root()
	if not override.is_empty():
		return override
	if not OS.has_feature("template"):
		var project_file := ProjectSettings.globalize_path("res://project.godot")
		var sibling_data := project_file.get_base_dir().get_base_dir().path_join(DATA_DIRECTORY)
		if FileAccess.file_exists(sibling_data.path_join(EXECUTION_MANIFEST)):
			return sibling_data
	return installed_content().path_join(DATA_DIRECTORY)


static func content_dir() -> String:
	return root().get_base_dir()


static func manifest_path() -> String:
	return root().path_join(EXECUTION_MANIFEST)


static func text_root() -> String:
	return root().path_join(TEXT_DIRECTORY)


static func flow_dir() -> String:
	return root().path_join(FLOW_DIRECTORY)
