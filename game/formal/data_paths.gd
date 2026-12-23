extends RefCounted

const ROOT_ARGUMENT := "--formal-data-root="
const DATA_DIRECTORY := "formal_data"
const EXECUTION_MANIFEST := "执行稿/r07/manifest.json"
const TEXT_DIRECTORY := "text"
const FLOW_DIRECTORY := "流程图"


static func root() -> String:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with(ROOT_ARGUMENT):
			var override := argument.trim_prefix(ROOT_ARGUMENT)
			if override.is_absolute_path():
				return override.simplify_path()
	if not OS.has_feature("template"):
		var project_file := ProjectSettings.globalize_path("res://project.godot")
		var sibling_data := project_file.get_base_dir().get_base_dir().path_join(DATA_DIRECTORY)
		if FileAccess.file_exists(sibling_data.path_join(EXECUTION_MANIFEST)):
			return sibling_data
	return OS.get_executable_path().get_base_dir().path_join(DATA_DIRECTORY)


static func manifest_path() -> String:
	return root().path_join(EXECUTION_MANIFEST)


static func text_root() -> String:
	return root().path_join(TEXT_DIRECTORY)


static func flow_dir() -> String:
	return root().path_join(FLOW_DIRECTORY)
