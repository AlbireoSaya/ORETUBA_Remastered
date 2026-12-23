extends SceneTree
var overlay: String
var complete:=true
var outputs: Array[String] = []
func add_dir(pk:PCKPacker, rootdir:String) -> void:
	for sub in DirAccess.get_directories_at(rootdir):
		add_dir(pk,rootdir.path_join(sub))
	for leaf in DirAccess.get_files_at(rootdir):
		var path:=rootdir.path_join(leaf)
		var key:=path.trim_prefix(overlay+"/")
		# Reader callbacks now depend on the same slot transaction contract as
		# the storage panel. Mount the complete small overlay over the read-only PCK.
		if pk.add_file("res://"+key,path)!=OK:
			push_error("Overlay member could not be added: "+key)
			complete=false
		if leaf.ends_with(".gd"):
			outputs.append("res://"+key)

func _initialize():
	var args:=OS.get_cmdline_user_args()
	if args.size() != 3 or FileAccess.file_exists("res://formal/player.gd"):
		push_error("Run from a dedicated empty Godot test project and pass PCK, overlay, module paths")
		quit(1)
		return
	overlay=args[1].replace("\\","/")
	var temp:= ProjectSettings.globalize_path("res://check.pck")
	var pk:= PCKPacker.new()
	if pk.pck_start(temp)!=OK:
		quit(1)
		return
	add_dir(pk,overlay)
	if pk.flush()!=OK or not complete:
		quit(1)
		return
	if not ProjectSettings.load_resource_pack(args[0]) or not ProjectSettings.load_resource_pack(temp):
		quit(1)
		return
	for path in outputs:
		var src = load(path)
		if src==null or not src.can_instantiate():
			print("FAILED ",path)
			quit(1)
			return
	print("Loaded ",outputs.size()," modules")
	var code = load(args[2])
	if code==null or not code.can_instantiate():
		quit(1)
		return
	root.add_child.call_deferred(code.new())


