extends SceneTree

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if not ProjectSettings.load_resource_pack(args[0],true):
		quit(10)
		return
	var result := {}
	for key in ["asuka","kyo","misaki","hiyoko","naru","ai"]:
		var path: String = "flowchart/art/guide_duos/"+key+".png"
		var tex := ResourceLoader.load("res://"+path,"Texture2D",ResourceLoader.CACHE_MODE_IGNORE) as Texture2D
		if not tex is CompressedTexture2D:
			quit(11)
			return
		var decoded := tex.get_image()
		var reference := Image.load_from_file(args[1].path_join(path))
		if decoded == null or reference == null or decoded.get_size()!=reference.get_size() or not decoded.has_mipmaps():
			quit(12)
			return
		var levels := decoded.get_mipmap_count()
		decoded.clear_mipmaps()
		decoded.convert(Image.FORMAT_RGBA8)
		reference.convert(Image.FORMAT_RGBA8)
		reference.fix_alpha_edges()
		var identical := reference.get_data()==decoded.get_data()
		result[key]={"width":decoded.get_width(),"height":decoded.get_height(),"mipmaps":levels,
			"rgba_after_alpha_border_fix":identical}
		if not identical:
			print("Mismatch ", key)
	var out := FileAccess.open(args[2],FileAccess.WRITE)
	out.store_string(JSON.stringify(result,"\t"))
	out.close()
	quit()
