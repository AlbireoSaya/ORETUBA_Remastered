extends RefCounted
## One fresh OT visit. Workers own their input objects until the pool reports
## completion. Only the main thread manages task IDs and publishes admission.

const Data := preload("res://formal/presentation_prepared_data.gd")
const Visual := preload("res://formal/ot_approx_program.gd")
const NpMedia := preload("res://formal/np_r10_media_access.gd")

enum Part { OT_OWNERS, NP_INDEX, OT_VISUAL }

var np_index: Dictionary = {}
var data := Data.new()
var visual := Visual.new()
var parent_admitted := false
var epoch := ""
var released := false
var claimed := false
var _task := -1
var _launched := false


func _admit(part: int, root: String) -> void:
	if data.status().cancelled:
		return
	if part == Part.NP_INDEX:
		np_index = NpMedia.read_opening_index()
	elif part == Part.OT_VISUAL:
		if not visual.configure(root):
			data.cancel()
	else:
		data.build(root)


func cancel() -> void:
	data.cancel()


func busy() -> bool:
	return _task >= 0


func start_on_release(tree: SceneTree, root: String) -> void:
	if released and not parent_admitted and not claimed and not root.is_empty():
		finish(tree, root)


func finish(tree: SceneTree, root: String) -> void:
	if _launched:
		return
	_launched = true
	var work := _admit.bind(root)
	_task = WorkerThreadPool.add_group_task(work, 3, 3)
	if _task < 0:
		work.call(Part.OT_VISUAL)
		work.call(Part.OT_OWNERS)
		work.call(Part.NP_INDEX)
		return
	# The bound reference keeps this private visit alive even after its
	# Presentation is cleared. Reap finished work without blocking that owner.
	tree.process_frame.connect(_collect.bind(tree, self))
	# A quit request can stop frames while a cancelled visit is still owned
	# by the pool. The root exits even if its Presentation was replaced.
	tree.root.tree_exiting.connect(_collect.bind(tree, self, true))


func _collect(tree: SceneTree, keep_alive: RefCounted, exiting := false) -> void:
	if exiting:
		data.cancel()
	elif not WorkerThreadPool.is_group_task_completed(_task):
		return
	WorkerThreadPool.wait_for_group_task_completion(_task)
	_task = -1
	tree.process_frame.disconnect(_collect.bind(tree, keep_alive))
	tree.root.tree_exiting.disconnect(_collect.bind(tree, keep_alive, true))
