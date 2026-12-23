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
var _accepted_state := {}
var _accepted_epoch := -1
var _cut_token := ""
var _stock_nodes := {}
var _stock_page := {}
var _stock_paused := false
var _paused := false
var _story_paused := false
var _sheet: Control
var _card: Control
var _recovery_blocked := false
var _choice_receipt := {}
var _seeking := false
var _resetting := false
var _generation := 0


# These flags mean that the real actor pass has reached frame_post_draw in
# this player. They make no assertion about an on-disk driver cache.
var _portrait_drawn := 0
var _portrait_turn := 0
var _portrait_restore := {}


func _portrait_mask(stage: Node = null) -> int:
	if not _live.has("actors") or not _story_live():
		return 0
	var actors: Variant = _nodes.get("actors")
	if not is_instance_valid(actors) or not actors.has_method("_visible"):
		return 0
	var bits := 0
	for entry: Dictionary in actors._actors.values():
		var slot: Variant = entry.slot
		if not is_instance_valid(slot) or slot.is_queued_for_deletion() or not slot.is_visible_in_tree() \
				or not actors._visible(entry) or not slot.is_ready_to_draw() or slot.get_parent() != entry.node:
			continue
		if stage != null and (entry.origin != "OT" or entry.link.kind != "stage" or entry.link.owner.get_ref() != stage):
			continue
		var paint: Variant = slot.material
		if not paint is ShaderMaterial or paint.shader == null or paint.shader.resource_path != "res://motion/actors/display.gdshader":
			continue
		bits |= 1
		var drawing: Variant = slot._shown
		if drawing.facial and is_instance_valid(drawing._sprite):
			var face: Variant = drawing._sprite.material
			if face is ShaderMaterial and face.shader != null and face.shader.resource_path == "res://motion/faces/portrait.gdshader":
				bits |= 2
		if bits == 3:
			break
	return bits


func _portrait_post_draw() -> void:
	_portrait_drawn |= _portrait_mask()


func restored_voice_check(state: Dictionary) -> Callable:
	if _portrait_drawn == 3 or _mode == "static" or _unavailable.has("resources") or _unavailable.has("actors") \
			or state.get("kind") != "line" or state.get("source") != "OT" or _fast() or _host._progress_modes.busy:
		return Callable()
	var ref: Dictionary = _host._reference(state)
	if ref.get("source") != "OT" or not valid_reference(ref) or not _host._age_rating.ready \
			or not _host._age_rating.protected_interval(ref).is_empty():
		return Callable()
	return _restored_voice_status.bind(state, ref, _host._progress_epoch, _portrait_turn)


# -2 parks a valid receipt, -1 cancels it. Zero preserves an unmodified
# static fallback. Positive means this visible stage still needs a first draw.
func _restored_voice_status(state: Dictionary, ref: Dictionary, epoch: int, turn: int) -> int:
	if not is_inside_tree() or not is_instance_valid(_host) or turn != _portrait_turn \
			or epoch != _host._progress_epoch or epoch != _accepted_epoch or not _host._playing \
			or not _accepted or _recovery_blocked or not _transition.is_empty() \
			or not is_same(_accepted_state, state) or not is_same(_host._state, state) \
			or state.get("kind") != "line" or _host._reference(state) != ref \
			or not _host._age_rating.ready or not _host._age_rating.protected_interval(ref).is_empty():
		return -1
	if _host._ui.mode == "快进" or not _host._force_skip_keys.is_empty() or not _host._chapter_modifier_keys.is_empty() \
			or not _host._np_fast_input.is_empty() or _host._applying_route or _host._restoring:
		return -1
	if _host._progress_modes.busy:
		return -2 if _preserving_voice_source(epoch) else -1
	# A parked owner can still be serialized at the exact offset. It must not start here.
	if _paused or _story_paused or _loading_bookmark():
		return -2
	if _seeking:
		return -1
	if _mode == "static":
		return 0
	if not _story_live():
		return -1
	return _portrait_mask(_host._presentation._stage) & ~_portrait_drawn


# A canceled directory load may leave the same OT line in place. A confirmed
# rollback of the saved Session creates a new event and epoch. Only a pending
# reservation on the old, demonstrably current line may cross either boundary.
func _before_voice_restore() -> Dictionary:
	if not _accepted or not is_instance_valid(_host) or not _host._playing or not is_same(_accepted_state, _host._state):
		return {}
	var p: Variant = _host._presentation
	if not is_instance_valid(p) or not p.has_method("_portrait_receipt_valid") or not p._portrait_receipt_valid():
		return {}
	var held: Dictionary = p._portrait_voice
	return {"host":p.get_instance_id(), "player":held.player, "stream":held.stream, "path":held.path,
		"offset":held.offset, "generation":held.generation, "state":_host._state,
		"ref":_host._reference(_host._state), "domain":_accepted_epoch, "turn":_portrait_turn+1}


func _rollback_voice_check(ticket: Dictionary, previous: Dictionary, state: Dictionary) -> Callable:
	if ticket.is_empty() or _recovery_blocked or not is_instance_valid(_host) or not _host._playing \
			or ticket.turn != _portrait_turn or ticket.domain != _host._progress_epoch or _host._progress_modes.busy \
			or not is_instance_valid(_host._presentation) or _host._presentation.get_instance_id() != ticket.host \
			or state.get("kind") != "line" or not _host._age_rating.ready:
		return Callable()
	var ref: Dictionary = _host._reference(state)
	if not valid_reference(ref) or ref.get("source") != "OT" or not _host._age_rating.protected_interval(ref).is_empty():
		return Callable()
	if previous.is_empty():
		if not is_same(ticket.state,state) or ticket.ref != ref:
			return Callable()
	else:
		var prior: Dictionary = previous.get("event",{})
		if prior.get("kind") != "line" or _host._reference(prior) != ticket.ref \
				or previous.get("epoch") != ticket.ref.get("epoch") or previous.get("visit_id") != ticket.ref.get("visit_id") \
				or not ref.has("epoch") or ref.get("epoch") == ticket.ref.get("epoch") \
				or not ref.has("visit_id") or ref.visit_id != ticket.ref.get("visit_id"):
			return Callable()
		for field: String in ["source","scene","step"]:
			if ref.get(field) != ticket.ref.get(field) or state.get(field) != ref.get(field) \
					or previous.get("reference",{}).get(field) != ref.get(field):
				return Callable()
	return _restored_voice_status.bind(state,ref,_host._progress_epoch,_portrait_turn)


func recover_slot_voice(previous: Dictionary) -> void:
	var ticket := _portrait_restore
	_portrait_restore = {}
	if ticket.is_empty() or not _accepted or not _transition.is_empty() or not is_same(_accepted_state,_host._state):
		return
	var check := _rollback_voice_check(ticket, previous, _host._state)
	if not check.is_valid():
		return
	var p: Variant = _host._presentation
	var held: Dictionary = p._portrait_voice
	if not p._portrait_player_matches() or held.player != ticket.player or held.stream != ticket.stream \
			or held.generation != ticket.generation or held.path != ticket.path or held.offset != ticket.offset:
		return
	held.check = check


func rebuilt_voice_check(previous: Dictionary, state: Dictionary, visual: Dictionary) -> Callable:
	var ticket := _portrait_restore
	_portrait_restore = {}
	if ticket.is_empty() or not visual.get("sounds",{}).has("voice"):
		return Callable()
	var sound: Dictionary = visual.sounds.voice
	var check := _rollback_voice_check(ticket,previous,state)
	if not previous.is_empty() and check.is_valid() and sound.get("path") == ticket.path \
			and sound.get("position") == ticket.offset and sound.get("loop") == false:
		return check
	# This is the temporary pre-transition snapshot, never the saved slot.
	# Do not start an unproven pending voice on a failed stage rollback.
	visual.sounds = visual.sounds.duplicate(false)
	visual.sounds.erase("voice")
	return Callable()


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


# Static pose cuts call this at the replacement request only. It must not
# construct a service, touch an archive, or turn on per-frame processing.
static func stock_context(node: Node) -> Dictionary:
	var owner_bridge: Variant = _owner(node)
	return owner_bridge._stock_context() if owner_bridge != null else {}


# The native OT page asks only once, before its original transition starts.
# This decision cannot register a cover, acquire a service, or unpause a clock.
static func cut_context(node: Node) -> Dictionary:
	var owner_bridge: Variant = _owner(node)
	return owner_bridge._stock_context(true, node) if owner_bridge != null else {}


# Aya's original offscreen pair exists only during the synchronous render
# submission. No permission to install a layer, retain a texture or start a service.
static func aya06_context(stage: Node, runtime: RefCounted, site: int, render: Dictionary) -> Dictionary:
	var owner_bridge: Variant = _owner(stage)
	if owner_bridge == null or not is_instance_valid(runtime) or render.is_empty():
		return {}
	return owner_bridge._page_context(true, stage, runtime, site, render)


func _live_cut(node: Node) -> bool:
	return is_instance_valid(_host) and not _cut_token.is_empty() and _host._action_token == _cut_token and _host._state.get("token") == _cut_token \
			and is_instance_valid(_host._presentation) and node == _host._presentation._stage \
			and node.get_parent() == _host._presentation and node.is_inside_tree() and not node.is_queued_for_deletion()


func _reading_cut() -> bool:
	# A normal click or timed read may submit this same native action before
	# Ctrl advances a line, or finish it after release. Only the live command
	# and its stage own the decision. Other seek sources remain excluded.
	return _host._ui.mode in ["", "自动", "快进"] \
			and not _host._restoring and not _host._applying_route and not _host._prelude_restore_pending \
			and _host._quick_load_owner == 0 and _host._ui.pending_quick_load == null \
			and _host._chapter_modifier_keys.is_empty() and _host._np_fast_input.is_empty() \
			and _host._chapter_line.is_empty() and _host._chapter_skip_menu.is_empty()


func _stock_context(cut := false, stage: Node = null) -> Dictionary:
	return _page_context(cut, stage)


func _page_context(cut: bool, stage: Node, runtime: Variant = null, site := -1, render: Variant = null) -> Dictionary:
	if cut and (not is_instance_valid(stage) or not _live_cut(stage)):
		return {}
	var reading := cut and _reading_cut()
	if cut and not reading:
		return {}
	if not _accepted or not _transition.is_empty() or _resetting or (_seeking and not reading) or _paused or _story_paused \
			or not _host._playing or _host._overlay != null or _host._confirm.visible or (_fast() and not reading) \
			or _accepted_epoch != _host._progress_epoch or not is_same(_accepted_state, _host._state) \
			or not _host._age_rating.ready or _domain().is_empty():
		return {}
	var state: Dictionary = _host._state
	if state.get("kind") not in ["line", "action", "choice"]:
		return {}
	var ref: Dictionary = _host._reference(state)
	if not valid_reference(ref) or not _host._age_rating.protected_interval(ref).is_empty():
		return {}
	if runtime != null:
		if not cut or not _aya06_page(state, ref, runtime, site, render):
			return {}
	elif cut and (ref.source != "OT" or state.get("kind") != "action" or not state.get("action") is Dictionary \
			or state.action.get("command") != "ot.stage_approx"):
		return {}
	var result := {}
	for field: String in ["source", "scene", "step", "epoch", "visit_id"]:
		if ref.has(field):
			if state.has(field) and str(state[field]) != str(ref[field]):
				return {}
			result[field] = ref[field]
	return result


func _aya06_page(state: Dictionary, ref: Dictionary, runtime: Variant, site: int, render: Variant) -> bool:
	if ref.source != "OTR" or ref.scene not in ["s03c_06a.tob", "s03c_06b.tob", "s03c_06c.tob"] \
			or state.get("kind") != "action" or not state.get("action") is Dictionary \
			or state.action.get("command") != "otr.aya06_program" or site < 0 or not render is Dictionary:
		return false
	var presentation: Variant = _host._presentation
	if runtime != presentation._otr_aya06 or not runtime._active.is_empty() or not runtime._fault.is_empty() \
			or runtime._owner.get("generation") != presentation._generation:
		return false
	var running: Dictionary = runtime._running
	if running.is_empty() or not is_same(running, state.action.get("aya06_scope")) \
			or running.get("id") != state.action.get("id") or running.get("id") != "otr-aya06:%s:%s" % [ref.scene, ref.step] \
			or not running.get("source_owner") is String or running.source_owner.is_empty() \
			or running.source_owner != runtime._owner.get("source_owner"):
		return false
	for field: String in ["scene", "epoch", "visit_id"]:
		if not ref.has(field) or ref[field] != running.get(field) or ref[field] != runtime._owner.get(field):
			return false
	if ref.step != running.get("step"):
		return false
	# The native owner is already traversing this verified group. Require its
	# actual dictionary, not a second lookup by inferred line/offset arithmetic.
	var rows: Array = runtime._program.scenes.get(ref.scene, {}).get("groups", {}).get(ref.step, [])
	for row: Dictionary in rows:
		if not is_same(row.get("render"), render):
			continue
		var origin: Dictionary = row.get("origin_site", {})
		if origin.get("start") != site or render.get("from") == render.get("to"):
			return false
		var effect: Dictionary = render.get("effect", {})
		if origin.get("native") == "op103":
			return effect.get("type") == -1 and render.get("ms") == 300
		return origin.get("native") == "op96" and effect.get("type") == 2 and render.get("ms") == 500 \
				and ((ref.scene == "s03c_06a.tob" and site == 8090) or (ref.scene == "s03c_06b.tob" and site in [3767, 3996]))
	return false


# The native page owns these transient cover nodes. Register after attaching
# and after both drawings have been admitted. No optional service is loaded.
static func watch_stock(origin: Node, receiver: Node, context: Dictionary) -> bool:
	var owner_bridge: Variant = _owner(origin)
	if owner_bridge == null or not is_instance_valid(receiver) or _owner(receiver) != owner_bridge:
		return false
	return owner_bridge._watch_stock(receiver, context)


static func stock_state(receiver: Node) -> int:
	var owner_bridge: Variant = _owner(receiver)
	if owner_bridge == null or not owner_bridge._stock_nodes.has(receiver.get_instance_id()):
		return -1
	return owner_bridge._stock_clock()


func _watch_stock(receiver: Node, context: Dictionary) -> bool:
	if context.is_empty() or not receiver.is_inside_tree() or receiver.is_queued_for_deletion() \
			or not receiver.has_method(&"stock_status") or _stock_context() != context:
		return false
	var key := receiver.get_instance_id()
	if _stock_nodes.has(key):
		return false
	if _stock_nodes.is_empty():
		_stock_page = context.duplicate(false)
		_stock_paused = false
	_stock_nodes[key] = weakref(receiver)
	receiver.tree_exiting.connect(_forget_stock.bind(key), CONNECT_ONE_SHOT)
	return true


func _forget_stock(key: int) -> void:
	_stock_nodes.erase(key)
	if _stock_nodes.is_empty():
		_stock_page = {}


func _stock_clock() -> int:
	# Only short-lived layer owners call this before advancing. No profile,
	# scene, script or resource lookup on this path.
	if _resetting or _seeking or not _accepted or not _transition.is_empty() or _recovery_blocked \
			or not _host._playing or _host._progress_modes.busy or _accepted_epoch != _host._progress_epoch \
			or not _host._age_rating.ready or not is_same(_accepted_state, _host._state) or _fast():
		return -1
	if _paused or _story_paused or _host._overlay != null or _host._confirm.visible:
		return 0
	return 1


func _stock_signal(status: int) -> void:
	if _stock_nodes.is_empty() or (status >= 0 and _stock_paused == (status == 0)):
		return
	_stock_paused = status == 0
	var pending := _stock_nodes.values()
	if status < 0:
		_stock_nodes.clear()
		_stock_page = {}
	for weak: WeakRef in pending:
		var receiver: Variant = weak.get_ref()
		if is_instance_valid(receiver) and receiver.is_inside_tree() and not receiver.is_queued_for_deletion():
			receiver.stock_status(status)


func _stock_changed(restored: bool) -> void:
	if restored:
		_stock_signal(-1)
		return
	var current := _stock_context()
	for field: String in ["source", "scene", "epoch", "visit_id"]:
		if current.get(field) != _stock_page.get(field):
			_stock_signal(-1)
			return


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
	_host._ui.gallery_visibility_changed.connect(_gallery_changed)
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
	if RenderingServer.frame_post_draw.is_connected(_portrait_post_draw):
		RenderingServer.frame_post_draw.disconnect(_portrait_post_draw)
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


func _preserving_voice_source(epoch: int) -> bool:
	# _preserve_source snapshots the OLD domain after setting busy, but before
	# requesting any storage switch. Only the verified source can serialize the
	# pending offset. This exception never allows playback during a switch.
	if not _host._title_data_initialized or not _host._available or epoch != _profile_epoch \
			or not _host._progress_modes._ticket.is_empty() or _host._navigation == null or _host._navigation._history == null:
		return false
	var source := Domain.active_mode()
	return source in ["personal", "cleared"] and source == _profile_domain \
			and source == _host._progress_modes._source_mode and source == _host._navigation._history.progress_mode


func _pause_reserved_voice(value: bool) -> void:
	if not _host._playing:
		return
	var p: Variant = _host._presentation
	if is_instance_valid(p) and p.has_method("_pause_portrait_voice"):
		p._pause_portrait_voice(value)


func _progress_changed(_state: Dictionary) -> void:
	# The earlier title notification is still inside the domain transaction.
	_refresh("domain")
	if not _host._progress_modes.busy and not _paused:
		_pause_reserved_voice(false)


func _state_changed(state: Dictionary) -> void:
	if state.get("kind") == "title":
		_transition = ""
		_cut_token = ""
		_accepted = false
		_accepted_state = {}
		_accepted_epoch = -1
		_refresh("title")


func _setting_changed(key: String, _value: Variant) -> void:
	if key in ["motion_quality", "motion_title", "reduce_motion", "motion_art"]:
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
		# The queued voice resume runs before the next process tick.
		# Only a pending OT tail needs its temporary load seek released here.
		var p: Variant = _host._presentation
		if _scope == "story" and _seeking and not _fast() and is_instance_valid(p) and p.has_method("_portrait_player_matches") and p._portrait_player_matches():
			_seek(false)
		_refresh("quick-finished")


func _domain() -> String:
	if _transition == "restore" or _recovery_blocked:
		return ""
	return _committed_domain()


func _committed_domain() -> String:
	if not _host._title_data_initialized or not _host._available or _host._progress_modes.busy \
			or _profile_domain.is_empty() or _host._progress_epoch != _profile_epoch \
			or _host._restoring or _host._prelude_restore_pending \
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
	return _host._ui.is_gallery(_host._overlay) and _host._ui.gallery.visible


func _refresh(reason: String) -> void:
	if _resetting or not is_instance_valid(_host):
		return
	var next_mode := _quality()
	# The title has its own choice. Turning off artwork must not force
	# the title, original stage effects or the film player to go static.
	if (_host._playing or _in_gallery()) and not _host._ui.values.get("motion_art",true):
		next_mode = "static"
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
		visit(_host._state, false, false)
	elif next_scope == "gallery":
		_scope = next_scope
		_sync_pause()
	elif next_scope == "title":
		_scope = next_scope
		_sync_pause()
		if not _title_id.is_empty():
			_request("title")


# Player calls this only after accepting the row, before any corresponding stage updates.
func visit(state: Dictionary, restored := false, published := true) -> void:
	if not _choice_receipt.is_empty():
		# The original controller publishes synchronously inside restore_reached_choice.
		# Keep the gate shut until that exact call has returned its result.
		_choice_receipt.calls += 1
		_choice_receipt.seen = state
		return
	if _recovery_blocked:
		# A discarded rollback can leave the original line in Player._state
		# even though its pixels were never successfully reinstalled.
		if _transition != "restore" or state.get("source") != "Prelude" or state.get("prelude_restored") != true:
			return
		_recovery_blocked = false
	# A policy refresh or rollback can revisit the same page. Only an original
	# action is published before Player sets its token and runs the native stage.
	_cut_token = ""
	if published and not restored and _transition.is_empty() and not is_same(_accepted_state, state) \
			and state.get("kind") == "action" and state.get("token") is String \
			and state.get("action") is Dictionary and state.action.get("command") in ["ot.stage_approx", "otr.aya06_program"] and _reading_cut():
		_cut_token = state.token
	_transition = ""
	_accepted = true
	_accepted_state = state
	_accepted_epoch = _host._progress_epoch
	if not _stock_nodes.is_empty():
		_stock_changed(restored)
	# A first story visit can arrive directly from a live title.
	if _mode!="static" and _host._playing and not _host._ui.values.get("motion_art",true):
		_clear("static-art")
		_mode="static"
		_sync_pause()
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
	_portrait_restore = _before_voice_restore() if reason == "restore" else {}
	_portrait_turn += 1
	if reason in ["title", "entry", "chapter", "recall"]:
		_recovery_blocked = false
	_transition = reason
	_cut_token = ""
	_accepted = false
	_accepted_state = {}
	_accepted_epoch = -1
	_clear(reason)


func begin_reached_choice(mark: Dictionary) -> int:
	retire("restore")
	var opening: Variant = _host._prelude_opening
	var domain := _committed_domain()
	var cursor: Dictionary = _host._pending_prelude_choice_cursor
	var target: Variant = mark.get("reference")
	_choice_receipt = {"calls": 0}
	if domain.is_empty() or not _host._playing or not _host._prelude_active() \
			or not is_instance_valid(opening._stage) or opening._progress_mode != domain \
			or not target is Dictionary or not valid_reference(target) or target.source != "Prelude" \
			or not mark.get("lease") is String or mark.lease.is_empty() or mark.get("epoch") != opening._epoch \
			or opening._epoch.is_empty() or cursor.get("on_choice") != true or not _host._navigation.reached_choices.contains(cursor):
		return _generation
	_choice_receipt = {"calls": 0, "frame": Engine.get_process_frames(), "domain": domain,
			"progress": _host._progress_epoch, "owner": opening.get_instance_id(),
			"session": opening._generation, "stage": opening._stage.get_instance_id(),
			"before": _host._state, "epoch": opening._epoch, "mark": mark.duplicate(true),
			"cursor": cursor.duplicate(), "visit": "%s/%d" % [opening._epoch, opening._visit_number + 1],
			"operation": "%s/%d" % [opening._epoch, opening._seq + 1]}
	return _generation


func finish_reached_choice(token: int, success: bool) -> void:
	if token != _generation or _choice_receipt.is_empty():
		return
	var receipt := _choice_receipt
	_choice_receipt = {}
	var opening: Variant = _host._prelude_opening
	if not _same_choice_owner(receipt, opening):
		reject_recovery()
		return
	if not success:
		recover_previous(receipt.calls == 0 and is_same(_host._state, receipt.before) \
				and opening._stage.get_instance_id() == receipt.stage)
		return
	if not _choice_published(receipt, opening):
		reject_recovery()
		return
	recovery_installed()
	visit(_host._state, true)


func _same_choice_owner(receipt: Dictionary, opening: Variant) -> bool:
	if not receipt.has("owner") or _transition != "restore" or not _host._playing or not _host._prelude_active():
		return false
	return receipt.frame == Engine.get_process_frames() and receipt.domain == _committed_domain() \
			and receipt.domain == opening._progress_mode and receipt.progress == _host._progress_epoch \
			and receipt.owner == opening.get_instance_id() and receipt.session == opening._generation \
			and receipt.epoch == opening._epoch and is_instance_valid(opening._stage) \
			and not opening._stage.is_queued_for_deletion() and opening._stage.is_visible_in_tree() \
			and opening._stage.get_parent() == _host._stage_canvas


func _choice_published(receipt: Dictionary, opening: Variant) -> bool:
	var row: Dictionary = _host._state
	if receipt.calls != 1 or not is_same(receipt.get("seen"), row) or is_same(receipt.before, row) \
			or opening._stage.get_instance_id() == receipt.stage or row.get("kind") != "choice" \
			or not row.get("prelude_source_choice") is int or not row.get("options") is Array or row.options.is_empty() \
			or row.get("prelude_operation") != receipt.operation or opening._visit != receipt.visit \
			or opening._held_context.get("operation_id") != receipt.operation or opening._held_context.get("visit_id") != receipt.visit \
			or opening._cursor != receipt.mark.reference or _host._navigation.reached_choices.cursor() != receipt.cursor:
		return false
	var reached: Variant = opening._reached_choices
	if reached._position < 0 or reached._position >= reached._path.size() \
			or reached._path[reached._position] != receipt.mark.lease or reached._last_operation != receipt.operation:
		return false
	var ref: Dictionary = _host._reference(row)
	for field: String in ["source", "scene", "step"]:
		if row.get(field) != receipt.mark.reference.get(field) or ref.get(field) != row.get(field):
			return false
	return ref.get("epoch") == receipt.epoch and row.get("epoch") == receipt.epoch \
			and ref.get("visit_id") == receipt.visit and row.get("visit_id") == receipt.visit \
			and _host._age_rating.ready and _host._age_rating.protected_interval(ref).is_empty()


func recovery_installed() -> void:
	_portrait_restore = {}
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
	_cut_token = ""
	_accepted = _host._playing
	if _accepted:
		_accepted_state = _host._state
		_accepted_epoch = _host._progress_epoch
	_refresh("rollback")
	if not _portrait_restore.is_empty() and is_same(_portrait_restore.state, _host._state):
		recover_slot_voice({})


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
	var changed := value != _paused
	_paused = value
	if not _stock_nodes.is_empty():
		_stock_signal(_stock_clock())
	if not changed:
		return
	for key: String in _live:
		_nodes[key].set_paused(value)
	if not value:
		_rebind()
	_pause_reserved_voice(value)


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


func _loading_bookmark() -> bool:
	return is_instance_valid(_host) and (_host._quick_load_owner != 0 or _host._ui.pending_quick_load != null or _host._prelude_restore_pending)


func enter_fast() -> void:
	if _loading_bookmark() or _seeking:
		_portrait_turn += 1
	if _scope == "story" and not _seeking:
		_seek(true)
	elif not _stock_nodes.is_empty():
		_stock_signal(-1)


func _seek(value: bool) -> void:
	_seeking = value
	if value:
		if not _loading_bookmark():
			_portrait_turn += 1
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
	if key == "actors" and _portrait_drawn != 3 and not RenderingServer.frame_post_draw.is_connected(_portrait_post_draw):
		RenderingServer.frame_post_draw.connect(_portrait_post_draw, CONNECT_ONE_SHOT)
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
	_choice_receipt = {}
	set_process(false)
	_scope = "idle"
	_title_id = ""
	_row = {}
	_seeking = false
	_release(reason)


func _release(reason: String) -> void:
	_resetting = true
	_generation += 1
	if not _stock_nodes.is_empty():
		_stock_signal(-1)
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
			"recovery_blocked": _recovery_blocked, "stock_layers": _stock_nodes.size(),
			"cache_bytes": cache_bytes, "ambient_hz": AMBIENT_HZ[_mode], "generation": _generation}
