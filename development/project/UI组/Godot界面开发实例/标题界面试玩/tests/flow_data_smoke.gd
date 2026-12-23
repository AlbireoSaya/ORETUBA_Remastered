extends SceneTree

const FlowData = preload("res://flowchart/flow_data.gd")
const PAGE_ORDER := ["common", "asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki", "prelude"]
const PAGE_COUNTS := [321, 57, 7, 55, 32, 53, 77, 37, 50]
const ENTRY_IDS := [
	"Prelude:p01_01a.sob", "Prelude:p02_01a.sob", "Prelude:p03_01a.sob",
	"Prelude:02_01a.sob", "Prelude:03_01a.sob", "Prelude:p04_01a.sob",
]

var _failures := 0


func _initialize() -> void:
	var example := FlowData.new()
	var empty := FlowData.new(false)
	var catalog := example.page_catalog()
	var all_count := 0
	var visible_count := 0
	_check(catalog.size() == 9, "The provider exposes the nine approved pages")
	_check(example.project_view("other").is_empty(), "An unknown page has no projection")
	_check(example.current_page_id() == "prelude", "The demo starts on Prelude")
	_check(empty.current_slot_id("prelude").is_empty(), "An empty fixture has no current visit")

	for index in catalog.size():
		var page_id: String = catalog[index].id
		_check(page_id == PAGE_ORDER[index], "Page order matches the pinned directory")
		var view := example.project_view(page_id)
		_check(view.id == page_id and view.label == catalog[index].label, "The page keeps its own label")
		var slots: Array = view.placements
		all_count += slots.size()
		_check(slots.size() == PAGE_COUNTS[index], "Each page keeps all its chapter placements")
		var coordinates := {}
		var from_slots := {}
		for slot: Dictionary in slots:
			_check(not from_slots.has(slot.slot_id), "Slot tokens are unique within the page")
			from_slots[slot.slot_id] = slot
			var coordinate := Vector2i(slot.column, slot.row)
			_check(not coordinates.has(coordinate), "No overlapping cards in " + page_id)
			coordinates[coordinate] = true
			if slot.locked:
				_check(not slot.has("node_id") and not slot.has("title") and not slot.has("entry_id"),
					"A locked slot includes geometry without identity or title")
			else:
				visible_count += 1
		for link: Dictionary in view.links:
			_check(link.traversed and from_slots[link.from_slot].visited and from_slots[link.to_slot].visited,
				"Visible connection joins two traveled chapters")
		for link: Dictionary in view.frontier_links:
			_check(not from_slots[link.from_slot].locked and from_slots[link.to_slot].locked
				and view.frontier_slot_ids.has(link.to_slot), "Frontier connections lead to immediate locked chapters")
		if page_id not in ["common", "prelude"]:
			_check(view.links.is_empty() and slots.all(func(s: Dictionary) -> bool: return s.locked),
				"Personal routes reveal no chapter information until played")
	_check(all_count == 689 and visible_count == 24, "All geometry survives while the fixture exposes only intended chapters")

	var blank_prelude := empty.project_view("prelude")
	var granted: Array = []
	for slot: Dictionary in blank_prelude.placements:
		if not slot.locked:
			granted.append(slot.node_id)
			_check(slot.can_enter and slot.is_entry and not slot.visited and not slot.can_jump,
				"An independent entry can open before a visit and has no jump bookmark")
	_check(granted == ENTRY_IDS and blank_prelude.links.is_empty(), "Only the six independent chapters open on a new profile")
	_check(blank_prelude.placements.all(func(slot: Dictionary) -> bool: return not slot.has("choice_state")),
		"An empty profile has no choice marks on parallel open chapters or their frontier")
	_check(empty.project_view("common").placements.all(func(s: Dictionary) -> bool: return s.locked),
		"The empty fixture contains no sample travel")

	var prelude := example.project_view("prelude")
	var known := {}
	for slot: Dictionary in prelude.placements:
		if not slot.locked:
			known[slot.node_id] = slot
	var junction: Dictionary = known["Prelude:03_03b.sob"]
	var yes: Dictionary = known["Prelude:03_03c1.sob"]
	var no: Dictionary = known["Prelude:03_03c2.sob"]
	var merge: Dictionary = known["Prelude:03_03d.sob"]
	var current: Dictionary = known["Prelude:03_03e.sob"]
	_check(junction.is_branch and junction.column == prelude.primary_column, "The demonstrated choice opens in the middle lane")
	_check(yes.row == no.row and yes.column < junction.column and no.column > junction.column,
		"The two sibling alternatives occupy opposite sides of the same row")
	_check(merge.column == junction.column and merge.row == yes.row + 1, "Both branches come together on the middle lane")
	_check(current.current and current.slot_id == example.current_slot_id("prelude") and current.title == "和掉队女孩玩耍的男孩们",
		"The fixture current slot and published title match the approved sketch")
	_check(_has_pair(prelude, junction, yes) and _has_pair(prelude, junction, no)
		and _has_pair(prelude, yes, merge) and _has_pair(prelude, no, merge) and _has_pair(prelude, merge, current),
		"The four fork and merge edges and current path are shown")
	var common := example.project_view("common")
	_check(common.links.size() == 9 and example.current_slot_id("common").is_empty(),
		"The long Common page contains a validated opening segment and no second current marker")
	var chosen := _with_mark(common, "chosen")
	var rejected := _with_mark(common, "not_chosen")
	_check(chosen.get("node_id") == "OT:s01_02d1.sob" and rejected.get("locked", false)
		and common.frontier_slot_ids.has(rejected.get("slot_id")), "Sample marks distinguish the chosen and anonymous rejected siblings")

	if _failures == 0:
		print("PASS flow data: nine pages, 689 placements, locked metadata isolation, both real Prelude branches, and six independent entries")
	quit(1 if _failures else 0)


func _has_pair(view: Dictionary, a: Dictionary, b: Dictionary) -> bool:
	return view.links.any(func(link: Dictionary) -> bool:
		return link.from_slot == a.slot_id and link.to_slot == b.slot_id)


func _with_mark(view: Dictionary, state: String) -> Dictionary:
	for slot: Dictionary in view.placements:
		if slot.get("choice_state") == state:
			return slot
	return {}


func _check(condition: bool, description: String) -> void:
	if not condition:
		_failures += 1
		printerr("FAIL: " + description)
