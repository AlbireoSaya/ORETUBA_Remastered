extends RefCounted

const Domain := preload("res://formal/progress_domain.gd")
const DataPaths := preload("res://formal/data_paths.gd")
const PREPARATION := "res://formal/title_startup_preparation.gd"
const PROFILE_KEY := "profile"
const PROFILE_SCHEMA := "wingless-formal-profile/1"
const FLOW_DIRECTORY := "chapter-directory-r01.json"
const FLOW_SHA := "e242a19207434d7c1301edac433d6e765d7dffb6824b372c6a4763aece8942f3"

var _mode: String
var _script: Script
var _script_pending := false
var _context_id := 0
var _requested := false
var _preparation: RefCounted
var _history: Thread
var _reading: Thread
var _context: Dictionary
var _grant: Dictionary
var _tried_before_history := false
var _discarded := false


static func data_context(diagnostics: bool) -> Dictionary:
	var root := DataPaths.root()
	var flow_root := root.path_join(DataPaths.FLOW_DIRECTORY)
	var flow_path := "" if diagnostics else flow_root.path_join(FLOW_DIRECTORY)
	var directory_ready := diagnostics or (FileAccess.file_exists(flow_path) and FileAccess.get_sha256(flow_path) == FLOW_SHA)
	var text_ready := FileAccess.file_exists(root.path_join(DataPaths.EXECUTION_MANIFEST)) \
		and DirAccess.dir_exists_absolute(root.path_join(DataPaths.TEXT_DIRECTORY))
	return {"root": root, "flow_root": flow_root, "flow_path": flow_path,
		"text_ready": text_ready, "directory_ready": directory_ready}


func request(context_id: int, diagnostics: bool) -> void:
	cancel()
	_mode = Domain.active_mode()
	_context_id = context_id
	_context = data_context(diagnostics)
	_requested = true
	if not _context.directory_ready or not _context.text_ready:
		_grant = {"status": "invalid"}
	elif _script == null and not _script_pending:
		_script_pending = ResourceLoader.load_threaded_request(PREPARATION, "Script") == OK
		if not _script_pending:
			_grant = {"status": "invalid"}


func poll() -> Dictionary:
	if _requested and _mode != Domain.active_mode():
		cancel()
	_poll_script()
	if not _requested:
		_reap_cancelled()
		return {}
	if not _grant.is_empty():
		return _grant
	if _script == null or not _reap_cancelled():
		return {}
	if _preparation == null:
		_start_history()
		if _history == null:
			_grant = {"status": "invalid"}
			return _grant
	if _reading != null:
		if _reading.is_alive():
			return {}
		var snapshot: Dictionary = _reading.wait_to_finish()
		_reading = null
		if snapshot.get("status") != "pending":
			_grant = snapshot
			return _grant
	if not _tried_before_history or not _history.is_alive():
		_tried_before_history = true
		_reading = Thread.new()
		var task := Callable(_preparation, "take_progress_snapshot").bind(PROFILE_KEY, _context_id)
		if _reading.start(task) != OK:
			_reading = null
			_grant = {"status": "invalid"}
	return _grant


func take_history() -> Dictionary:
	if _history == null or _mode != Domain.active_mode():
		return {}
	var work := {"preparation": _preparation, "worker": _history,
		"snapshot_worker": _reading, "context": _context.duplicate(), "trusted": _grant.get("status") == "ready"}
	_requested = false
	_preparation = null
	_history = null
	_reading = null
	return work


func cancel() -> void:
	_requested = false
	_tried_before_history = false
	_context = {}
	_grant = {}
	if _preparation != null:
		_preparation.cancel()
		_discarded = true


func stop() -> void:
	cancel()
	if _script_pending:
		ResourceLoader.load_threaded_get(PREPARATION)
		_script_pending = false
	if _reading != null:
		_reading.wait_to_finish()
		_reading = null
	if _history != null:
		_history.wait_to_finish()
		_history = null


func _poll_script() -> void:
	if not _script_pending or ResourceLoader.load_threaded_get_status(PREPARATION) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		return
	_script_pending = false
	_script = ResourceLoader.load_threaded_get(PREPARATION) as Script
	if _script == null and _requested:
		_grant = {"status": "invalid"}


func _start_history() -> void:
	_discarded = false
	_preparation = _script.new(_mode)
	_preparation.begin_progress_snapshot(PROFILE_KEY, _context_id, _context.flow_root, _context.flow_path, PROFILE_SCHEMA)
	_history = Thread.new()
	var task := Callable(_preparation, "prepare_navigation").bind(_context.flow_root, _context.flow_path,
		_context.text_ready, PROFILE_KEY, PROFILE_SCHEMA)
	if _history.start(task) != OK:
		_history = null
		_preparation.cancel()
		_preparation = null


func _reap_cancelled() -> bool:
	if not _discarded:
		return true
	if (_reading != null and _reading.is_alive()) or (_history != null and _history.is_alive()):
		return false
	if _reading != null:
		_reading.wait_to_finish()
		_reading = null
	if _history != null:
		_history.wait_to_finish()
		_history = null
	_preparation = null
	_discarded = false
	return true


# Shortlist existing files once per read. This is only a negative filter.
# Keep both archive generations, marks and final payload checks in Store.
# An inaccessible directory always falls back to the full scan.
static func ranking_keys(mode:="",roster:Variant=null)->Variant:
	Domain.finish_autosave()
	var root := Domain.save_root(mode)
	var current := DirAccess.open(root)
	if current == null:
		return {} if Domain.directory_status(root) == "absent" else null
	var keys := {}
	current.include_hidden = true
	if current.list_dir_begin() != OK:
		return null
	var file := current.get_next()
	while not file.is_empty():
		var leaf := file.to_lower()
		if leaf.ends_with(".a.save") or leaf.ends_with(".b.save"):
			keys[leaf.left(-7)] = true
			if roster!=null:
				var key:=leaf.left(-7)
				roster[key]=int(roster.get(key,0))|(1 if leaf.ends_with(".a.save") else 2)
		elif roster!=null and leaf.ends_with(".marks.cfg"):
			roster[leaf.left(-10)]=4
		file = current.get_next()
	current.list_dir_end()
	const ARCHIVE := "before-row-history-v4"
	if current.is_link(ARCHIVE):
		return null
	if current.dir_exists(ARCHIVE):
		var archive := DirAccess.open(root.path_join(ARCHIVE))
		if archive == null:
			return null
		archive.include_hidden = true
		if archive.list_dir_begin() != OK:
			return null
		file = archive.get_next()
		while not file.is_empty():
			keys[file.to_lower()] = true
			if roster!=null:roster[file.to_lower()]=4
			file = archive.get_next()
		archive.list_dir_end()
	return keys

# Unknown, inaccessible and archived candidates keep the full Session path.
static func may_have_slots() -> bool:
	var keys: Variant = ranking_keys()
	if keys == null:
		return true
	for key: String in keys:
		if key != "profile":
			return true
	return false
