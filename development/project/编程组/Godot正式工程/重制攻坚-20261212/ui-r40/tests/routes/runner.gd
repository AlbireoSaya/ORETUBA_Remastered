extends SceneTree
## Single-purpose headless harness. Never change the project's active scene.
func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size()!=4 or not ProjectSettings.load_resource_pack(args[0]):
		quit(2)
		return
	var pack:=PCKPacker.new()
	var target:=ProjectSettings.globalize_path("res://overlay.pck")
	if pack.pck_start(target)!=OK:
		quit(3)
		return
	for line:String in FileAccess.get_file_as_string("res://files.txt").split("\n",false):
		var part:=line.strip_edges()
		if pack.add_file("res://"+part,args[1].path_join(part))!=OK:
			quit(4)
			return
	if pack.flush()!=OK or not ProjectSettings.load_resource_pack(target):
		quit(5)
		return
	var script=load(args[2])
	if not script or not script.can_instantiate():
		quit(6)
		return
	await process_frame
	var result=await script.new().run(self)
	print("RESULT ",JSON.stringify(result))
	quit(0 if result is Dictionary and result.get("ok")==true else 1)
