extends RefCounted
## Read-only scoring advice for the original After Story 24_1a through 24_5b.

const PAGE_ID := "prelude"
const SECTION_ID := "OTA:24_1a"
const ENTRY_NODE := SECTION_ID
const ENTRY_SLOT := "prelude/OTA:24_1a/OTA:24_1a"
const ENTRY_ID := "OTA:extra@SOB_CODE:16756:additional_story:OTA:24_1a"
const SCORE_ADVICE := "story_score"
const REQUIRED_ADVICE := "story_required"

const ROOT_SCENE := "24_1a"
const SCORE_FLAG := "286"
const ATLAS_SHA := "a1fb4ea9cd356dc4fcab5e84c1477cf20cd822bf33b9254e01602a0142f13ed9"

var _chapters := {}
var _terms: Array[Dictionary] = []
var _initial := 0
var _threshold := 0


func configure(atlas_path: String) -> bool:
	_chapters.clear()
	_terms.clear()
	if not FileAccess.file_exists(atlas_path):
		return false
	var data := FileAccess.get_file_as_bytes(atlas_path)
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(data)
	if hash.finish().hex_encode() != ATLAS_SHA:
		return false
	var atlas: Dictionary = JSON.parse_string(data.get_string_from_utf8())
	for view: Dictionary in atlas.views:
		if view.id != PAGE_ID:
			continue
		for section: Dictionary in view.sections:
			if section.id == SECTION_ID:
				return _configure_story(section)
	return false


func _configure_story(section: Dictionary) -> bool:
	if section.entry_node != ENTRY_NODE or section.entry_id != ENTRY_ID:
		return false
	var chapters := {}
	for node: Dictionary in section.nodes:
		chapters[node.node_id.trim_prefix("OTA:")] = int(node.number)
	var terms: Array[Dictionary] = []
	for edge: Dictionary in section.edges:
		if edge.from != "OTA:24_4e" or edge.to != "OTA:24_5a":
			continue
		var score: Dictionary = edge.gate.score
		for term: Dictionary in score.terms:
			var scene: String = term.menu.get_slice("@", 0).trim_prefix("OTA:")
			var deltas: Array[int] = []
			for delta: Variant in term.deltas:
				deltas.append(int(delta))
			terms.append({"menu": term.menu, "scene": scene, "chapter": chapters[scene], "deltas": deltas})
		_terms = terms
		_chapters = chapters
		_initial = int(score.initial)
		_threshold = int(score.threshold)
		return not _terms.is_empty()
	return false


func recommend(runtime: Dictionary = {}, preview_rows: Dictionary = {}) -> Dictionary:
	if _terms.is_empty():
		return {}
	var progress := _progress(runtime)
	if progress.is_empty():
		return {}
	var result := {}
	var low: int = progress.score
	var high := low
	for index in range(int(progress.next), _terms.size()):
		var future_max := _terms.size() - index - 1
		# The pinned story visits all remaining menus once and each can award one point.
		# A later preview may be changed, so it cannot disqualify an earlier scoring row.
		if low >= _threshold or high + 1 + future_max < _threshold:
			break
		var term := _terms[index]
		var kind := SCORE_ADVICE
		if high + future_max < _threshold and term.deltas.count(1) == 1:
			kind = REQUIRED_ADVICE
		var rows := {}
		for row in term.deltas.size():
			if term.deltas[row] == 1:
				rows["row-%d" % row] = kind
		result[term.menu] = rows
		var picked := _preview_row(term, preview_rows)
		if picked >= 0:
			var delta := int(term.deltas[picked])
			low += delta
			high += delta
		else:
			high += 1
	return result


func _progress(runtime: Dictionary) -> Dictionary:
	if runtime.is_empty():
		return {"score": _initial, "next": 0}
	var reference := _object(runtime, "reference")
	if reference.get("source") != "OTA" or not _chapters.has(reference.get("scene")):
		return {}
	var local := _object(_object(_object(runtime, "state"), "side"), "OTA")
	var epoch: Variant = runtime.get("epoch")
	if not epoch is String or epoch.is_empty() or local.get("epoch") != epoch or local.get("root") != ROOT_SCENE:
		return {}
	var owner := _object(local, "flow_entry")
	if local.has("flow_entry") and (owner.get("id") != ENTRY_ID or owner.get("epoch") != epoch or owner.get("phase") != "playing"):
		return {}
	var chosen: Variant = local.get("selected")
	var score: Variant = _object(local, "flags").get(SCORE_FLAG)
	if not chosen is Dictionary or not score is int:
		return {}
	var chapter: int = _chapters[reference.scene]
	var next := 0
	var counted := _initial
	for term: Dictionary in _terms:
		var row: Variant = chosen.get(term.scene)
		if row == null:
			if term.chapter < chapter:
				return {}
			continue
		if term.chapter > chapter or not row is int or row < 0 or row >= term.deltas.size():
			return {}
		counted += int(term.deltas[row])
		next += 1
	return {"score": score, "next": next} if score == counted else {}


static func _object(parent: Dictionary, name: String) -> Dictionary:
	var value: Variant = parent.get(name)
	return value if value is Dictionary else {}


static func _preview_row(term: Dictionary, previews: Dictionary) -> int:
	var chosen: Variant = previews.get(term.menu)
	for row in term.deltas.size():
		if chosen == "row-%d" % row:
			return row
	return -1
