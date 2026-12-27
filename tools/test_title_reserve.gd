extends SceneTree
## A title click can reserve a script on WinglessBoot before the Player exists.
const Shelf := preload("res://fast/shelf.gd")
const GALLERY := "res://formal/ui/gallery.gd"
const PRELUDE := "res://formal/prelude_opening.gd"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	# The real title already owns the shared shader dependencies. Match
	# that load order before starting either threaded request.
	var title := load("res://formal/title_startup.tscn") as PackedScene
	if title == null or not title.can_instantiate():
		_fail("title scene")
		return
	var boot := Node.new()
	boot.name = "IsolatedBoot"
	root.add_child(boot)
	for path: String in [GALLERY, PRELUDE]:
		Shelf.reserve(boot, path)
		# Low-memory and two-core machines skip optional prefetch. Exercise
		# the same one-file lifecycle even when speculation is disabled.
		if not Shelf._pending.has(path):
			if ResourceLoader.load_threaded_request(path, "GDScript", false) != OK:
				_fail("request " + path)
				return
			var ticket := Shelf.new()
			ticket._at = Shelf.ROUTES.size()
			ticket._work = path
			Shelf._issued[path] = true
			Shelf._pending[path] = weakref(ticket)
			boot.add_child(ticket)
		Shelf.reserve(boot, path)
		if boot.get_child_count() != 1:
			_fail("duplicate ticket")
			return
		var worker := boot.get_child(0)
		if path == GALLERY:
			await process_frame
			await process_frame
		else:
			# Simulate leaving the title before the worker runs again.
			worker.free()
		var loaded := Shelf.obtain(path)
		if loaded == null or not loaded.can_instantiate() or loaded != Shelf.obtain(path) \
				or not Shelf._pending.is_empty() or not Shelf._issued.is_empty():
			_fail("collection " + path)
			return
		if is_instance_valid(worker):
			for resource: String in worker._loaded:
				if resource != path:
					_fail("unexpected shader preparation")
					return
			worker.free()
		Shelf._classes.erase(path)
	boot.free()
	await process_frame
	await process_frame
	print("Title reservation PASS gallery, prelude, duplicate click, early exit")
	quit(0)


func _fail(message: String) -> void:
	push_error("Title reservation failed " + message)
	quit(1)
