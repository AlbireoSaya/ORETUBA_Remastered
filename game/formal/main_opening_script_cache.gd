extends RefCounted
## Keep the next chapter's Script resources resident during the opening movie.
## Session still loads and validates each script and owns all mutable hosts.
const PATHS := [
	"res://formal/controls.gd",
	"res://formal/side_host.gd",
	"res://formal/ot_native_eyecatch_scope.gd",
	"res://formal/ot_eyecatch_14a.gd",
	"res://formal/ot_chapter01_session.gd",
	"res://formal/ot_g850_independent_se.gd",
	"res://formal/ota_targeted_page_entry.gd",
	"res://formal/ota_control_ops.gd",
	"res://formal/ota_menu_boundary.gd",
	"res://formal/ota_service_control.gd",
	"res://formal/ota_notice_service.gd",
	"res://formal/ota_gallery_message.gd",
	"res://formal/ota_eyecatch_control.gd",
	"res://formal/ota_shared_voice_exit.gd",
	"res://formal/otr_chapter_donor_tails.gd",
	"res://formal/otr_visual_live_session.gd",
	"res://formal/otr_aya06_program.gd",
	"res://formal/session_cues_pre_r17.gd",
	"res://formal/otr_state_write_caps.gd",
	"res://formal/ot_inherited_tail.gd",
]
var _pending: Array[String] = []
var _resident: Array[Script] = []


func start(tree: SceneTree) -> void:
	var limit := int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
	if not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count() < 2 or limit in [0, 1]:
		return
	for path: String in PATHS:
		if ResourceLoader.exists(path) and ResourceLoader.load_threaded_request(path, "Script") == OK:
			_pending.append(path)
	if _pending.is_empty():
		return
	# These bound owners outlive a rapid return to title or a replaced Session.
	tree.process_frame.connect(_collect.bind(tree, self))
	tree.root.tree_exiting.connect(_collect.bind(tree, self, true))


func _collect(tree: SceneTree, owner: RefCounted, exiting := false) -> void:
	for i in range(_pending.size() - 1, -1, -1):
		var path := _pending[i]
		if not exiting and ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			continue
		var script := ResourceLoader.load_threaded_get(path) as Script
		_pending.remove_at(i)
		if script != null:
			_resident.append(script)
	if _pending.is_empty():
		tree.process_frame.disconnect(_collect.bind(tree, owner))
		tree.root.tree_exiting.disconnect(_collect.bind(tree, owner, true))
