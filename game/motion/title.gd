extends Node

const Motion := preload("res://motion/bridge.gd")
const Layout := preload("res://motion/title/layout.gd")
const Painting := preload("res://motion/title/painting.gd")
const Scenes := preload("res://motion/title/scenes.gd")
const RATES := {"low": 12, "standard": 24, "high": 30}

var _host: Node
var _panel: Control
var _card: Control
var _continue: Button
var _layout: Layout
var _painting: Painting
var _resources: Node
var _ticket := -1
var _requested := ""
var _mode := ""
var _shown := ""
var _restore_pending := false
var _paused := false
var _unfocused := false
var _hz := 0
var _elapsed := 0.0
var _credit := 0.0


func setup(host: Node) -> void:
	set_process(false)
	_host = host
	_panel = host.get_node_or_null("Title") as Control
	if _panel == null:
		return
	_card = _panel.get_node_or_null("Card") as Control
	_continue = _panel.get_node_or_null("Artwork/Menu/Button2") as Button
	var layout := Layout.new()
	if _card == null or _continue == null or not layout.attach(_panel):
		return
	_layout = layout
	_panel.visibility_changed.connect(_title_visibility)
	var window := get_window()
	if window != null:
		_unfocused = not window.has_focus()
		window.focus_exited.connect(_window_focus.bind(false))
		window.focus_entered.connect(_window_focus.bind(true))


func _title_visibility() -> void:
	if not _panel.is_visible_in_tree():
		reset("leave_title")


func _admitted(id: String) -> bool:
	if id not in Scenes.IDS or _layout == null or not is_instance_valid(_host):
		return false
	if not is_instance_valid(_panel) or not _panel.is_visible_in_tree():
		return false
	for entry: Dictionary in Motion.title_choices(_host):
		if entry.get("id") == id:
			return true
	return false


func configure(policy: Dictionary) -> void:
	var id := str(policy.get("title_id", ""))
	var mode := str(policy.get("mode", ""))
	if mode not in RATES or policy.get("title", false) != true or policy.get("resources", false) != true or not _admitted(id):
		reset("static")
		return
	# The resource service retires decoding tickets on quality changes.
	# An already delivered texture set remains ours until selection or reset.
	if _requested != id or (_mode != mode and _ticket >= 0):
		reset("selection")
		_requested = id
	_mode = mode
	_hz = clampi(int(policy.get("ambient_hz", RATES[mode])), 1, int(RATES[mode]))
	_processing()


func _processing() -> void:
	set_process(_restore_pending or (not _requested.is_empty() and not _paused and not _unfocused))


func set_paused(value: bool) -> void:
	_paused = value
	_processing()


func _window_focus(focused: bool) -> void:
	_unfocused = not focused
	_processing()


func _blocked() -> bool:
	return _paused or _unfocused or _card.visible or _host.has_node("SystemSheet")


func _process(delta: float) -> void:
	if _restore_pending:
		if _layout.pressed():
			return
		_layout.restore()
		_restore_pending = false
		_processing()
	if _requested.is_empty():
		return
	if not is_instance_valid(_panel) or not _panel.is_visible_in_tree():
		reset("leave_title")
		return
	if _blocked():
		return
	if _shown.is_empty():
		_prepare()
		return
	# Keep fractional cadence when, for example, the host renders 60 frames
	# and this page samples 24. Leave button tweens and input on the host.
	var dt := clampf(delta, 0.0, 0.10)
	_credit += dt * _hz
	_elapsed += dt
	if _credit + 0.000001 < 1.0:
		return
	_credit = maxf(0.0, _credit - floorf(_credit + 0.000001))
	var hover := _continue.is_visible_in_tree() and not _continue.disabled and _continue.is_hovered()
	_painting.tick(minf(_elapsed, 0.1), hover)
	_elapsed = 0.0


func _prepare() -> void:
	if _painting != null:
		var result := _painting.prepare()
		if result < 0:
			reset("invalid_layer")
		elif result > 0 and not _layout.pressed():
			# Authorization can change during decoding or while holding a
			# title button. Never publish a stale ticket into another domain.
			if not _admitted(_requested):
				reset("revoked")
				return
			_layout.apply(_requested)
			_painting.set_meta("title_id", _requested)
			_painting.show()
			_shown = _requested
		return
	if _ticket < 0:
		if not _admitted(_requested):
			reset("revoked")
			return
		_resources = Motion.service(self, "resources") as Node
		if _resources == null or not _resources.has_method("request_title") or not _resources.has_method("poll_title") or not _resources.has_method("cancel_title"):
			reset("missing_service")
			return
		_ticket = int(_resources.call("request_title", Scenes.paths(_requested)))
		if _ticket < 0:
			reset("unavailable")
		return
	if not is_instance_valid(_resources):
		reset("lost_service")
		return
	var textures: Variant = _resources.call("poll_title", _ticket)
	if textures == null:
		return
	_ticket = -1
	_resources = null
	if not textures is Dictionary or not Scenes.complete(_requested, textures) or not _admitted(_requested):
		reset("invalid_page")
		return
	_painting = Painting.new()
	_painting.setup(_requested, textures)
	_panel.add_child(_painting)
	_panel.move_child(_painting, 0)


func reset(_reason: String) -> void:
	_requested = ""
	_mode = ""
	if _ticket >= 0 and is_instance_valid(_resources):
		_resources.call("cancel_title", _ticket)
	_ticket = -1
	_resources = null
	if is_instance_valid(_painting):
		_painting.retire()
	_painting = null
	if not _shown.is_empty() or _restore_pending:
		# Remove access immediately. Do not move a hit target in the middle
		# of its own press, even when switching to the static preference.
		_layout.show_base()
		_restore_pending = _layout.pressed()
		if not _restore_pending:
			_layout.restore()
	_shown = ""
	_hz = 0
	_credit = 0.0
	_elapsed = 0.0
	_processing()


func _exit_tree() -> void:
	reset("exit")
	if _restore_pending:
		_layout.restore()
		_restore_pending = false


func _visible_id() -> String:
	if is_instance_valid(_painting) and _painting.is_visible_in_tree():
		return _shown
	return ""


func active_count() -> int:
	return int(not _visible_id().is_empty() and not _blocked())


func snapshot() -> Dictionary:
	return {
		"title_id": _visible_id(),
		"clock": _painting.time_seconds() if is_instance_valid(_painting) else 0.0,
		"paused": _blocked() if _layout != null and is_instance_valid(_host) and is_instance_valid(_card) else true,
		"pending": not _requested.is_empty() and _shown != _requested,
		"hz": _hz,
	}
