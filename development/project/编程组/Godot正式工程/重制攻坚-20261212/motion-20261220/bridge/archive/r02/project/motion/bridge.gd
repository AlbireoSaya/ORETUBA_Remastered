extends Node
## One instance per formal Player. No autoload, file writes, audio ownership or scene replacement.
const Domain := preload("res://formal/progress_domain.gd")
const OWNER := &"_wingless_motion_owner"
const KEYS := ["resources", "actors", "events", "voice", "title"]
const RESET_ORDER := ["voice", "actors", "events", "title", "resources"]
const SOURCES := ["OT", "OTA", "OTV", "OTR", "NP", "Prelude"]
const BUDGET_MIB := {"static": 0, "low": 8, "standard": 24, "high": 48}
const AMBIENT_HZ := {"static": 0, "low": 12, "standard": 24, "high": 30}

var _host: Variant
var _nodes := {}
var _live := {}
var _unavailable := {}
var _loading := {}
var _profile_domain := ""
var _profile_epoch := -1
var _transition := ""
var _mode := "static"
var _automatic := ""
var _title_id := ""
var _scope := "idle"
var _row := {}
var _accepted := false
var _paused := false
var _story_paused := false
var _sheet: Control
var _card: Control
var _recovery_blocked := false
var _seeking := false
var _resetting := false
var _generation := 0


static func _owner(node: Node) -> Variant:
	while is_instance_valid(node):
		if node.has_meta(OWNER):
			var found: Variant = node.get_meta(OWNER)
			return found if is_instance_valid(found) and found.is_inside_tree() else null
		node = node.get_parent()
	return null


static func service(node: Node, key: String) -> Variant:
	var owner_bridge: Variant = _owner(node)
	return owner_bridge._request(key) if owner_bridge != null else null


static func story_context(node: Node) -> Dictionary:
	var owner_bridge: Variant = _owner(node)
	if owner_bridge != null and owner_bridge._story_live():
		return owner_bridge._row.duplicate(false)
	return {}


static func title_ready(node: Node) -> bool:
	var owner_bridge: Variant = _owner(node)
	return owner_bridge != null and not owner_bridge._domain().is_empty()


static func title_choices(node: Node) -> Array[Dictionary]:
	var choices: Array[Dictionary] = []
	var owner_bridge: Variant = _owner(node)
	if owner_bridge == null:
		return choices
	var domain: String = owner_bridge._domain()
	if not domain.is_empty():
		var rules: Variant = _script_for("endings")
		if rules != null:
			choices = rules.choices(owner_bridge._host._session._profile, domain)
	return choices


static func _script_for(key: String) -> Variant:
	var path := "res://motion/" + key + ".gd"
	if not ResourceLoader.exists(path, "Script"):
		return null
	var code: Variant = ResourceLoader.load(path, "Script")
	return code if code is Script and code.can_instantiate() else null


func bind_player(player: Node) -> void:
	_host = player
	set_process(false)
	_host.set_meta(OWNER, self)
	# On the live opening handoff this canvas may still have a different parent.
	_host._stage_canvas.set_meta(OWNER, self)
	_host.ready_to_play.connect(_ready_for_data)
	_host.progress_mode_changed.connect(_progress_changed)
	_host.state_changed.connect(_state_changed)
	_host._ui.preferences.setting_changed.connect(_setting_changed)
	_host._ui.gallery.visibility_changed.connect(_gallery_changed)
	_host._confirm.visibility_changed.connect(_sync_pause)
	# Title flow and gallery history can open Navigation directly, bypassing
	# Player._set_story_paused. The logical overlay is still set during hide().
	_host._navigation.visibility_changed.connect(_sync_pause)
	_card = _host.get_node_or_null("Title/Card") as Control
	if _card != null:
		_card.visibility_changed.connect(_sync_pause)
	var sheet: Node = _host.get_node_or_null("SystemSheet")
	if sheet != null:
		_sheet_changed(sheet, true)
	_host.child_entered_tree.connect(_sheet_changed.bind(true))
	_host.child_exiting_tree.connect(_sheet_changed.bind(false))
	# PlayerUI connected first and clears its pending ticket before our refresh.
	_host.quick_storage_finished.connect(_quick_finished)


func _exit_tree() -> void:
	_clear("exit")
	if not is_instance_valid(_host):
		return
	for container: Variant in [_host, _host._stage_canvas]:
		if is_instance_valid(container) and container.has_meta(OWNER) and container.get_meta(OWNER) == self:
			container.remove_meta(OWNER)
	_host = null


func profile_status(valid: bool) -> void:
	_profile_domain = Domain.active_mode() if valid else ""
	_profile_epoch = _host._progress_epoch


func _ready_for_data() -> void:
	_refresh("startup")


func _progress_changed(_state: Dictionary) -> void:
	# The earlier title notification is still inside the domain transaction.
	_refresh("domain")


func _state_changed(state: Dictionary) -> void:
	if state.get("kind") == "title":
		_transition = ""
		_accepted = false
		_refresh("title")


func _setting_changed(key: String, _value: Variant) -> void:
	if key in ["motion_quality", "motion_title", "reduce_motion"]:
		_refresh("preferences")


func _gallery_changed() -> void:
	_refresh("gallery")


func _sheet_changed(child: Node, entered: bool) -> void:
	if not is_instance_valid(_host):
		return
	if entered and child.name == &"SystemSheet" and child is Control:
		_sheet = child
		_sheet.visibility_changed.connect(_sync_pause)
	elif not entered and child == _sheet:
		# Sheet.dismiss() hides and renames before queue_free().
		_sheet = null
	else:
		return
	_sync_pause()


func quick_started() -> void:
	_sync_pause()


func _quick_finished(_id: int, mode: String, _status: String, _message: String) -> void:
	if mode == "load" and _host._quick_load_owner == 0 and _host._ui.pending_quick_load == null:
		_refresh("quick-finished")


func _domain() -> String:
	if not _host._title_data_initialized or not _host._available or _host._progress_modes.busy \
			or _profile_domain.is_empty() or _host._progress_epoch != _profile_epoch \
			or _transition == "restore" or _recovery_blocked or _host._restoring or _host._prelude_restore_pending \
			or _host._quick_load_owner != 0 or _host._ui.pending_quick_load != null:
		return ""
	var domain := Domain.active_mode()
	if domain not in ["personal", "cleared"] or domain != _profile_domain \
			or _host._navigation._history == null or domain != _host._navigation._history.progress_mode:
		return ""
	return domain


static func automatic_mode(threads: int, physical: int) -> String:
	return "standard" if threads > 4 and physical > 4294967296 else "low"


func _quality() -> String:
	var values: Dictionary = _host._ui.values
	if values.get("reduce_motion", false):
		return "static"
	match values.get("motion_quality", "off"):
		"high":
			return "high"
		"low":
			return "low"
		"auto":
			if _automatic.is_empty():
				_automatic = automatic_mode(OS.get_processor_count(), int(OS.get_memory_info().get("physical", 0)))
			return _automatic
	return "static"


func _resolve_title() -> String:
	var requested: Variant = _host._ui.values.get("motion_title", "auto")
	if requested == "auto" or not requested is String:
		return ""
	var domain := _domain()
	if domain.is_empty():
		return ""
	var rules: Variant = _script_for("endings")
	if rules == null:
		return ""
	return rules.resolve(requested, _host._session._profile, domain)


func _policy() -> Dictionary:
	var policy := {"mode": _mode, "title_id": _title_id,
			"cache_bytes": int(BUDGET_MIB[_mode]) * 1048576, "ambient_hz": int(AMBIENT_HZ[_mode])}
	for key: String in KEYS:
		policy[key] = _allowed(key)
	return policy


func _in_gallery() -> bool:
	return _host._overlay == _host._ui.gallery and _host._ui.gallery.visible


func _refresh(reason: String) -> void:
	if _resetting or not is_instance_valid(_host):
		return
	var next_mode := _quality()
	if not _host._title_data_initialized or not _host._available or _host._progress_modes.busy:
		next_mode = "static"
	var next_scope := "idle"
	var next_title := ""
	if next_mode != "static" and _transition.is_empty():
		if _in_gallery() and _host._age_rating.ready:
			next_scope = "gallery"
		elif _host._playing and _accepted:
			next_scope = "story"
		elif not _host._playing and _host._title.visible:
			next_scope = "title"
			next_title = _resolve_title()
	if next_mode == _mode and next_scope == _scope and next_title == _title_id and reason != "domain":
		_sync_pause()
		return
	_clear(reason)
	_mode = next_mode
	_title_id = next_title
	_sync_pause()
	if next_scope == "story":
		visit(_host._state)
	elif next_scope == "gallery":
		_scope = next_scope
		_sync_pause()
	elif next_scope == "title":
		_scope = next_scope
		_sync_pause()
		if not _title_id.is_empty():
			_request("title")


# Player calls this only after accepting the row, before any corresponding stage updates.
func visit(state: Dictionary, restored := false) -> void:
	if _recovery_blocked:
		# A discarded rollback can leave the original line in Player._state
		# even though its pixels were never successfully reinstalled.
		if _transition != "restore" or state.get("source") != "Prelude" or state.get("prelude_restored") != true:
			return
		_recovery_blocked = false
	_transition = ""
	_accepted = true
	if _mode == "static":
		return
	if not _host._playing or not _host._available or not _host._title_data_initialized \
			or _host._progress_modes.busy or not _host._age_rating.ready or _in_gallery() \
			or state.get("kind") not in ["line", "action", "choice"]:
		_clear("no-row")
		return
	var ref: Dictionary = _host._reference(state)
	if not valid_reference(ref) or not _host._age_rating.protected_interval(ref).is_empty():
		_clear("protected")
		return
	for field: String in ["source", "scene", "step"]:
		if state.has(field) and str(state[field]) != str(ref[field]):
			_clear("ambiguous")
			return
	var first := _scope != "story" or restored
	for field: String in ["source", "scene", "epoch", "visit_id"]:
		if _row.get(field) != ref.get(field):
			first = true
	if first:
		_clear("restore" if restored else "scene")
		_scope = "story"
		set_process(true)
	_row = {"source": ref.source, "scene": ref.scene, "step": ref.step}
	for field: String in ["epoch", "visit_id"]:
		if ref.has(field):
			_row[field] = ref[field]
	var seeking := _fast()
	if seeking != _seeking:
		_seek(seeking)
	elif first:
		_sync_pause()
		_rebind()


static func valid_reference(ref: Dictionary) -> bool:
	var scene: Variant = ref.get("scene")
	var step: Variant = ref.get("step")
	if ref.get("source") not in SOURCES or not scene is String or scene.strip_edges().is_empty():
		return false
	return (step is int and step >= 0) or (step is String and not step.strip_edges().is_empty())


func retire(reason: String) -> void:
	if reason in ["title", "entry", "chapter", "recall"]:
		_recovery_blocked = false
	_transition = reason
	_accepted = false
	_clear(reason)


func recovery_installed() -> void:
	_recovery_blocked = false


func reject_recovery() -> void:
	_recovery_blocked = true
	retire("recovery-failed")


func recover_previous(proven := true) -> void:
	# Synchronous Prelude failures return before the replacement is published.
	# For normal slots, Player must establish both runtime and stage recovery.
	if _transition != "restore":
		return
	if not proven or _recovery_blocked:
		reject_recovery()
		return
	_transition = ""
	_accepted = _host._playing
	_refresh("rollback")


func pause_story(value: bool) -> void:
	_story_paused = value
	_sync_pause()


func _sync_pause() -> void:
	if _resetting or not is_instance_valid(_host):
		return
	var value: bool = _host._confirm.visible or _host._navigation.visible or (_sheet != null and _sheet.visible) \
			or _host._quick_load_owner != 0 or _host._ui.pending_quick_load != null \
			or (_scope == "title" and _card != null and _card.visible) \
			or (_scope != "gallery" and (_host._overlay != null or (_scope == "story" and _story_paused)))
	if value == _paused:
		return
	_paused = value
	for key: String in _live:
		_nodes[key].set_paused(value)
	if not value:
		_rebind()


func _fast() -> bool:
	return _host._restoring or _host._applying_route or _host._prelude_restore_pending \
			or _host._quick_load_owner != 0 or _host._ui.pending_quick_load != null \
			or _host._ui.mode == "快进" or not _host._force_skip_keys.is_empty() \
			or not _host._chapter_modifier_keys.is_empty() or not _host._np_fast_input.is_empty()


func _process(_delta: float) -> void:
	# Active story only. No timers, counters, archive access or scene traversal.
	if _scope == "story":
		var seeking := _fast()
		if seeking != _seeking:
			_seek(seeking)


func enter_fast() -> void:
	if _scope == "story" and not _seeking:
		_seek(true)


func _seek(value: bool) -> void:
	_seeking = value
	if value:
		_release("seek")
	else:
		_sync_pause()
		_rebind()


func _story_live() -> bool:
	return _scope == "story" and not _resetting and not _paused and not _seeking \
			and _host._playing and _host._overlay == null and not _host._confirm.visible \
			and not _host._progress_modes.busy and not _fast() and not _row.is_empty()


func _allowed(key: String) -> bool:
	if _mode == "static" or _scope == "idle" or _resetting or _seeking or _host._progress_modes.busy:
		return false
	match _scope:
		"story":
			return key in ["actors", "events", "voice", "resources"] and _story_live()
		"gallery":
			return key in ["events", "resources"] and _in_gallery() and not _paused
		"title":
			return key in ["title", "resources"] and not _title_id.is_empty() \
					and not _host._playing and _host._title.visible \
					and _host._quick_load_owner == 0 and _host._ui.pending_quick_load == null
	return false


func _request(key: String) -> Variant:
	if not _allowed(key) or _unavailable.has(key) or _loading.has(key):
		return null
	if _live.has(key):
		return _nodes[key]
	if key != "resources" and _request("resources") == null:
		return null
	_loading[key] = true
	var generation := _generation
	var instance: Variant = _nodes.get(key)
	if instance == null:
		var code: Variant = _script_for(key)
		if code != null:
			instance = code.new()
		if not _compatible(instance):
			if instance is Node:
				instance.free()
			_unavailable[key] = true
			_loading.erase(key)
			return null
		instance.name = key
		_nodes[key] = instance
		add_child(instance)
		instance.setup(_host)
	if instance.has_method("set_seeking"):
		instance.set_seeking(false)
	instance.configure(_policy())
	instance.set_paused(_paused)
	_loading.erase(key)
	if generation != _generation or not _allowed(key):
		instance.reset("aborted")
		return null
	if key == "resources" and (not instance.has_method("available") or not instance.available()):
		_unavailable[key] = true
		instance.reset("unavailable")
		return null
	_live[key] = true
	return instance


static func _compatible(instance: Variant) -> bool:
	if not instance is Node:
		return false
	for method: String in ["setup", "configure", "set_paused", "reset"]:
		if not instance.has_method(method):
			return false
	return true


func _rebind() -> void:
	if not _story_live():
		return
	for key: String in ["actors", "events"]:
		var group := &"_formal_portrait_candidates" if key == "actors" else &"_formal_event_candidates"
		if _nodes.has(key) or get_tree().has_group(group):
			var instance: Variant = _request(key)
			if instance != null and instance.has_method("rebind"):
				instance.rebind()


func _clear(reason: String) -> void:
	set_process(false)
	_scope = "idle"
	_title_id = ""
	_row = {}
	_seeking = false
	_release(reason)


func _release(reason: String) -> void:
	_resetting = true
	_generation += 1
	for key: String in RESET_ORDER:
		if not _live.has(key):
			continue
		var instance: Variant = _nodes[key]
		if _seeking and instance.has_method("set_seeking"):
			instance.set_seeking(true)
		instance.reset(reason)
	_live.clear()
	_resetting = false


func snapshot() -> Dictionary:
	# Read-only, on-demand. Does not cause any dynamic module to instantiate.
	var active := {}
	var cache_bytes := 0
	for key: String in KEYS:
		active[key] = 0
		if not _live.has(key):
			continue
		var instance: Variant = _nodes[key]
		if key == "resources" and instance.has_method("cache_bytes"):
			cache_bytes = instance.cache_bytes()
		if key == "resources" or not _paused:
			active[key] = instance.active_count() if instance.has_method("active_count") else -1
	return {"mode": _mode, "scope": _scope, "paused": _paused, "seeking": _seeking,
			"title_id": _title_id, "modules": _nodes.keys(), "active": active,
			"recovery_blocked": _recovery_blocked,
			"cache_bytes": cache_bytes, "ambient_hz": AMBIENT_HZ[_mode], "generation": _generation}
