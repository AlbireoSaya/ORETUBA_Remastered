extends SceneTree

func _initialize() -> void:
	var title := str(ProjectSettings.get_setting("application/config/name"))
	var profile := str(ProjectSettings.get_setting("application/config/custom_user_dir_name"))
	var custom := bool(ProjectSettings.get_setting("application/config/use_custom_user_dir"))
	var dir := OS.get_user_data_dir().replace("\\","/").simplify_path()
	var expected := OS.get_environment("APPDATA").replace("\\","/").path_join("Wingless/Candidate-20261212-RC02").simplify_path()
	var out := FileAccess.open(OS.get_cmdline_user_args()[0],FileAccess.WRITE)
	out.store_string(JSON.stringify({"title":title,"profile":profile,"custom":custom,"user_dir":dir,
		"expected_dir":expected,"main":str(ProjectSettings.get_setting("application/run/main_scene"))},"\t"))
	out.close()
	quit(0 if title=="我们没有翅膀 重制版 / 测试中" and profile=="Wingless/Candidate-20261212-RC02" and custom and dir==expected else 10)
