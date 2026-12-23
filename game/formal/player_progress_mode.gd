extends RefCounted

const Storage := preload("res://formal/player_storage.gd")
const Prepare := preload("res://formal/title_startup_preparation.gd")
const Paths := preload("res://formal/data_paths.gd")
const PreludeGate := preload("res://formal/prelude_six_chapter_gate.gd")
const RESUME_KEY := "mode-resume"

var busy := false
var message := ""
var _ticket := {}
var _worker: Thread
var _preparation: Prepare
var _source_mode := ""


func state(host) -> Dictionary:
	var ready: bool = host._title_data_initialized and host._available
	return {"active":_source_mode if busy else Storage.active_mode(), "busy":busy, "available":ready and not busy and can_leave(host, true),
		"message":message, "can_resume":ready and not busy and not host._playing and Storage.has_revision(RESUME_KEY)}


func can_leave(host, allow_title_load := false) -> bool:
	var title_load: bool = allow_title_load and not host._playing and host._overlay == host._slots and host._slot_mode == "load"
	if (host._storage_busy or host._restoring or host._prelude_restore_pending or host._quick_load_owner != 0
			or host._ui.pending_quick_load != null or host._confirm.visible or not host._np_driver_transfer.is_empty()
			or not host._opening_handoff.is_empty() or host._title_preparation != null
			or (host._overlay != null and host._overlay != host._settings and not title_load)):
		return false
	if not host._playing:
		return true
	return (host._state.get("kind") in ["line","choice"] and not host._cinema_owns_input()
		and host._chapter_skip_menu.is_empty() and not host._session.replay_projection_active()
		and host._session.np_r10_storage_allowed("save") and not host._session.flow_ota_cold_opening_active())


func _finish(host, note: String) -> Dictionary:
	busy = false
	host._storage_busy = false
	message = note
	var result := state(host)
	if result.active != _source_mode and host._navigation.has_method("refresh_progress_mode"):
		host._navigation.call("refresh_progress_mode")
	host.progress_mode_changed.emit(result)
	return result


func request(host, mode: String) -> Dictionary:
	if busy:
		return state(host)
	if mode not in ["personal","cleared"]:
		message = "未知进度类型。"
		return state(host)
	if mode == Storage.active_mode():
		message = ""
		return state(host)
	if not state(host).available or not can_leave(host):
		message = "请在标题或可保存的正文位置切换进度。"
		return state(host)
	_source_mode = Storage.active_mode()
	busy = true
	host._storage_busy = true
	message = "正在准备进度……"
	host.progress_mode_changed.emit(state(host))
	# Capture while the current domain still owns both the live runtime and the filesystem.
	var note := _preserve_source(host)
	if not note.is_empty():
		return _finish(host, note)
	_ticket = Storage.prepare_mode_switch(mode)
	if _ticket.is_empty():
		return _finish(host, "暂时无法切换存档目录，请重试。")
	host._set_story_paused(true)
	var flow: String = Paths.flow_dir()
	var path: String = "" if host._flow_diagnostics() else flow.path_join(host.FLOW_DIRECTORY)
	_preparation = Prepare.new()
	var task := _preparation.prepare_mode_profile.bind(flow, path, mode)
	_worker = Thread.new()
	if _worker.start(task) != OK:
		_worker = null
		_install(host, task.call(), path)
	else:
		_wait_for_target(host, path)
	return state(host)


func _preserve_source(host) -> String:
	if not host._playing:
		return "" if host._flush_profile() else "当前进度写入失败，请重试。"
	if host._prelude_active():
		var mark: Dictionary = host._prelude_opening.capture_read_checkpoint()
		if mark.is_empty():
			return "这段前奏诗暂时不能保存，请到下一句再切换。"
		if not Storage.write(RESUME_KEY, mark, {"product":host.PreludeOpening.PRODUCT}, _source_mode):
			return "当前位置写入失败，请重试。"
		return "" if host._flush_profile() else "当前进度写入失败，请重试。"
	var result: Dictionary = host._write_slot(RESUME_KEY, host._bookmark())
	return "" if result.get("status") == "saved" else str(result.get("message", "当前位置写入失败。"))


func _wait_for_target(host, path: String) -> void:
	while _worker != null and _worker.is_alive():
		await host.get_tree().process_frame
		if not is_instance_valid(host) or not host.is_inside_tree():
			return
	if _worker != null:
		var prepared: Dictionary = _worker.wait_to_finish()
		_worker = null
		_install(host, prepared, path)


func _install(host, prepared: Dictionary, path: String) -> void:
	_preparation = null
	if (not prepared.has("history") or not prepared.has("choice_proof")
			or prepared.get("profile_invalid", true) or not prepared.get("prelude_log_ok", false)):
		Storage.cancel_mode_switch(_ticket)
		_ticket = {}
		host._set_story_paused(host._overlay != null)
		_finish(host, "目标进度无法完整读取，仍在原进度。")
		return
	if not Storage.commit_mode_switch(_ticket):
		Storage.cancel_mode_switch(_ticket)
		_ticket = {}
		host._set_story_paused(host._overlay != null)
		_finish(host, "切换记录写入失败，仍在原进度。请重试。")
		return
	_ticket = {}
	host._install_progress_domain(prepared, path)
	_finish(host, "已切换到全通进度。" if Storage.active_mode() == "cleared" else "已切换到个人进度。")


func shutdown() -> void:
	if _preparation != null:
		_preparation.cancel()
	if _worker != null:
		_worker.wait_to_finish()
		_worker = null
	_preparation = null
	if not _ticket.is_empty():
		Storage.cancel_mode_switch(_ticket)
		_ticket = {}


func resume(host) -> Dictionary:
	var readiness := state(host)
	if not readiness.available or not readiness.can_resume:
		return {"ok":false, "message":"当前没有可继续的切换位置。"}
	var read: Dictionary = host._read_slot(RESUME_KEY)
	var payload: Dictionary = read.get("payload", {})
	if PreludeGate.is_checkpoint(payload):
		if not host.PreludeOpening.preflight_read_checkpoint(Paths.root(), payload, int(payload.get("identity", {}).get("chapter_row", -1))):
			return {"ok":false, "message":"前奏诗位置无法核对。"}
		var route: Dictionary = host._navigation._history.prelude_entry_for_row(payload.identity.chapter_row)
		if route.is_empty() or not host._flow_entry_available(route):
			return {"ok":false, "message":"前奏诗章节入口不可用。"}
		if not host._ensure_full_presentation():
			return {"ok":false, "message":host.PRESENTATION_LOAD_ERROR}
		if host._overlay != null:
			host._close_overlay()
		host._begin_product(host.PreludeOpening.PRODUCT, route.merged({"checkpoint":payload}, true))
		return {"ok":true, "message":"正在恢复前奏诗位置。"}
	host._storage_busy = true
	var ok: bool = host._restore_slot(RESUME_KEY, read)
	host._storage_busy = false
	return {"ok":ok, "message":"已继续上次位置。" if ok else "无法恢复该位置。"}
