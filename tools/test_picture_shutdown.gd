extends SceneTree
## Standalone galleries may start decodes without ever creating a Presentation.
const Art := preload("res://fast/art.gd")
const Catalog := preload("res://formal/gallery_catalog.gd")
const Paths := preload("res://formal/data_paths.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if OS.has_feature("nothreads") or OS.get_processor_count() < 3:
		print("SKIP image lookahead disabled on this device")
		quit()
		return
	var catalog := Catalog.new()
	if not catalog.configure(Paths.root()):
		printerr("FAIL missing gallery catalog")
		quit(1)
		return
	for row: Dictionary in catalog.rows():
		if Art.warm(Paths.root().path_join(row.image.file)):
			break
	if Art._running.is_empty():
		printerr("FAIL expected a gallery decode")
		quit(1)
		return
	# Even completed jobs must be collected before engine shutdown. Leave
	# this task in the pool, with neither a polling node nor a stage owner.
	if OS.get_cmdline_user_args().has("--completed"):
		for job: Art.DecodeTask in Art._running.values():
			while not WorkerThreadPool.is_task_completed(job.id):
				await process_frame
	root.tree_exiting.connect(_after_shutdown, CONNECT_ONE_SHOT)
	print("Standalone picture tasks at quit ", Art._running.size())
	quit()


func _after_shutdown() -> void:
	if not Art._running.is_empty() or Art._budget != 0:
		printerr("FAIL picture jobs survived root shutdown")
		Art.release()
		quit(1)
		return
	print("Picture workers joined on exit")
