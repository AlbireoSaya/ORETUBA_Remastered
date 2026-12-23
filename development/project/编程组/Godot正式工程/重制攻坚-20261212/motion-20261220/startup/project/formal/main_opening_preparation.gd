extends RefCounted
## One fresh OT visit. Workers own their input objects until the pool reports
## completion. Only the main thread manages task IDs and publishes admission.

const Data := preload("res://formal/presentation_prepared_data.gd")
const Visual := preload("res://formal/ot_approx_program.gd")
const NpMedia := preload("res://formal/np_r10_media_access.gd")

enum Part { OT_OWNERS, NP_INDEX, OT_VISUAL, MEDIA_INDEX, STORY }

# A title has no live visit. Each additional task owns a separate private
# object. The scene only takes ownership after the entire group is joined.
var title_root := ""
var title_session: RefCounted
var title_catalog: RefCounted
var _story_script: Script

func prepare_title(tree: SceneTree, root: String, story: Script) -> void:
	if _launched or root.is_empty() or story == null:
		return
	title_root = root
	_story_script = story
	finish(tree, root)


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
	if part == Part.MEDIA_INDEX:
		title_catalog = preload("res://formal/presentation_catalog.gd").prepare_private(root)
	elif part == Part.STORY:
		var session: RefCounted = _story_script.new()
		# A first visit only needs the shared manuscript and the OT opening
		# controller. Retain full preparation for every possible save/restore.
		var full := preload("res://formal/title_opening_progress.gd").may_have_slots()
		if (session._prepare() if full else session.prepare_shared_data()):
			title_session = session
	elif part == Part.NP_INDEX:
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
	var count := 3 if title_root.is_empty() else 5
	# A five-part title starts the stage and story together when the pool
	# has two free workers. Keep the three-part visit and fallback unchanged.
	var queued := _admit_title.bind(root) if count == 5 else work
	_task = WorkerThreadPool.add_group_task(queued, count, count)
	if _task < 0:
		for index in count:
			work.call(index)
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


func _admit_title(index: int, root: String) -> void:
	# Only the NP index and the story trade positions in the title queue.
	if index == Part.NP_INDEX:
		index = Part.STORY
	elif index == Part.STORY:
		index = Part.NP_INDEX
	_admit(index, root)
