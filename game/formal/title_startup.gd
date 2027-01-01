extends Control

const PLAYER_SCENE := "res://formal/player.tscn"
const STARTUP_PANELS := [^"Slots/Storage", ^"Settings/Preferences"]
const Domain := preload("res://formal/progress_domain.gd")
const WindowSettings := preload("res://window_settings.gd")
const DataPaths := preload("res://formal/data_paths.gd")
const OpeningPlayer := preload("res://formal/main_opening_player.gd")
const TitleProgress := preload("res://formal/title_opening_progress.gd")

@onready var _title: Control = $Title
@onready var _artwork: Control = $Title/Artwork
var _selected := -1
var _product := ""
var _load_failed := false
var _startup_windowed_size := Vector2i.ZERO
var _opening := OpeningPlayer.new()
var _opening_requested := false
var _player_requested := false
var _player_consumed := false
var _visit := 0
var _staged_player: Node
var _next_panel := 0
var _hold_player_for_probe := false
var _hold_player_for_bg01 := false
var _bg01_draw_pending := false
var _progress := TitleProgress.new()
var _opening_mode: String
var _opening_intent := 0
var _opening_proof: Dictionary
var _title_work: RefCounted
var _master_audio := WindowSettings.MasterVolume.new()


func _enter_tree() -> void:
	preload("res://formal/ui/h12.gd").install_theme()
	Input.joy_connection_changed.connect(_opening.joy_connection_changed)
	_opening.request_resources()


func _ready() -> void:
	# The formal Player remains the current gameplay scene for existing consumers.
	if get_tree().current_scene == self:
		get_tree().current_scene = null
	var settings := ConfigFile.new()
	settings.load(Domain.settings_path())
	_startup_windowed_size = WindowSettings.apply_startup_window(get_window(), settings)
	var boot:Node=get_node_or_null("/root/WinglessBoot")
	var with_actors := not is_same(settings.get_value("formal_ui", "motion_art", true), false) \
			and not is_same(settings.get_value("formal_ui", "motion_quality", "auto"), "off") \
			and not is_same(settings.get_value("formal_ui", "reduce_motion", false), true)
	var key:="WarmPortrait" if with_actors else "WarmPaper"
	if boot!=null and not boot.has_node(key) and DisplayServer.get_name()=="Windows" \
			and (with_actors or (OS.get_processor_count()>=6 and not OS.has_environment("WINGLESS_CAPTURE_MANAGED"))):
		var warm:=preload("res://fast/prepare.gd").new()
		warm.name=key
		warm.prepare_actors=with_actors
		warm.chart_idle=_chart_idle
		warm.finish_input=_finish_title_input
		boot.add_child(warm)
	_master_audio.configure(settings, get_window(), true)
	_master_audio.set_level(WindowSettings.read_master_volume(settings, WindowSettings.FORMAL_MASTER_VOLUME))
	var brightness: Variant = settings.get_value("formal_ui", "brightness", 1.0)
	if (brightness is float or brightness is int) and is_finite(float(brightness)):
		var tint := clampf(brightness, 0.70, 1.20)
		modulate = Color(tint, tint, tint)
	_artwork.selected.connect(_select)
	_title.product_selected.connect(_select_product)
	preload("res://fast/maker.gd").mount(self,settings)
	$Title/Card/Actions/Back.pressed.connect(_show_menu)
	$Title/Card.visibility_changed.connect(_card_changed)
	$Title/Card/Actions/Load.hide()
	$Title/Card/Actions/Settings.hide()
	_artwork.get_node("Menu/Button1").grab_focus()
	var status: Label = _artwork.get_node("Status")
	status.text = ""
	status.hide()
	$Title.set_status(status.text)
	_hold_player_for_probe = "--formal-opening-probe=hold-until-handoff" in OS.get_cmdline_user_args()
	_hold_player_for_bg01 = "--formal-opening-probe=hold-until-bg01" in OS.get_cmdline_user_args()
	# Don't queue Continue on a new profile while the Player scripts load.
	# Keep populated save directories off the first-frame scan.
	var saves := Domain.save_root()
	if not DirAccess.dir_exists_absolute(saves) or OpeningPlayer.blank_save_directory(saves):
		_check_empty_slots()


func _check_empty_slots() -> void:
	# This is a negative proof only. Even damaged records need the full reader.
	var button: Button = _artwork.get_node("Menu/Button2")
	var empty := not TitleProgress.may_have_slots()
	# Recheck when full preparation starts. A late file must return to
	# pending admission, never enable a restore without the full reader.
	if _load_failed or button.disabled == empty:
		return
	button.disabled = empty
	button.tooltip_text = "暂无可继续的进度" if empty else ""
	_artwork.set_loading(1, not empty)
	_artwork._refresh()


func _request_player() -> bool:
	if not _player_requested:
		_player_requested = true
		if ResourceLoader.load_threaded_request(PLAYER_SCENE, "PackedScene", false) != OK:
			_show_load_failure()
	return not _load_failed


func _select(index: int) -> void:
	if _opening.active():
		return
	if _load_failed:
		if index == 6:
			get_tree().quit()
		return
	if index == 0:
		_selected = -1
		_select_product(_title.MAIN)
		return
	# A second title click replaces the pending selection. Only the last one runs.
	_clear_pending_product()
	_selected = index
	if index==4:
		preload("res://fast/shelf.gd").reserve(get_node_or_null("/root/WinglessBoot"),"res://formal/ui/gallery.gd")
	if index == 1:
		_set_queue_status("按 Esc 取消继续游戏")
	_request_player()


func _select_product(id: String) -> void:
	if _opening.active() or _load_failed or (id == _product and _opening_requested):
		return
	_selected = -1
	_opening.cancel_early()
	_opening_intent += 1
	_progress.cancel()
	_product = id
	if id=="prelude-intake":
		preload("res://fast/shelf.gd").reserve(get_node_or_null("/root/WinglessBoot"),"res://formal/prelude_opening.gd")
	_set_queue_status("按 Esc 取消开始游戏" if id == "main" else "按 Esc 取消选择")
	_opening_proof = {}
	_opening_mode = Domain.active_mode()
	# Never start two sessions against the static manuscript caches.
	# An already loading full title accepts this selection on handoff.
	_opening_requested = id == "main" and _opening_mode == Domain.PERSONAL and _title_work == null
	if _opening_requested:
		_opening.prepare_early()
		if OpeningPlayer.save_root_absent(Domain.save_root(_opening_mode)):
			_opening_proof = {"status": "empty", "source": "absent_root"}
		elif OpeningPlayer.blank_save_directory(Domain.save_root(_opening_mode)):
			_opening_proof = {"status": "empty", "source": "blank_root"}
		else:
			_progress.request(_opening_intent, _flow_diagnostics())
	else:
		_request_player()


func _set_queue_status(message: String) -> void:
	_artwork.get_node("Status").text = message
	_artwork.get_node("Status").visible = not message.is_empty()
	_title.set_status(message)


func _clear_pending_product() -> void:
	_set_queue_status("")
	_opening.cancel_early()
	_product = ""
	_opening_requested = false
	_opening_proof = {}
	_progress.cancel()


func _card_changed() -> void:
	if $Title/Card.is_visible_in_tree() and not _opening.active():
		_selected = -1
		_clear_pending_product()


func _show_menu() -> void:
	_selected = -1
	_clear_pending_product()
	_title.show_menu()


func _input(event: InputEvent) -> void:
	if get_window().has_meta(&"wingless_maker"):
		if get_window().get_meta(&"wingless_maker").take(event):return
	if _opening.consume_input(event):
		get_viewport().set_input_as_handled()
		return
	if event.is_action_pressed("ui_cancel") and not event.is_echo():
		if $Title/Card.visible or not _product.is_empty():
			_show_menu()
		elif _selected >= 0:
			_selected = -1
			_set_queue_status("")
		else:
			_select(6)
		get_viewport().set_input_as_handled()


func _process(_delta: float) -> void:
	if _load_failed:
		return
	if _opening_requested and _opening_mode != Domain.active_mode():
		_opening.cancel_early()
		_opening_requested = false
		_opening_proof = {}
		_progress.cancel()
		if not _request_player():
			return
	var grant := _progress.poll()
	if _opening_requested and not grant.is_empty():
		_opening_proof = grant
	var prepared := _opening.poll_resources()
	# Start data checks as soon as their own scripts are loaded. The heavy
	# presentation and UI resources can finish loading independently.
	if _title_work == null and not _opening_requested and not _opening.active() \
			and not _hold_player_for_probe and not _hold_player_for_bg01:
		# Queue after the first chance for input, before the title data can
		# overlap the peak memory of loading the player scene on desktop.
		if not _player_requested and OS.get_name() in ["Linux", "Windows"] and not _request_player():
			return
		_title_work = _opening.prepare_full_title(get_tree(), DataPaths.root().simplify_path())
		if _title_work != null:
			_check_empty_slots()
	if prepared:
		if _opening_requested and not _opening_proof.is_empty():
			_opening_requested = false
			if not _try_opening():
				_opening.cancel_early()
				_progress.cancel()
		if _hold_player_for_bg01 and not _player_requested and not _bg01_draw_pending and _opening.first_opening_media_ready():
			_request_player_after_bg01()
		var opening_probe := _hold_player_for_probe or _hold_player_for_bg01
		if (not opening_probe and not _opening_requested) or _opening.ready_to_handoff() or (not _product.is_empty() and not _opening_requested):
			_request_player()
	if _load_failed or not prepared or not _player_requested or _opening_requested or (_opening.active() and not _opening.ready_to_handoff()):
		return
	if get_window().has_meta(&"wingless_maker") and get_window().get_meta(&"wingless_maker").hold_install():return
	# Keep input on the title while we build one hidden panel per frame.
	# The detached player owns them, including on quit. A running opening
	# takes the direct handoff below without waiting for extra frames.
	if _title_work != null and _staged_player == null and ResourceLoader.load_threaded_get_status(PLAYER_SCENE) == ResourceLoader.THREAD_LOAD_LOADED:
		_staged_player = _take_player()
		if _staged_player == null:
			_show_load_failure()
		return
	if _staged_player != null and _next_panel < STARTUP_PANELS.size() and not _opening.ready_to_handoff():
		_staged_player.get_node(STARTUP_PANELS[_next_panel]).prepare_layout()
		_next_panel += 1
		return
	if _title_work != null and _title_work.busy() and not _opening.ready_to_handoff():
		return
	if _staged_player != null:
		set_process(false)
		_install_after_title_frame()
		return
	match ResourceLoader.load_threaded_get_status(PLAYER_SCENE):
		ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return
		ResourceLoader.THREAD_LOAD_LOADED:
			set_process(false)
			_install_after_title_frame()
		_:
			_show_load_failure()


func _try_opening() -> bool:
	if _opening_mode != Domain.active_mode():
		return false
	if _opening_proof.get("status") != "ready":
		if _opening_proof.get("status") != "empty":
			return false
		var root := Domain.save_root(_opening_mode)
		match _opening_proof.get("source"):
			"absent_root":
				if not OpeningPlayer.save_root_absent(root):
					return false
			"blank_root":
				if not OpeningPlayer.blank_save_directory(root):
					return false
			_:
				return false
	var settings := ConfigFile.new()
	var loaded := settings.load(Domain.settings_path()) == OK
	if not _opening.begin(get_tree(), DataPaths.root(), _opening_proof, settings, loaded, modulate):
		return false
	_product = ""
	_title.hide()
	var focus := get_viewport().gui_get_focus_owner()
	if focus != null:
		focus.release_focus()
	return true


func _request_player_after_bg01() -> void:
	_bg01_draw_pending = true
	var visit := _visit
	if RenderingServer.render_loop_enabled and DisplayServer.window_can_draw(get_window().get_window_id()):
		await RenderingServer.frame_post_draw
	if _can_handoff(visit):
		_request_player()


func _flow_diagnostics() -> bool:
	var args := OS.get_cmdline_user_args()
	return "--flow-product-diagnostics" in args or (args.size() == 1 and args[0] in [
		"--check-trial=trial-ot-s01", "--check-trial=trial-ota-11"])


func _stop_title_sound() -> void:
	# A title already handed to Player retains ownership of its audio.
	if not is_instance_valid(_title) or _title.get_parent() != self:
		return
	var click := _artwork.get_node_or_null("Click") as AudioStreamPlayer
	if click != null:
		click.stop()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_stop_title_sound()
	if _opening != null:
		if what == NOTIFICATION_WM_WINDOW_FOCUS_IN or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
			var focused := what == NOTIFICATION_WM_WINDOW_FOCUS_IN
			if is_node_ready() and is_instance_valid(_title) and _title.get_parent() == self:
				_master_audio.focus_changed(focused)
			_opening.focus_changed(focused)
		elif what == NOTIFICATION_APPLICATION_PAUSED or (what == NOTIFICATION_PAUSED and is_inside_tree() and get_tree().paused):
			_opening.clear_input()


func _take_player() -> Node:
	_player_consumed = true
	var scene := ResourceLoader.load_threaded_get(PLAYER_SCENE) as PackedScene
	if scene == null or not scene.can_instantiate():
		return null
	var player := scene.instantiate()
	if player != null and not _can_install(player):
		player.free()
		return null
	return player


# A PackedScene can load with an unscripted Control in place of a panel.
# Reject it before either the staged or direct handoff takes ownership.
func _can_install(player: Node) -> bool:
	if not player.has_method(&"accept_title_data") or not player.has_method(&"accept_early_history") \
			or not player.has_method(&"accept_main_opening") or not player.has_node(^"Title"):
		return false
	var settings := player.get_node_or_null(^"Settings")
	if settings == null or not settings.has_method(&"adopt_startup_window"):
		return false
	for path: NodePath in STARTUP_PANELS:
		var panel := player.get_node_or_null(path)
		if panel == null or not panel.has_method(&"prepare_layout"):
			return false
	return true


func _exit_tree() -> void:
	_visit += 1
	Input.joy_connection_changed.disconnect(_opening.joy_connection_changed)
	_stop_title_sound()
	_release_preparation()
	if _player_requested and not _player_consumed and ResourceLoader.load_threaded_get_status(PLAYER_SCENE) != ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
		ResourceLoader.load_threaded_get(PLAYER_SCENE)


func _release_preparation() -> void:
	if _staged_player != null:
		_staged_player.free()
		_staged_player = null
	if _title_work != null:
		_title_work.cancel()
		_title_work = null
	_opening.cancel()
	_progress.stop()


func _can_handoff(visit: int) -> bool:
	return visit == _visit and not _load_failed and is_inside_tree() and not is_queued_for_deletion()


func _install_after_title_frame() -> void:
	var visit := _visit
	if RenderingServer.render_loop_enabled and DisplayServer.window_can_draw(get_window().get_window_id()):
		await RenderingServer.frame_post_draw
	# Keep an in-flight pointer or keyboard click on the same title button.
	while _can_handoff(visit) and _has_pressed_button():
		await get_tree().process_frame
	if _can_handoff(visit):
		_install_player.call_deferred(visit)


func _install_player(visit: int = _visit) -> void:
	# Leaving the tree releases the staged player and all pending loads.
	if not _can_handoff(visit):
		return
	# Selection may change while the pointer is held across frame_post_draw.
	if _opening_requested or not _opening.poll_resources():
		set_process(true)
		return
	if _has_pressed_button():
		_install_after_title_frame()
		return
	var player := _staged_player if _staged_player != null else _take_player()
	_staged_player = null
	if player == null:
		_show_load_failure()
		return
	var history_work := _progress.take_history()
	if not history_work.is_empty():
		player.accept_early_history(history_work)
	if _opening.ready_to_handoff():
		player.accept_main_opening(_opening.take_handoff())
	elif _title_work != null and not _title_work.busy() and _title_work.title_root == DataPaths.root().simplify_path():
		player.accept_title_data(_title_work)
		_title_work = null
	var placeholder := player.get_node("Title")
	var title_index := placeholder.get_index()
	var focused := get_viewport().gui_get_focus_owner()
	var keep_focus := focused != null and _title.is_ancestor_of(focused)
	_artwork.selected.disconnect(_select)
	_title.product_selected.disconnect(_select_product)
	$Title/Card/Actions/Back.pressed.disconnect(_show_menu)
	$Title/Card.visibility_changed.disconnect(_card_changed)
	placeholder.free()
	_title.reparent(player, false)
	player.move_child(_title, title_index)
	player.get_node("Settings").adopt_startup_window(_startup_windowed_size)
	var tree := get_tree()
	tree.root.add_child(player)
	tree.current_scene = player
	if keep_focus:
		focused.grab_focus()
	if _selected >= 0:
		_artwork.selected.emit(_selected)
	if not _product.is_empty():
		_title.product_selected.emit(_product)
	queue_free()


func _has_pressed_button() -> bool:
	if _artwork.has_pressed_button() or $Title/Card/Actions/Back.button_pressed:
		return true
	for button: Button in $Title/Card/Products.get_children():
		if button.button_pressed:
			return true
	return false


func _show_load_failure() -> void:
	_load_failed = true
	set_process(false)
	_selected = -1
	_product = ""
	_opening_requested = false
	_opening_proof = {}
	_release_preparation()
	_title.show()
	var status: Label = _artwork.get_node("Status")
	status.show()
	_artwork.set_loading(0,false)
	_artwork.set_loading(1,false)
	status.text = "正式界面无法载入。请检查游戏文件。"
	_title.show_menu()
	var exit_button := _artwork.get_node_or_null("Menu/Button7")
	if exit_button == null:
		exit_button = _artwork.get_node("Menu/Button6")
	for child in _artwork.get_node("Menu").get_children():
		if child is Button and child != exit_button:
			child.disabled = true
	for path in ["Help", "Products"]:
		var child := _artwork.get_node_or_null(path)
		if child is Button:
			child.disabled = true
	exit_button.grab_focus()



func _chart_idle()->bool:
	return _selected!=1 and _product.is_empty() and not _opening_requested and not _opening.active()


func _finish_title_input()->bool:
	if not is_inside_tree() or is_queued_for_deletion() or _title.get_parent()!=self:return false
	return _has_pressed_button() or (_product.is_empty() and $Title/Card.is_visible_in_tree())
