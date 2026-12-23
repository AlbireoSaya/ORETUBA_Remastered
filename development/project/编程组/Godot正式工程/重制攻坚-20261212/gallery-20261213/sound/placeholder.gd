extends SceneTree
func _initialize() -> void:
	run.call_deferred()
func lost():
	var ids=[]
	for id in Node.get_orphan_node_ids():
		var node=instance_from_id(id)
		if node is ColorRect and node.get_parent()==null:
			ids.append(id)
	return ids
func run():
	if DisplayServer.get_name()!="headless" or AudioServer.get_driver_name()!="Dummy" or "/E5/sound/" not in OS.get_user_data_dir().replace("\\","/"):
		quit(9)
		return
	root.size=Vector2i(1280,960)
	var probe=load("res://formal/ui/title_panel.tscn").instantiate()
	var sheet=probe.get("_sheet")
	print("before simulated handoff ",lost()," sheet ",sheet)
	probe.free()
	print("after placeholder.free ",lost()," surviving sheet ",is_instance_valid(sheet))
	if is_instance_valid(sheet):
		sheet.free()
	print("before startup ",lost())
	var startup=load("res://formal/title_startup.tscn").instantiate()
	root.add_child(startup)
	startup.set_process(false)
	var panel=startup.get_node("Title")
	panel.dismiss_startup_notice()
	await process_frame
	print("startup rendered ",lost())
	startup.set_process(true)
	while current_scene==null and is_instance_valid(startup) and not startup._load_failed:
		await process_frame
	var player=current_scene
	if player==null:
		quit(8)
		return
	while not player._title_data_initialized:await process_frame
	print("real handoff ",player.scene_file_path," orphan ColorRect ",lost())
	current_scene=null
	player.queue_free()
	await create_timer(.3).timeout
	print("after teardown ",lost())
	quit(0)

