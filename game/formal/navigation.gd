extends Control
const MapRoute := preload("res://fast/map_route.gd")
var _pending_map := ""
var _map_worker: Thread
var _map_stop: Semaphore
var _map_finish := Callable()

signal closed
signal restore_requested(bookmark: Dictionary, replay_voice: bool)
signal entry_requested(entry_id: String)
signal chapter_requested(node_id: String)
signal prelude_rewind_requested(mark: Dictionary, replay_voice: bool)

const History = preload("res://formal/navigation_history.gd")
const ChoiceWalk := preload("res://formal/navigation_choice_walk.gd")
const ChoiceProof = preload("res://formal/flow_choice_proof.gd")
const RouteAtlas := preload("res://formal/flow_route_atlas.gd")
const RouteChoices := preload("res://formal/flow_route_choices.gd")
const Graph = preload("res://flowchart/flow_canvas.gd")
const FlowScreen = preload("res://flowchart/flow_screen.gd")
const FLOW_GUIDE_PATH := "res://formal/flow_guide_recommendation.gd"
const FLOW_GUIDE_CG_PATH := "res://formal/flow_guide_cg.gd"
const OtaStoryGuide := preload("res://formal/flow_ota_good_ending_guide.gd")
const FLOW_BASE_SIZE := Vector2(1280.0, 960.0)
const FLOW_SURROUND := Color("#e8f5fc")
const FLOW_RED := Color("#156993")
const PREVIEW_DWELL_SECONDS := 0.425
const FX = preload("res://formal/ui/interface_audio.gd")
const Preview = preload("res://formal/navigation_preview.gd")
const PreviewTitle = preload("res://flowchart/flow_preview_title.gd")
const H12Confirm := preload("res://formal/ui/h12_confirm.gd")
const SpeechLog = preload("res://formal/ui/speech_log.tscn")
const LogVoice = preload("res://formal/ui/log_voice.gd")

var _history := History.new()
var _choice_proof := ChoiceProof.new()
var reached_choices := ChoiceWalk.new()
var _route_atlas: RouteAtlas
var _choice_positions := {}
var _latest_chapters := {}
var _guide: RefCounted
var _guide_cg: RefCounted
var _guide_worker: Thread
var _guide_context: Callable
var _guide_profile: Callable
var _guide_progress_mode: Callable
var _guide_visited: Callable
var _guide_hero := ""
var guide_state := preload("res://formal/flow_guide_state.gd").new()
var _guide_data_root := ""
var _guide_route_path := ""
var _guide_context_path := ""
var _ota_story_guide: OtaStoryGuide
var _ota_story_guide_enabled := false
var _current_ota_runtime := {}
var _cleared_active: Callable
var _chapter_offer: Callable
var _catalog_expanded := true
var _speech_log
var _log_voice_presentation: Object
var _log_voice_prelude: Callable
var _log_voice_gain: Callable
var _log_voice_np_graph: Callable
var _log_voice_lookup := LogVoice.new()
var _flow_background: ColorRect
var _flow_design: Control
var _flow_screen: FlowScreen
var _flow_notice: Label
var _notice_serial := 0
var _flow_focus := preload("res://formal/ui/flow_focus.gd").new()
var _graph: Graph
var _preview: Preview
var _preview_title: PreviewTitle
var _preview_request := 0
var _preview_cleared_at_draw := -1
var _confirm: Control
var _log_jump: H12Confirm
var _confirm_card: Panel
var _confirm_scrim: ColorRect
var _prompt: Label
var _accept: Button
var _cancel: Button
var _focus_before_confirm: Control
var _restoring := false
var _mode := ""
var _current := ""
var _current_display_page := ""
var _current_source := ""
var _pending_entry := ""
var _pending_chapter := ""
@onready var _arrival := preload("res://fast/arrival.gd").new()
var _arrival_root:=""
var _pending_prelude: Dictionary = {}
var _prelude_log_view := false
var _pending_prelude_replay := false


func _ready() -> void:
	add_child(_arrival)
	name = "Navigation"
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_STOP
	_speech_log = SpeechLog.instantiate()
	_speech_log.name = "SpeechLog"
	add_child(_speech_log)
	_speech_log.closed.connect(close)
	_speech_log.jump_requested.connect(_choose_line)
	_speech_log.voice_requested.connect(_replay_log_voice)
	_speech_log.hide()
	_build_flow()
	_preview = Preview.new()
	_place(self, _preview, "Preview", Rect2(Vector2.ZERO, Preview.PREVIEW_SIZE))
	_preview_title = PreviewTitle.new()
	_preview.add_child(_preview_title)
	_build_confirmation()
	hide()


func configure(flow_dir: String, formal_data_root: String, prepare_preview := Callable(), presentation: Object = null,
		chapter_directory_path := "", prepared := {}) -> bool:
	_arrival_root=formal_data_root
	_preview.configure(formal_data_root, presentation, prepared.get("chapter_restore"))
	_log_voice_presentation = presentation
	if prepared.has("history"):
		if _history != prepared.history:
			reached_choices = ChoiceWalk.new()
		_history = prepared.history
	if not _history.configure(flow_dir, prepare_preview, chapter_directory_path):
		return false
	if _route_atlas != null and _choice_proof.accepted.is_connected(_route_atlas.clear_choice):
		_choice_proof.accepted.disconnect(_route_atlas.clear_choice)
	_route_atlas = null
	if prepared.has("choice_proof"):
		_choice_proof = prepared.choice_proof
	else:
		_choice_proof.configure(_history, formal_data_root, flow_dir)
	_choice_positions.clear()
	_latest_chapters.clear()
	_collect_guide()
	_guide = null
	_guide_cg = null
	_guide_hero = ""
	_ota_story_guide = null
	_ota_story_guide_enabled = false
	_guide_route_path = ""
	_guide_context_path = ""
	_guide_data_root = formal_data_root
	var route_path := flow_dir.path_join(RouteAtlas.FILE)
	if _history.has_chapter_directory() and FileAccess.file_exists(route_path):
		var atlas: RouteAtlas = prepared.get("route_atlas")
		if atlas == null or not atlas.claim_title(route_path, _history):
			atlas = RouteAtlas.new()
			if not atlas.load_file(route_path, _history._chapter_directory.chapters, _history.pages):
				atlas = null
		if atlas != null:
			_route_atlas = atlas
			_choice_proof.accepted.connect(_route_atlas.clear_choice)
			_guide_route_path = route_path
			_guide_context_path = flow_dir.path_join("flow-guide-context-r01.json")
		else:
			push_warning("流程图路线目录无法校验，使用原章节目录。")
	guide_state.bind(_history)
	_restore_guide_target()
	_flow_screen.set_flow_data(self)
	return true


func page_catalog() -> Array:
	return _route_atlas.pages if _route_atlas != null else _history.pages


func current_page_id() -> String:
	if _route_atlas != null:
		if not current_slot_id(_current_display_page).is_empty():
			return _current_display_page
		for page: Dictionary in page_catalog():
			if not current_slot_id(page.id).is_empty():
				return page.id
		return ""
	if not _current_display_page.is_empty():
		return _current_display_page
	if not _current.is_empty():
		for page: Dictionary in _history.pages:
			if not current_slot_id(page["id"]).is_empty():
				return page["id"]
	return ""


func current_slot_id(page_id: String = "") -> String:
	if _route_atlas != null:
		if _current.is_empty() or (not _cleared_domain_confirmed() and _history.route_slot(_current).locked):
			return ""
		return _route_atlas.current_slot(page_id, _current, _choice_proof, true)
	if _current.is_empty() or (not _current_display_page.is_empty() and page_id != _current_display_page):
		return ""
	for slot: Dictionary in project_view(page_id).get("placements", []):
		if slot.get("node_id") == _current:
			return slot["slot_id"]
	return ""


func can_locate_current() -> bool:
	return not _locate_page("").is_empty()


func locate_current(preferred_page: String) -> Dictionary:
	if _mode != "flow" or _restoring or has_confirmation():
		return {}
	var page := _locate_page(preferred_page)
	if page.is_empty():
		return {}
	var candidates: Array[String] = [page]
	if _route_atlas != null:
		for other: Dictionary in page_catalog():
			if other.id != page and _route_atlas.contains_chapter(other.id, _current):
				candidates.append(other.id)
	for candidate: String in candidates:
		var slot := current_slot_id(candidate)
		if slot.is_empty() and _route_atlas != null:
			slot = _route_atlas.locate_chapter(candidate, _current, _choice_proof)
		if not slot.is_empty():
			_stop_preview()
			return {"page_id": candidate, "slot_id": slot}
	return {}


func can_locate_latest(page_id: String) -> bool:
	return not _latest_chapter(page_id).is_empty()


func _latest_chapter(page_id: String) -> String:
	if _route_atlas == null or not _route_atlas._views.has(page_id):
		return ""
	if not _latest_chapters.has(page_id):
		var candidates := {}
		for placement: Dictionary in _route_atlas._views[page_id].placements:
			candidates[placement.node_id] = true
		_latest_chapters[page_id] = _history.latest_read_chapter(candidates)
	return _latest_chapters[page_id]


func locate_latest(page_id: String) -> Dictionary:
	if not _flow_can_locate():
		return {}
	var node := _latest_chapter(page_id)
	if node.is_empty():
		return {}
	var slot := _route_atlas.current_slot(page_id, node, _choice_proof, cleared_catalog_expanded())
	if slot.is_empty():
		slot = _route_atlas.locate_chapter(page_id, node, _choice_proof)
	return _flow_location(page_id, slot)


func can_locate_flow_choice(page_id: String, direction: int, anchor_slot_id := "") -> bool:
	return not _neighbor_choice_slot(page_id, direction, anchor_slot_id).is_empty()


func locate_flow_choice(page_id: String, direction: int, anchor_slot_id := "") -> Dictionary:
	if not _flow_can_locate():
		return {}
	return _flow_location(page_id, _neighbor_choice_slot(page_id, direction, anchor_slot_id))


func _flow_can_locate() -> bool:
	return _mode == "flow" and not _restoring and not has_confirmation()


func can_idle_flow() -> bool:
	# The guide sheet retains a finished read until selection or dismissal.
	return _flow_can_locate() and not _preview.visible and _map_worker == null \
		and (_guide_worker == null or not _guide_worker.is_alive()) and _flow_screen.can_idle()


func _flow_location(page_id: String, slot_id: String) -> Dictionary:
	if slot_id.is_empty():
		return {}
	_stop_preview()
	return {"page_id": page_id, "slot_id": slot_id}


func _neighbor_choice_slot(page_id: String, direction: int, anchor_slot_id: String) -> String:
	if direction not in [-1, 1]:
		return ""
	if not _choice_positions.has(page_id):
		project_view(page_id)
	var positions: Dictionary = _choice_positions.get(page_id, {})
	var index: Dictionary = positions.get("index", {})
	var choices: Array = positions.get("choices", [])
	var anchor: int = index.get(anchor_slot_id, -1 if direction == 1 else index.size())
	for offset in choices.size():
		var slot: String = choices[offset if direction == 1 else -1 - offset]
		if (index[slot] - anchor) * direction > 0:
			return slot
	return ""


func _remember_choice_positions(page_id: String, view: Dictionary) -> void:
	var sections := {}
	for section: Dictionary in view.get("sections", []):
		sections[section.id] = sections.size()
	var cards: Array = view.get("placements", []).duplicate()
	cards.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		var sa: int = sections.get(a.get("section_id"), 0)
		var sb: int = sections.get(b.get("section_id"), 0)
		if sa != sb:
			return sa < sb
		if a.row != b.row:
			return a.row < b.row
		if a.column != b.column:
			return a.column < b.column
		return a.slot_id < b.slot_id)
	var index := {}
	# Retain the order only. Keeping the cards here pins every projected
	# title, menu and recommendation until the next progress change.
	var choices: Array[String] = []
	for i in cards.size():
		var card: Dictionary = cards[i]
		index[card.slot_id] = i
		if not card.locked and not card.get("choice_options", []).is_empty():
			choices.append(card.slot_id)
	_choice_positions[page_id] = {"choices": choices, "index": index}


func _locate_page(preferred_page: String) -> String:
	if _route_atlas == null:
		if not preferred_page.is_empty() and not current_slot_id(preferred_page).is_empty():
			return preferred_page
		var page := current_page_id()
		return page if not page.is_empty() and not current_slot_id(page).is_empty() else ""
	if _current.is_empty() or (not _cleared_domain_confirmed() and _history.route_slot(_current).locked):
		return ""
	if _route_atlas.contains_chapter(preferred_page, _current):
		return preferred_page
	if _route_atlas.contains_chapter(_current_display_page, _current):
		return _current_display_page
	for page: Dictionary in page_catalog():
		if _route_atlas.contains_chapter(page.id, _current):
			return page.id
	return ""


func begin_epoch(epoch: String) -> bool:
	var changed := _history.epoch != epoch
	if not _history.begin_epoch(epoch):
		return false
	if changed:
		_choice_proof.clear_pending()
		clear_current_reference()
		if not _restoring:
			cancel_confirmation()
	return true


func note_visit(epoch: String, reference: Dictionary, bookmark: Dictionary) -> bool:
	if epoch == _history.epoch:
		set_current_reference(reference, bookmark.get("runtime", {}))
	return _history.note_visit(epoch, reference, bookmark)


func set_current_reference(reference: Dictionary, runtime: Dictionary = {}) -> void:
	var next := History.scene_id(reference)
	if next.is_empty():
		return
	_current_source = next
	_current_ota_runtime = runtime if next.begins_with("OTA:") else {}
	if _history.has_chapter_directory():
		var location := _history.display_location(reference, runtime)
		if location.is_empty() and next == RouteChoices.R_ORIGIN:
			var host := RouteChoices.R_DISPLAY.split(":", true, 1)
			location = _history.display_location({"source": host[0], "scene": host[1]}, runtime)
		var node: String = location.get("node_id", "")
		if _route_atlas != null and _current != node:
			_route_atlas.clear_located_chapter()
		_current = node
		_current_display_page = location.get("page", "")
	else:
		_current = next


func uses_chapter_directory() -> bool:
	return _history.has_chapter_directory()


func note_line(epoch: String, item: Dictionary, bookmark: Dictionary) -> bool:
	var accepted := _history.note_line(epoch, item, bookmark)
	if accepted:
		_latest_chapters.clear()
	return accepted


func note_transition(epoch: String, edge_id: String, from_id: String, to_id: String) -> bool:
	return _history.note_transition(epoch, edge_id, from_id, to_id)


func stage_player_choice(event: Dictionary, option_id: String) -> void:
	_choice_proof.stage_selection(event, option_id)


func note_player_menu_offer(event: Dictionary) -> bool:
	return _choice_proof.note_menu_offer(event)


func finish_player_choice(result: Dictionary) -> bool:
	return _choice_proof.finish_submission(result)


func note_prelude_accepted_choice(event: Dictionary, option_id: String) -> bool:
	return _choice_proof.note_prelude_accepted(event, option_id)


func note_player_choice(previous: Dictionary, following: Dictionary) -> bool:
	return _choice_proof.note_landing(previous, following)


func export_history(for_storage := false) -> Dictionary:
	return _export_history(for_storage, reached_choices.snapshot())


func _history_for_write() -> Dictionary:
	# Storage.write and post_auto both encode on the main thread before
	# returning. Only the resulting bytes are passed to an autosave worker.
	return _export_history(true, reached_choices._storage_view())


func _export_history(for_storage: bool, walk: Dictionary) -> Dictionary:
	var saved := _history.export_history(for_storage)
	var marks := _choice_proof.export_marks()
	if not marks.is_empty():
		saved[ChoiceProof.SAVE_KEY] = marks
	if not walk.is_empty():
		saved[ChoiceWalk.KEY] = walk
	return saved


func import_history(saved: Dictionary) -> bool:
	var plan := prepare_history(saved)
	if plan.is_empty():
		return false
	commit_prepared_history(plan)
	return true


func prepare_history(saved: Dictionary, wanted_line_id := "") -> Dictionary:
	var plan := _history.prepare_history(saved, wanted_line_id)
	if not plan.is_empty():
		plan[ChoiceProof.SAVE_KEY] = _choice_proof.prepare_marks(saved.get(ChoiceProof.SAVE_KEY))
		var walk := ChoiceWalk.prepare(saved.get(ChoiceWalk.KEY))
		if not walk.is_empty():
			plan[ChoiceWalk.KEY] = walk
	return plan


func commit_prepared_history(plan: Dictionary) -> void:
	_history.commit_prepared_history(plan)
	_choice_proof.commit_marks(plan.get(ChoiceProof.SAVE_KEY, {}))
	guide_state.inherit_history(_history)
	if plan.has(ChoiceWalk.KEY):
		reached_choices.adopt(plan[ChoiceWalk.KEY])
	_latest_chapters.clear()
	_choice_positions.clear()
	cancel_confirmation()


var _age_chapter_check := Callable()
var _age_reference_check := Callable()


func bind_age_mode(chapter_check: Callable, reference_check: Callable) -> void:
	_age_chapter_check = chapter_check
	_age_reference_check = reference_check


func age_mode_changed() -> void:
	_choice_positions.clear()
	_latest_chapters.clear()
	_stop_preview()
	_speech_log.stop_voice()
	cancel_confirmation()
	if not is_visible_in_tree():
		return
	if _mode == "log":
		_refresh_log()
	elif _mode == "flow":
		if _flow_screen.has_method("reset_age_view"):
			_flow_screen.call("reset_age_view")
		else:
			_flow_screen.dismiss_choice_popup()
			_flow_screen.clear_pointer()
			_flow_screen.refresh_page()


func _age_chapter_locked(id: String) -> bool:
	return _age_chapter_check.is_valid() and not id.is_empty() and _age_chapter_check.call(id)


func _age_slot_locked(slot: Dictionary) -> bool:
	return _age_chapter_locked(str(slot.get("node_id", ""))) or _age_chapter_locked(str(slot.get("entry_id", "")))


func _age_mask_placements(route: Dictionary) -> void:
	for slot: Dictionary in route.get("placements",[]):
		if _age_slot_locked(slot):
			slot["keep_visible_when_locked"] = not slot.get("locked",true)
			slot["age_locked"] = true
			slot.merge({"locked":true,"preview_read":false,"can_jump":false,"chapter_start_available":false,
				"current":false,"choice_options":[],"title":"","guide_kind":""},true)


func _age_log_blocked(id: String, prelude: bool) -> bool:
	if not _age_reference_check.is_valid():
		return false
	var ref := _history.log_reference(id, prelude)
	return ref.is_empty() or _age_reference_check.call(ref)


func _age_log_row(index: int, prelude: bool, brief := false) -> Dictionary:
	var row := (_history.prelude_log_entry(index, not brief, _age_reference_check, brief) if prelude
		else _history.log_entry(index, not brief, _age_reference_check, brief))
	if row.get("age_locked", false):
		return {"text":"全年龄模式下隐藏此句。","speaker":"","can_jump":false}
	return row


func project_view(page_id: String) -> Dictionary:
	var cleared := _cleared_domain_confirmed()
	if _route_atlas != null:
		MapRoute.project(self)
		var slot_resolver := Callable(self, "_catalog_slot") if cleared else Callable()
		var route := _route_atlas.project_view(page_id, _history, _choice_proof, slot_resolver, true)
		var current := current_slot_id(page_id)
		if not current.is_empty():
			for slot: Dictionary in route.placements:
				if slot.slot_id == current:
					slot["current"] = true
					break
		_age_mask_placements(route)
		_apply_flow_guide(page_id, route)
		if page_id == OtaStoryGuide.PAGE_ID:
			_apply_ota_story_guide(route)
		_remember_choice_positions(page_id, route)
		return route
	var projection := _history.project_view(page_id)
	_choice_proof.annotate(page_id, projection)
	if cleared:
		_expose_legacy_catalog(page_id, projection)
	if not _current.is_empty() and (_current_display_page.is_empty() or page_id == _current_display_page):
		for slot: Dictionary in projection.get("placements", []):
			if slot.get("node_id", "") == _current:
				slot["current"] = true
				break
	_age_mask_placements(projection)
	_remember_choice_positions(page_id, projection)
	return projection


func select_flow_choice(page_id: String, slot_id: String, menu_id: String, option_id: String) -> bool:
	if _route_atlas == null or _mode != "flow" or _restoring or has_confirmation() \
			or not _flow_screen.is_open() or _flow_screen.active_page_id() != page_id:
		return false
	MapRoute.project(self)
	var slot_resolver := Callable(self, "_catalog_slot") if _cleared_domain_confirmed() else Callable()
	var changed := _route_atlas.select_choice(page_id, slot_id, menu_id, option_id, _history, _choice_proof,
		slot_resolver, true, _age_slot_locked)
	if changed:
		_choice_positions.erase(page_id)
		_stop_preview()
	return changed


func bind_flow_guide_context(read_flags: Callable) -> void:
	_guide_context = read_flags


func bind_flow_guide_gallery(read_profile: Callable, read_mode: Callable, visited: Callable) -> void:
	_guide_profile = read_profile
	_guide_progress_mode = read_mode
	_guide_visited = visited


func flow_guide_hero() -> String:
	return _guide_hero


func flow_guide_available() -> bool:
	return _route_atlas != null and ResourceLoader.exists(FLOW_GUIDE_PATH) \
		and FileAccess.file_exists(_guide_context_path)


func flow_guide_voice_root() -> String:
	return _guide_data_root


# Only read the two optional tables on the worker. No live player, profile,
# progress domain, selected route or gallery permission is captured.
func prepare_flow_guide() -> void:
	if _guide != null or _guide_worker != null or not is_inside_tree() or not flow_guide_available():
		return
	var worker := Thread.new()
	if worker.start(_read_guide.bind(_guide_route_path, _guide_data_root)) == OK:
		_guide_worker = worker
		get_tree().process_frame.connect(_discard_closed_guide)


func _discard_closed_guide() -> void:
	if _guide_worker == null or _guide_worker.is_alive():
		return
	if not is_instance_valid(_flow_screen) or not _flow_screen._sheets.is_visible_in_tree() \
			or _flow_screen._sheets.mode != "Guide":
		_collect_guide()


func _collect_guide() -> Dictionary:
	if _guide_worker == null:
		return {}
	get_tree().process_frame.disconnect(_discard_closed_guide)
	var result: Variant = _guide_worker.wait_to_finish()
	_guide_worker = null
	return result if result is Dictionary else {}


static func _read_guide(route_path: String, data_root: String) -> Dictionary:
	var script := load(FLOW_GUIDE_PATH) as GDScript
	if script == null or not script.can_instantiate():
		return {}
	var guide: RefCounted = script.new()
	if not guide.configure_path(route_path):
		return {}
	var gallery: RefCounted
	if ResourceLoader.exists(FLOW_GUIDE_CG_PATH):
		var optional := load(FLOW_GUIDE_CG_PATH) as GDScript
		if optional != null and optional.can_instantiate():
			gallery = optional.new()
			if not gallery.configure(data_root, route_path):
				gallery = null
	return {"guide":guide, "gallery":gallery}


func set_flow_guide_hero(hero_id: String) -> bool:
	if not _flow_can_locate() or hero_id == _guide_hero:
		return false
	if not _load_guide_target(hero_id):
		return false
	if not guide_state.select(hero_id):
		_set_notice("攻略设置暂未保存。")
	_stop_preview()
	return true


func _restore_guide_target() -> void:
	_guide_hero = ""
	if not guide_state.hero.is_empty():
		_load_guide_target(guide_state.hero)


func _load_guide_target(hero_id: String) -> bool:
	if not hero_id.is_empty():
		if hero_id not in ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"] or not flow_guide_available():
			return false
		if _guide == null:
			var result := _collect_guide()
			if result.is_empty() or not result.guide.inputs_match(_guide_route_path) \
					or result.gallery == null or not result.gallery.inputs_match(_guide_data_root, _guide_route_path):
				result = _read_guide(_guide_route_path, _guide_data_root)
			if result.is_empty():
				return false
			_guide = result.guide
			_guide_cg = result.gallery
	_guide_hero = hero_id
	return true


func story_choice_recommendations(reference: Dictionary) -> Dictionary:
	var node := History.scene_id(reference)
	var step := str(reference.get("step", ""))
	if node.is_empty() or step.is_empty() or node != _current_source:
		return {}
	var menu := "%s@%s" % [node, step]
	if node.begins_with("OTA:"):
		if not _ota_story_guide_enabled or _ota_story_guide == null or _current_ota_runtime.is_empty():
			return {}
		return _ota_story_guide.recommend(_current_ota_runtime).get(menu, {})
	var rows := _flow_guide_recommendations(_guide_hero, true)
	return rows.get(menu, {})


func _flow_guide_recommendations(page_id: String, live_story := false) -> Dictionary:
	if _guide_hero.is_empty() or _guide == null or not _route_atlas._views.has(page_id):
		return {}
	var from_node := _current_source if live_story or _mode == "flow" else ""
	var played := {}
	var decisions := {}
	if _route_atlas._reachability != null:
		var simulated: Dictionary = {} if live_story else _route_atlas._overrides.get(page_id, {})
		for menu: String in _route_atlas._reachability.menus:
			var actual := (_choice_proof.scoped_selected_row(menu, _history.epoch)
				if not from_node.is_empty() else _choice_proof.selected_row(menu))
			if not actual.is_empty():
				played[menu] = actual
			var selected: String = simulated.get(menu, actual)
			if not selected.is_empty():
				decisions[menu] = selected
	var flags: Dictionary = _guide_context.call() if _guide_context.is_valid() else {}
	return _guide.recommend(_guide_hero, decisions, from_node, flags, played)


func _apply_flow_guide(page_id: String, route: Dictionary) -> void:
	var recommendations := MapRoute.map_hints(self)
	var gallery_ready := _guide_cg != null and _guide_profile.is_valid() \
		and _guide_progress_mode.is_valid() and _guide_visited.is_valid()
	var progress_read := false
	var profile := {}
	var mode := ""
	for slot: Dictionary in route.get("placements", []):
		for option: Dictionary in slot.get("choice_options", []):
			option["guide_kind"] = ""
			if slot.get("locked", false):
				continue
			var kind: String = recommendations.get(option.menu_id, {}).get(option.id, "")
			if kind == "required":
				option["guide_kind"] = "required"
			option["recommended"] = kind == "required"
			if gallery_ready and not _guide_hero.is_empty() and (option.enabled or option.get("mapped",false)):
				if mode.is_empty():
					mode = _guide_progress_mode.call()
				var host: Object = _age_chapter_check.get_object() if _age_chapter_check.is_valid() else null
				if mode == _history.progress_mode:
					if not progress_read and _guide_cg.needs_flags(option.menu_id, option.id, mode):
						profile = _guide_profile.call()
						progress_read = true
					var mark: String = _guide_cg.choice_hint(option.menu_id,option.id,profile,mode,_guide_visited,host)
					if not mark.is_empty():
						option["guide_kind"] = mark
			if not option.guide_kind.is_empty():
				slot["guide_highlight"] = true


func set_ota_story_guide(enabled: bool) -> bool:
	if not _flow_can_locate() or _flow_screen.active_page_id() != OtaStoryGuide.PAGE_ID \
			or not project_view(OtaStoryGuide.PAGE_ID).has("story_guide"):
		return false
	_ota_story_guide_enabled = enabled
	_stop_preview()
	return true


func _apply_ota_story_guide(route: Dictionary) -> void:
	var cards: Array = route.get("placements", [])
	if not cards.any(func(slot: Dictionary) -> bool: return slot.slot_id == OtaStoryGuide.ENTRY_SLOT and not slot.locked):
		return
	if _ota_story_guide == null:
		var guide := OtaStoryGuide.new()
		if not guide.configure(_guide_route_path):
			return
		_ota_story_guide = guide
	route["story_guide"] = {"slot_id":OtaStoryGuide.ENTRY_SLOT, "enabled":_ota_story_guide_enabled}
	if not _ota_story_guide_enabled:
		return
	var atlas_cards: Array = _route_atlas._views[OtaStoryGuide.PAGE_ID].placements
	var playing_story := atlas_cards.any(func(slot: Dictionary) -> bool:
		return slot.section_id == OtaStoryGuide.SECTION_ID and slot.node_id == _current_source)
	if playing_story and _current_ota_runtime.is_empty():
		return
	var runtime := _current_ota_runtime if playing_story else {}
	var rows := _ota_story_guide.recommend(runtime, _route_atlas._overrides.get(OtaStoryGuide.PAGE_ID, {}))
	for slot: Dictionary in cards:
		if slot.get("section_id") != OtaStoryGuide.SECTION_ID or slot.locked:
			continue
		for option: Dictionary in slot.get("choice_options", []):
			var kind: String = rows.get(option.menu_id, {}).get(option.id, "")
			if option.enabled and kind in [OtaStoryGuide.SCORE_ADVICE, OtaStoryGuide.REQUIRED_ADVICE]:
				option["guide_kind"] = kind
				slot["guide_highlight"] = true


func bind_cleared_chapters(confirmed_active: Callable, chapter_offer: Callable) -> void:
	_cleared_active = confirmed_active
	_chapter_offer = chapter_offer


func cleared_catalog_available() -> bool:
	return _route_atlas != null and _cleared_domain_confirmed()


func cleared_catalog_expanded() -> bool:
	return _catalog_expanded and cleared_catalog_available()


func set_cleared_catalog_expanded(expanded: bool) -> bool:
	if not cleared_catalog_available() or _restoring or has_confirmation() or _catalog_expanded == expanded:
		return false
	_catalog_expanded = expanded
	_stop_preview()
	return true


func refresh_progress_mode() -> void:
	_catalog_expanded = true
	reached_choices = ChoiceWalk.new()
	_restore_guide_target()
	_choice_positions.clear()
	_latest_chapters.clear()
	clear_current_reference()
	_choice_proof.clear_pending()
	if _route_atlas != null:
		_route_atlas.reset_choices()
	if is_node_ready():
		cancel_confirmation()
		_stop_preview()
		_flow_screen.reset_progress_view()


func _cleared_domain_confirmed() -> bool:
	return _history.has_chapter_directory() and _cleared_active.is_valid() and _cleared_active.call() == true


func _cleared_offer(node_id: String) -> Dictionary:
	if not _cleared_domain_confirmed() or not _chapter_offer.is_valid():
		return {}
	var offer: Variant = _chapter_offer.call(node_id)
	return offer if offer is Dictionary else {}


func _catalog_slot(node_id: String) -> Dictionary:
	var slot := _history.route_slot(node_id)
	_expose_catalog_slot(slot, node_id)
	return slot


func _expose_catalog_slot(slot: Dictionary, node_id: String) -> void:
	if slot.locked:
		slot["node_id"] = node_id
		slot["title"] = _history._chapter_directory.title(node_id)
		slot["preview_read"] = false
		slot["can_jump"] = false
	slot["locked"] = false
	slot["cleared_catalog"] = true
	slot["chapter_start_available"] = _cleared_offer(node_id).get("available", false) == true


func _expose_legacy_catalog(page_id: String, projection: Dictionary) -> void:
	var nodes: Dictionary = _history._display_cells.get(page_id, {})
	var cells: Dictionary = _history._layouts.get(page_id, {}).get("cells", {})
	var by_cell := {}
	for original: Vector2i in nodes:
		by_cell[cells[original]] = nodes[original]
	for slot: Dictionary in projection.get("placements", []):
		var node_id: String = by_cell.get(Vector2i(slot.column, slot.row), "")
		if not node_id.is_empty():
			_expose_catalog_slot(slot, node_id)


func history_size() -> int:
	return _history.history_size()


func np_current_log_index(runtime: Dictionary, epoch: String) -> int:
	if _mode != "log" or not _restoring or runtime.get("epoch") != epoch:
		return -1
	var ref: Dictionary = runtime.get("reference", {})
	var wanted := JSON.stringify([epoch, runtime.get("visit_id"), History.scene_id(ref), ref.get("step")])
	return _history.np_page_index(epoch, wanted)


func bind_entry_availability(check: Callable) -> void:
	_history.bind_entry_availability(check)


func entry_by_id(id: String) -> Dictionary:
	return _history.entry_by_id(id)


func story_completion_name(page_id: String, chapter_id: String) -> String:
	if not page_id.is_empty():
		for page: Dictionary in _history.pages:
			if page.get("id") == page_id:
				return str(page.get("label", "")).trim_suffix("线")
	if not chapter_id.is_empty():
		var title := _history.chapter_title(chapter_id)
		if not title.is_empty():
			return "《%s》" % title
	return ""


func note_prelude_read(reference: Dictionary, view: Dictionary, mark: Dictionary) -> bool:
	var accepted := _history.note_prelude_read(reference, view, mark)
	_latest_chapters.clear()
	return accepted


func prelude_frame_needed(reference: Dictionary) -> bool:
	return _history.prelude_frame_needed(reference)


func prelude_live_mark_needed(reference: Dictionary) -> bool:
	return _history.prelude_live_mark_needed(reference)


func clear_prelude_tickets() -> void:
	_history.clear_prelude_tickets()


func note_aya_01e_body(epoch_id: String, previous: Dictionary, current: Dictionary) -> bool:
	return _history.note_aya_01e_body(epoch_id, previous, current)


func prelude_read_archive() -> Dictionary:
	return _history.prelude_read_archive()


func note_prelude_named_handoff(receipt: Dictionary) -> void:
	_history.note_prelude_named_handoff(receipt)


func reset_prelude_traversal() -> void:
	_history.reset_prelude_traversal()


func prelude_traversal_count() -> int:
	return _history.prelude_traversal_count()


func flush_prelude_traversals() -> bool:
	return _history.flush_prelude_traversals()


func put_prelude_read_archive(archive: Dictionary) -> void:
	_history.put_prelude_read_archive(archive)


func clear_current_reference() -> void:
	_current = ""
	_current_display_page = ""
	_current_source = ""
	_current_ota_runtime = {}
	if _route_atlas != null:
		_route_atlas.clear_located_chapter()


func open_flow(preferred_page := "") -> void:
	_open("flow")
	if _history.pages.is_empty():
		_set_notice("流程图数据未加载。")
		return
	_flow_screen.open_flow(preferred_page)
	_flow_screen.get_node("ReturnButton").grab_focus()


func open_log(prelude := false) -> void:
	_prelude_log_view = prelude
	_open("log")
	_refresh_log()


func _refresh_log() -> void:
	var voiced := func(id: String) -> bool: return not _log_voice_descriptor(id).is_empty()
	var count := _history.prelude_log_size() if _prelude_log_view else history_size()
	_speech_log.open_history(count, _age_log_row.bind(_prelude_log_view), voiced, _favorite_log_rows,
		_age_log_row.bind(_prelude_log_view, true))


func _favorite_log_rows(marks: Dictionary, prelude_prefix: int) -> Variant:
	var rows: Variant = _history.favorite_positions(marks, _prelude_log_view)
	if rows == null or prelude_prefix == 0:
		return rows
	var earlier: Variant = _history.favorite_positions(marks, true)
	if earlier == null:
		return null
	for index: int in rows:
		earlier.append(index + prelude_prefix)
	return earlier


func bind_log_voice_settings(prelude: Callable, speaker_gain: Callable, np_graph: Callable) -> void:
	_log_voice_prelude = prelude
	_log_voice_gain = speaker_gain
	_log_voice_np_graph = np_graph


func _log_voice_descriptor(id: String) -> Dictionary:
	var prelude := _prelude_log_view or _history.has_prelude_line(id)
	if _age_log_blocked(id, prelude):
		return {}
	if prelude:
		return LogVoice.from_prelude(_history.prelude_stored_line(id, true), _log_prelude_player())
	return _log_voice_lookup.read_bookmark(_history.read_confirmed_line_bookmark(id, true), _log_voice_np_graph)


func _log_prelude_player() -> Object:
	return _log_voice_prelude.call() if _log_voice_prelude.is_valid() else null


func _replay_log_voice(id: String, speaker: String) -> void:
	if not is_visible_in_tree() or _mode != "log" or _restoring or has_confirmation():
		return
	var voice := _log_voice_descriptor(id)
	if voice.is_empty():
		return
	var gain: float = _log_voice_gain.call(speaker) if _log_voice_gain.is_valid() else 1.0
	if gain <= 0.0 or (is_instance_valid(_log_voice_presentation) and _log_voice_presentation.get("_muted") == true):
		_speech_log.stop_voice()
		return
	var clip := LogVoice.load_clip(voice, _log_voice_presentation, _log_prelude_player())
	if clip == null:
		_speech_log.stop_voice()
		_set_notice("此句语音暂不可播放。")
		return
	_set_notice("")
	_speech_log.play_voice(clip, float(voice.volume_db) + linear_to_db(gain))


func close() -> void:
	if not visible or _restoring:
		return
	cancel_confirmation()
	_flow_screen.close()
	_stop_preview()
	_mode = ""
	hide()
	closed.emit()


func has_confirmation() -> bool:
	return _confirm.visible


func cancel_confirmation() -> void:
	if _restoring:
		# A real restore cannot be interrupted. A pending read-only plan can.
		if _map_worker == null:
			return
		_discard_map_check()
	_arrival.discard()
	_history.cancel()
	_pending_entry = ""
	_pending_chapter = ""
	_pending_map = ""
	_pending_prelude = {}
	_pending_prelude_replay = false
	if not _confirm.visible:
		return
	_log_jump.dismiss()
	_confirm.hide()
	_speech_log.set_process_input(true)
	_speech_log.focus_behavior_recursive = FOCUS_BEHAVIOR_INHERITED
	_flow_screen.focus_behavior_recursive = FOCUS_BEHAVIOR_INHERITED
	if is_instance_valid(_focus_before_confirm) and _focus_before_confirm.is_visible_in_tree():
		_focus_before_confirm.grab_focus()
	_focus_before_confirm = null


func finish_restore(success: bool) -> void:
	if not _restoring:
		return
	var chapter_start := not _pending_chapter.is_empty()
	_restoring = false
	cancel_confirmation()
	if success:
		close()
	else:
		_set_notice("未能从本章开始。" if chapter_start else "书签未能恢复。")


func _open(mode: String) -> void:
	cancel_confirmation()
	_stop_preview()
	_mode = mode
	var flow := mode == "flow"
	_speech_log.visible = not flow
	_flow_background.visible = flow
	_flow_design.visible = flow
	_flow_notice.hide()
	if not flow:
		_flow_screen.close()
	show()
	_select_confirmation(flow)


func _build_flow() -> void:
	_flow_background = ColorRect.new()
	_flow_background.name = "FlowBackground"
	_flow_background.color = FLOW_SURROUND
	_flow_background.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_flow_background)
	_flow_background.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_flow_design = Control.new()
	_place(self, _flow_design, "FlowDesign", Rect2(Vector2.ZERO, FLOW_BASE_SIZE))
	_flow_design.mouse_filter = MOUSE_FILTER_IGNORE

	_flow_screen = FlowScreen.new()
	_flow_screen.set_flow_data(self)
	_flow_screen.name = "FlowScreen"
	_flow_design.add_child(_flow_screen)
	_graph = _flow_screen.get_node("Graph")
	_flow_focus.attach(_graph)
	_flow_screen.closed.connect(close)
	_flow_screen.slot_requested.connect(_choose_slot)
	_flow_screen.slot_hovered.connect(_show_preview)
	_flow_screen.active_page_changed.connect(func(_page: String) -> void:
		_stop_preview()
		_flow_notice.hide()
	)

	_flow_notice = _label(_flow_design, "FlowNotice", Rect2(354, 137, 568, 40), 21)
	var paper := StyleBoxFlat.new()
	paper.bg_color = Color("f6fbfff5")
	paper.set_corner_radius_all(9)
	_flow_notice.add_theme_stylebox_override("normal", paper)
	_flow_notice.add_theme_color_override("font_color", FLOW_RED)
	_flow_notice.mouse_filter = MOUSE_FILTER_IGNORE
	_flow_notice.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_flow_notice.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_flow_notice.hide()
	_flow_screen.hover_requested.connect(FX.cue.bind("hover"))
	_flow_background.hide()
	_flow_design.hide()
	resized.connect(_fit_flow)
	_fit_flow()


func _fit_flow() -> void:
	var ratio := minf(size.x / FLOW_BASE_SIZE.x, size.y / FLOW_BASE_SIZE.y)
	_flow_design.scale = Vector2.ONE * ratio
	_flow_design.position = (size - FLOW_BASE_SIZE * ratio) * 0.5
	if is_instance_valid(_preview):
		_stop_preview()


func _set_notice(message: String) -> void:
	if not message.is_empty():
		FX.cue("issue")
	if _mode == "flow":
		_notice_serial += 1
		_flow_notice.text = message
		_flow_notice.visible = not message.is_empty()
		if _flow_notice.visible:
			var serial := _notice_serial
			get_tree().create_timer(3.0).timeout.connect(func() -> void:
				if is_instance_valid(_flow_notice) and _notice_serial == serial:
					_flow_notice.hide()
			, CONNECT_ONE_SHOT)
	else:
		_speech_log.notice.text = message


func _show_preview(slot: Dictionary, anchor: Rect2) -> void:
	_stop_preview()
	if slot.is_empty() or not visible or has_confirmation() or _mode != "flow":
		return
	if (slot.get("age_locked",false) or _age_chapter_locked(str(slot.get("node_id","")))
			or _age_chapter_locked(str(slot.get("entry_id","")))):
		return
	var owns_preview := _owns_preview.bind(_preview_request, slot["slot_id"])
	# A switch can start as soon as the old preview has been cleared on screen.
	# A fresh hover still observes the dwell to avoid loading passing cards.
	if _preview_cleared_at_draw != Engine.get_frames_drawn() or not _preview_can_draw():
		await get_tree().create_timer(PREVIEW_DWELL_SECONDS, false).timeout
	if not owns_preview.call():
		return
	if _preview_cleared_at_draw == Engine.get_frames_drawn() and _preview_can_draw():
		await RenderingServer.frame_post_draw
		await get_tree().process_frame
		if not owns_preview.call():
			return
	var read: bool = slot.get("preview_read", true)
	var cleared: bool = slot.get("cleared_catalog", false)
	var locked: bool = slot["locked"] or (not read and not cleared)
	var node: String = slot.get("node_id", "")
	var waiting := "暂无已读画面" if node.begins_with("Prelude:") else "暂无已读台词"
	if cleared and not read:
		waiting = "本模式尚无已读预览"
	var frames := [] if locked or not read else _history.preview_frames(node)
	if owns_preview.call():
		var heading := "" if slot["locked"] else str(slot.get("title", ""))
		var title_height := _preview_title.set_heading(heading, Preview.PREVIEW_SIZE.x, Graph.TITLE_SIZE)
		_preview.position = _preview_position(anchor, title_height)
		_preview.start(locked, frames, waiting, owns_preview, _prepare_preview_frame)


func _prepare_preview_frame(saved: Dictionary) -> Dictionary:
	# A playable chapter can still start with a restricted interval.
	# Check the restored row before publishing either the text or the stage.
	var frame: Dictionary = _history.prepare_preview_frame(saved)
	if _age_reference_check.is_valid() and _age_reference_check.call(frame.get("reference", {})):
		return {}
	return frame


func _preview_can_draw() -> bool:
	return RenderingServer.render_loop_enabled and DisplayServer.window_can_draw(get_window().get_window_id())


func _stop_preview() -> void:
	_preview_request += 1
	if _preview.is_visible_in_tree():
		_preview_cleared_at_draw = Engine.get_frames_drawn()
	_preview.stop()


func _owns_preview(request: int, slot_id: String) -> bool:
	return request == _preview_request and is_visible_in_tree() and _mode == "flow" \
		and not has_confirmation() and _graph.owns_preview(slot_id)


func _preview_position(anchor: Rect2, title_height := 0.0) -> Vector2:
	var inverse := get_global_transform().affine_inverse()
	return preload("res://flowchart/flow_ui.gd").preview_position((inverse * _flow_screen.get_global_transform()) * anchor, Preview.PREVIEW_SIZE, title_height)


func _choose_slot(slot: Dictionary) -> void:
	if has_confirmation() or slot.get("locked", true) or slot.get("age_locked", false) \
			or _age_chapter_locked(str(slot.get("node_id", ""))) or _age_chapter_locked(str(slot.get("entry_id", ""))):
		return
	if slot.get("planned_entry",false):
		var node:String=slot.get("node_id","")
		if not _flow_can_locate() or not mapped_entry(node) or _flow_screen.active_page_id()!=_guide_hero:return
		_reserve_guide_runner()
		_pending_map=node
		_arrival.prepare(node,_arrival_root)
		_ask("按攻略选项从《%s》进入个人线？\n未保存的进度可能丢失。" % str(slot.get("title","本章")))
		return
	var prompt := "跳转至《%s》？\n未保存的进度可能丢失。" % str(slot.get("title", "本章"))
	var cleared: bool = slot.get("cleared_catalog", false)
	if cleared and not _cleared_domain_confirmed():
		return
	if slot.get("stored_prelude", false):
		_pending_prelude = _history.prelude_stored_node(slot["node_id"])
		if not _pending_prelude.is_empty():
			_pending_prelude_replay = true
			_ask(prompt)
	elif slot.has("entry_id") and not cleared:
		_pending_entry = slot["entry_id"]
		_ask(prompt)
	elif slot.get("live_prelude", false):
		_pending_prelude = _history.prelude_live_mark(slot["node_id"])
		if not _pending_prelude.is_empty():
			_ask(prompt)
	elif slot.get("can_jump", false) and _history.request_node(slot["node_id"]):
		_ask(prompt)
	elif cleared:
		var node_id: String = slot["node_id"]
		var offer := _cleared_offer(node_id)
		if offer.get("available", false) == true:
			_pending_chapter = node_id
			_arrival.prepare(node_id,_arrival_root)
			_ask("从《%s》开头开始？\n未保存的进度可能丢失。" % str(slot.get("title", "本章")))
		elif slot.has("entry_id"):
			_pending_entry = slot["entry_id"]
			_ask(prompt)
		else:
			_set_notice(str(offer.get("reason", "暂不可从本章开头开始。")))


func _choose_line(row_id: String) -> void:
	if _age_log_blocked(row_id, _prelude_log_view):
		return
	if has_confirmation():
		return
	if _prelude_log_view:
		_pending_prelude = _history.prelude_stored_line(row_id)
		if not _pending_prelude.is_empty():
			_pending_prelude_replay = true
			_ask()
	elif _history.request_line(row_id):
		_ask()


func _ask(prompt := "") -> void:
	if _mode == "log":
		FX.cue("paper")
	_focus_before_confirm = get_viewport().gui_get_focus_owner()
	_flow_screen.clear_pointer()
	_stop_preview()
	if _mode == "flow":
		_prompt.text = prompt
	_accept.disabled = false
	_cancel.disabled = false
	_speech_log.stop_voice()
	_speech_log.set_process_input(false)
	_speech_log.focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED
	_flow_screen.focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED
	_confirm.show()
	if _mode == "log":
		_log_jump.show_log_jump()
	else:
		_cancel.grab_focus()


func _confirm_jump() -> void:
	if _restoring or not has_confirmation():
		return
	if not _pending_map.is_empty():
		_confirm_mapped_entry()
		return
	if not _pending_chapter.is_empty() and _cleared_offer(_pending_chapter).get("available", false) != true:
		cancel_confirmation()
		_set_notice("该章节入口已失效。")
		return
	if _pending_prelude_replay and _age_reference_check.is_valid() \
			and _age_reference_check.call(_pending_prelude.get("reference", {})):
		cancel_confirmation()
		return
	if not _pending_chapter.is_empty() or not _pending_entry.is_empty() or not _pending_prelude.is_empty():
		_begin_restore()
		if not _pending_chapter.is_empty():
			chapter_requested.emit(_pending_chapter)
		elif not _pending_entry.is_empty():
			entry_requested.emit(_pending_entry)
		else:
			prelude_rewind_requested.emit(_pending_prelude, _pending_prelude_replay)
		return
	var target := _history.confirm()
	if target.is_empty():
		cancel_confirmation()
		_set_notice("书签已失效。")
		return
	if target.replay_voice and _age_reference_check.is_valid() \
			and _age_reference_check.call(target.bookmark.runtime.reference):
		cancel_confirmation()
		return
	_begin_restore()
	restore_requested.emit(target["bookmark"], target["replay_voice"])


func _begin_restore() -> void:
	_restoring = true
	_arrival.admit(_pending_chapter)
	if _mode == "log":
		_log_jump.set_pending(true)
	else:
		_accept.disabled = true
		_cancel.disabled = true


func _build_confirmation() -> void:
	_confirm = Control.new()
	_confirm.name = "Confirm"
	_confirm.mouse_filter = MOUSE_FILTER_STOP
	_confirm.mouse_force_pass_scroll_events = false
	_confirm.hide()
	add_child(_confirm)
	_confirm.set_anchors_and_offsets_preset(PRESET_FULL_RECT)

	# Keep the wide chapter card for route names. Never reset it to the old log skin.
	_shade(_confirm, "Scrim", Color("#0e243d80"))
	_confirm_scrim = _confirm.get_node("Scrim")
	_confirm_card = Panel.new()
	_place(_confirm, _confirm_card, "Card", Rect2(0, 0, 720, 345))
	_prompt = _label(_confirm_card, "Question", Rect2(44, 103, 632, 126), 25)
	_prompt.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_prompt.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_accept = _button(_confirm_card, "Accept", "跳转", _confirm_jump)
	_cancel = _button(_confirm_card, "Cancel", "取消", cancel_confirmation)
	for button: Button in [_accept, _cancel]:
		var other := button.get_path_to(_cancel if button == _accept else _accept)
		button.focus_neighbor_left = other
		button.focus_neighbor_right = other
		button.focus_next = other
		button.focus_previous = other
	preload("res://flowchart/flow_ui.gd").confirmation(_confirm, true)
	_confirm.resized.connect(_place_confirmation)
	_place_confirmation()

	_log_jump = H12Confirm.new()
	_log_jump.name = "LogJump"
	_log_jump.hide()
	_confirm.add_child(_log_jump)
	_log_jump.confirmed.connect(_confirm_jump)
	_log_jump.canceled.connect(cancel_confirmation)


func _select_confirmation(flow: bool) -> void:
	_confirm_scrim.visible = flow
	_confirm_card.visible = flow
	_accept = _confirm_card.get_node("Accept") if flow else _log_jump.get_ok_button()
	_cancel = _confirm_card.get_node("Cancel") if flow else _log_jump.get_cancel_button()


func _place_confirmation() -> void:
	_confirm_card.position = (_confirm.size - _confirm_card.size) * .5


func _place(parent: Control, child: Control, child_name: String, rect: Rect2) -> void:
	child.name = child_name
	parent.add_child(child)
	child.position = rect.position
	child.size = rect.size


func _shade(parent: Control, child_name: String, color: Color) -> void:
	var shade := ColorRect.new()
	shade.name = child_name
	shade.color = color
	shade.mouse_filter = MOUSE_FILTER_IGNORE
	parent.add_child(shade)
	shade.set_anchors_and_offsets_preset(PRESET_FULL_RECT)


func _label(parent: Control, child_name: String, rect: Rect2, font_size: int) -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", font_size)
	_place(parent, label, child_name, rect)
	return label


func _bar(parent: Control, child_name: String, rect: Rect2, gap: int) -> HBoxContainer:
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", gap)
	_place(parent, bar, child_name, rect)
	return bar


func _button(parent: Control, child_name: String, caption: String, callback: Callable) -> Button:
	var button := Button.new()
	button.name = child_name
	button.text = caption
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	button.add_theme_font_size_override("font_size", 17)
	button.pressed.connect(callback)
	parent.add_child(button)
	return button


func guide_unlocked() -> bool:
	if not guide_state.permits_auto() or guide_state.domain != _history.progress_mode:
		return false
	# During a progress switch the previous domain must not lend its rights.
	if not _guide_progress_mode.is_valid() or _guide_progress_mode.call() != guide_state.domain:
		return false
	return guide_state.domain != guide_state.Domain.CLEARED or _cleared_domain_confirmed()

func guide_unavailable() -> String:
	if not guide_state.permits_auto():
		return "请先通关共通线第 166 章。"
	return "当前进度暂时无法使用此路线。"

func can_apply_guide(hero: String) -> bool:
	return not hero.is_empty() and hero == _guide_hero and hero==guide_state.hero \
		and guide_unlocked() and _guide!=null and _route_atlas!=null \
		and _route_atlas._entry_nodes.has(hero) \
		and not _age_chapter_locked(_route_atlas._entry_nodes[hero]) \
		and MapRoute.reachable(self,hero)

func mapped_entry(node: String) -> bool:
	if _route_atlas==null or node.is_empty() or _route_atlas.itinerary.is_empty():return false
	var route:Dictionary=_route_atlas.itinerary
	return node==route.entry and route.hero==_guide_hero and can_apply_guide(route.hero) and route.rows==guide_state.mapped

func clear_route_plan() -> bool:
	if guide_state.mapped.is_empty():return true
	if not guide_state.stage({}):return false
	if _route_atlas!=null:_route_atlas.itinerary={}
	_choice_positions.clear()
	_stop_preview()
	return true

func map_plan(plan: Dictionary) -> Dictionary:
	var hero: String=plan.hero
	if not _flow_can_locate() or not can_apply_guide(hero) or not _flow_screen.is_open() or not _guide_context.is_valid():
		return {"ok":false,"message":guide_unavailable()}
	var route:Dictionary=MapRoute.trace_plan(_route_atlas,_guide,hero,_guide_context.call(),plan.choices)
	if route.is_empty() or route.entry!=plan.id or not _flow_screen._route_buttons.has(hero):
		return {"ok":false,"message":"未能核对目标结局的选项，原路线保留。"}
	var entry:Dictionary=_flow_screen._book.entry(hero)
	if entry.get("node_id")!=route.entry or _flow_screen._book.boundary(hero,"main").is_empty():
		return {"ok":false,"message":"无法定位个人线起点。"}
	if not guide_state.stage(plan.choices):
		return {"ok":false,"message":"流程图设置暂时无法保存，请稍后重试。"}
	_route_atlas.itinerary=route
	_reserve_guide_runner()
	for group: String in _route_atlas._reachability.menus:
		_route_atlas.clear_choice(group)
	_route_atlas.clear_located_chapter()
	_choice_positions.clear()
	_stop_preview()
	return {"ok":true,"hero":hero,"node_id":plan.id,"slot_id":entry.slot_id,"choices":plan.choices.duplicate(),"steps":plan.steps}

func _reserve_guide_runner() -> void:
	if is_inside_tree():
		preload("res://fast/shelf.gd").reserve(get_node_or_null("/root/WinglessBoot"), "res://formal/flow_guide_run.gd")


func _exit_tree() -> void:
	_collect_guide()
	if _map_worker != null:
		_discard_map_check()


func _discard_map_check() -> void:
	_map_stop.post()
	_map_worker.wait_to_finish()
	_release_map_check()
	_restoring = false


func _release_map_check() -> void:
	get_tree().process_frame.disconnect(_poll_map_check)
	_map_worker = null
	_map_stop = null
	_map_finish = Callable()


func check_mapped_route(run: Callable, finish: Callable) -> Dictionary:
	var worker := Thread.new()
	var stop := Semaphore.new()
	if OS.has_feature("nothreads") or worker.start(run.bind(stop)) != OK:
		return finish.call(run.call(null))
	_map_worker = worker
	_map_stop = stop
	_map_finish = finish
	_prompt.text = "正在核对攻略选项和章节入口…"
	_cancel.disabled = false
	_cancel.grab_focus()
	get_tree().process_frame.connect(_poll_map_check)
	return {"pending": true}


func _poll_map_check() -> void:
	if _map_worker == null or _map_worker.is_alive():
		return
	var finish := _map_finish
	var result: Variant = _map_worker.wait_to_finish()
	_release_map_check()
	_cancel.disabled = true
	if not result is Dictionary:
		result = {"ok": false, "message": "无法核对攻略入口。"}
	_finish_mapped_entry(finish.call(result))


func _confirm_mapped_entry() -> void:
	var node:=_pending_map
	var host:=get_parent()
	MapRoute.project(self)
	if not mapped_entry(node) or not is_instance_valid(host) or not host.has_method("start_mapped_route") \
			or _mode!="flow" or _flow_screen.active_page_id()!=_guide_hero:
		cancel_confirmation()
		_set_notice("该攻略起点已失效，请重新设置攻略。")
		return
	_begin_restore()
	var result: Dictionary = host.start_mapped_route(_guide_hero, node)
	if not result.get("pending", false):
		_finish_mapped_entry(result)


func _finish_mapped_entry(result: Dictionary) -> void:
	finish_restore(result.get("ok",false))
	if not result.get("ok",false):
		_set_notice(result.get("message","未能进入该章节。"))


func actual_route_rows() -> Dictionary:
	var rows := {}
	for menu: String in _route_atlas._reachability.menus:
		var row := _choice_proof.selected_row(menu)
		if not row.is_empty():
			rows[menu] = row
	return rows


func validate_route_choices(proofs: Array) -> bool:
	if proofs.is_empty():
		return false
	for receipt: Dictionary in proofs:
		var options := _choice_proof._group_options(receipt.group)
		if receipt.selected not in receipt.offered or not receipt.offered.all(func(id: String) -> bool: return options.has(id)):
			return false
		var matches := false
		var option: Dictionary = options[receipt.selected]
		for candidate: Dictionary in option.get("cases",[]):
			if candidate.target == receipt.target and candidate.get("edge_id","") in ["",receipt.edge_id]:
				matches = true
		if not matches and option.get("target") != receipt.target:
			return false
		receipt["options"] = options.duplicate(true)
	return true


func commit_route_choices(proofs: Array, epoch: String) -> void:
	_choice_proof.clear_pending()
	for receipt: Dictionary in proofs:
		receipt["epoch"] = epoch
		_choice_proof._record_choice(receipt)
	_choice_positions.clear()

# A failed guide installation restores the very same live position into a fresh
# epoch. Retain exactly the choices that were in scope immediately before it.
# Never use selected_row() here: it also searches earlier playthroughs.
func guide_rollback_prefix(previous: Dictionary) -> Dictionary:
	var epoch: String = previous.get("epoch","")
	if epoch.is_empty() or epoch != _history.epoch or previous.get("product_id") != "main" \
			or _route_atlas == null or _route_atlas._reachability == null:
		return {}
	var rows := {}
	for menu: String in _route_atlas._reachability.menus:
		var row := _choice_proof.scoped_selected_row(menu,epoch)
		if not row.is_empty():
			rows[menu] = row
	return rows


func resume_guide_prefix(rows: Dictionary, previous: Dictionary, prior: Dictionary) -> void:
	var old_epoch: String = previous.get("epoch","")
	var new_epoch: String = prior.get("epoch","")
	if rows.is_empty() or old_epoch.is_empty() or new_epoch.is_empty() or old_epoch == new_epoch \
			or old_epoch != _history.epoch or prior.get("kind") not in ["line","choice"] \
			or previous.get("visit_id") != prior.get("visit_id") or previous.get("event",{}).get("kind") != prior.kind:
		return
	for key: String in ["source","scene","step"]:
		if not prior.has(key) or prior[key] != previous.reference.get(key):
			return
	for menu: String in rows:
		if not str(rows[menu]).is_empty() and _choice_proof.scoped_selected_row(menu,old_epoch) == rows[menu]:
			_choice_proof._evidence[menu]["last_epoch"] = new_epoch
