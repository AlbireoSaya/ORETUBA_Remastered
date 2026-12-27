extends SceneTree
## R01 only. Run in an isolated profile. The installed files are never written.
const Paths := preload("res://formal/data_paths.gd")
const Preparation := preload("res://formal/title_startup_preparation.gd")
const Navigation := preload("res://formal/navigation.gd")
const Atlas := preload("res://formal/flow_route_atlas.gd")
const Data := preload("res://fast/data.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var nav := Navigation.new()
	root.add_child(nav)
	var ok := _exercise(nav)
	nav.free()
	print("Title atlas ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _exercise(nav: Navigation) -> bool:
	var directory := Paths.flow_dir()
	var source := directory.path_join(Atlas.FILE)
	var chapter := directory.path_join("chapter-directory-r01.json")
	var worker := Thread.new()
	var preparation := Preparation.new()
	var task := preparation.prepare_navigation.bind(directory, chapter, false, "profile", "wingless-formal-profile/1")
	if worker.start(task) != OK:
		return false
	var prepared: Dictionary = worker.wait_to_finish()
	var atlas: Atlas = prepared.get("route_atlas")
	if atlas == null or atlas.pages.size() != 9:
		return false
	var history: RefCounted = prepared.history
	if not nav.configure(directory, Paths.root(), Callable(), null, chapter, prepared) \
			or nav._route_atlas != atlas or atlas.claim_title(source, history):
		return false
	var baseline := _digest(atlas)
	var sync: Array[int] = []
	var claim: Array[int] = []
	for i in 7:
		var other := Atlas.new()
		var start := Time.get_ticks_usec()
		if not other.load_file(source, history._chapter_directory.chapters, history.pages):
			return false
		sync.append(Time.get_ticks_usec() - start)
		if _digest(other) != baseline:
			return false
		var pending := Atlas.new()
		if worker.start(pending.prepare_title.bind(source, history)) != OK or not worker.wait_to_finish():
			return false
		start = Time.get_ticks_usec()
		if not pending.claim_title(source, history):
			return false
		claim.append(Time.get_ticks_usec() - start)
		if _digest(pending) != baseline:
			return false
	sync.sort()
	claim.sort()
	print("Main-thread route atlas, direct vs prepared median (ms) ",sync[3]/1000.0," vs ",claim[3]/1000.0)
	var scratch := OS.get_user_data_dir().path_join("atlas-%d" % Time.get_ticks_usec())
	var folder := scratch.path_join(Paths.DATA_DIRECTORY).path_join(Paths.FLOW_DIRECTORY)
	if DirAccess.dir_exists_absolute(scratch) or DirAccess.make_dir_recursive_absolute(folder) != OK:
		return false
	var ok := _changed_atlas(nav, prepared, source, folder)
	for item: String in [folder.path_join(Atlas.FILE),folder,folder.get_base_dir(),scratch]:
		DirAccess.remove_absolute(item)
	return ok


func _digest(atlas: Atlas) -> String:
	var model = atlas._reachability
	return Data.sha(var_to_bytes([atlas.pages, atlas._views, atlas._chapter_stickers, atlas._entry_nodes,
		model.menus, model._chapters, model._routes, model._states, model._roots, model._alternate_masks]))


func _changed_atlas(nav: Navigation, prepared: Dictionary, source: String, folder: String) -> bool:
	var path := folder.path_join(Atlas.FILE)
	if DirAccess.copy_absolute(source, path) != OK:
		return false
	var next := Atlas.new()
	if not next.prepare_title(path, prepared.history) or next.claim_title(source, prepared.history):
		return false
	if not next.prepare_title(path, prepared.history) or next.claim_title(path, RefCounted.new()):
		return false
	if not next.prepare_title(path, prepared.history):
		return false
	prepared.route_atlas = next
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	data.views[0].label = "updated route"
	var output := FileAccess.open(path, FileAccess.WRITE)
	if output == null:
		return false
	output.store_string(JSON.stringify(data))
	output.close()
	if not nav.configure(folder, Paths.root(), Callable(), null, "", prepared):
		return false
	if nav._route_atlas == null or nav._route_atlas == next or nav._route_atlas.pages[0].label != "updated route":
		return false
	if next.prepare_title(path, prepared.history) or DirAccess.remove_absolute(path) != OK:
		return false
	return nav.configure(folder, Paths.root(), Callable(), null, "", prepared) and nav._route_atlas == null
