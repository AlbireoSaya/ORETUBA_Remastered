extends RefCounted
## Exercise the actual gallery key handlers without a stage, audio or a save.
const Gallery := preload("res://motion/gateway/gallery.gd")
const Book := preload("res://motion/gateway/catalogue.gd")
const INDEX_SHA := "8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355"
# Test oracle from neighbouring drawings, independent of Slot.ARM_POSE.
# Sought code, same-arm reference, left, right, Tab, number of expressions.
const CASES := [
	["hiy_c14x", "hiy_c03x", "hiy_c12x", "hiy_c25x", "hiy_c01x", 5],
	["hiy_c15x", "hiy_c01x", "hiy_c13x", "hiy_c16x", "hiy_c02x", 9],
	["hiy_e14x", "hiy_e10x", "hiy_e10x", "hiy_e24x", "hiy_e05x", 3],
]
var _errors := []
var _checks := 0


func _need(ok: bool, label: String) -> void:
	_checks += 1
	if not ok:
		_errors.append(label)


func _guards(row: Dictionary) -> void:
	for key: String in ["id", "sha256", "file", "eligible"]:
		var other := row.duplicate()
		if key == "eligible":
			other[key] = false
		else:
			other[key] += "-changed"
		var test := Book.new()
		test.prepare({"portraits": [other]})
		var note := "%s invalid %s" % [row.id, key]
		if key == "eligible":
			_need(test.items.is_empty() and test.resolve(other.id).is_empty(), note)
		else:
			_need(test.caption(other.id, "pose") == row.pose and
				test._identity(other, "pose") == row.pose_id and test.keywords[other.id].contains(row.pose), note)


func _exercise(g: Gallery, case_data: Array) -> Dictionary:
	var b := g.book
	var code: String = case_data[0]
	var id := "portrait:" + code
	var row: Dictionary = b.items[id]
	var ref: Dictionary = b.items["portrait:" + case_data[1]]
	var want: String = ref.pose
	var queries := [code.to_upper(), id, row.asset_key, code + " " + want]
	queries.append_array(row.aliases)
	for query: String in queries:
		g.search_for(query)
		_need(b.matches == [id], code + " query " + query)
	g.submit_search("")
	_need(b.current == id and is_same(b.row(), row), code + " row")
	_need(b.field(row, "pose") == want and b.caption(id, "pose") == want and
		b._identity(row, "pose") == ref.pose_id, code + " display")
	g.search_for(code + " " + row.pose)
	_need(b.matches.is_empty(), code + " old label")
	g.search_for("")
	g.command("field:3")
	var hit := false
	for item: Dictionary in b.choices:
		if item.token == ref.pose_id:
			hit = item.id == id and item.text == want and item.count == case_data[5]
	_need(hit, code + " pose list")
	g.command("field:4")
	_need(b.choices.size() == case_data[5], code + " expressions")
	var keys := [KEY_LEFT, KEY_RIGHT, KEY_TAB]
	var reached := []
	for i in keys.size():
		g.choose(id)
		g.handle_key(keys[i])
		reached.append(b.current)
		_need(b.current == "portrait:" + case_data[i + 2] and g.trial.bookmarks.portraits == b.current,
			code + " key " + str(keys[i]))
	g.search_for(row.outfit + " " + row.camera + " " + want)
	g.choose(id)
	g.handle_key(KEY_TAB)
	_need(b.matches.size() == case_data[5] and b.current == id, code + " filtered Tab")
	g.handle_key(KEY_RIGHT)
	_need(b.current == reached[1], code + " filtered right")
	_guards(row)
	return {"id": id, "original": [row.pose_id, row.pose], "shown": [ref.pose_id, b.caption(id, "pose")],
		"queries": queries, "left_right_tab": reached, "filtered": b.matches.duplicate()}


func run(host: SceneTree) -> Dictionary:
	if FileAccess.get_sha256(Book.FILE) != INDEX_SHA:
		return {"ok": false, "failures": ["catalogue version"]}
	var g := Gallery.new()
	g.hide()
	host.root.add_child(g)
	g.trial = {"bookmarks": {}, "voice": false}
	g.tab = "portraits"
	g._sheet = Gallery.Sheet.new()
	g.add_child(g._sheet)
	g._sheet.setup(g)
	g._read_book()
	var b := g.book
	b.open(g.tab, "")
	var results := []
	for case_data: Array in CASES:
		results.append(_exercise(g, case_data))
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Book.FILE))
	for mode: String in Book.FIELDS:
		var ordered := []
		for row: Dictionary in data[mode]:
			ordered.append(row.id)
			_need(b.modes.get(row.id) == mode and b.items.get(row.id) == row, row.id + " original")
		_need(ordered == b.ordering[mode], mode + " order")
	_need(b.items.size() == data.portraits.size() + data.cg.size(), "admitted total")
	g.free()
	return {"ok": _errors.is_empty(), "failures": _errors, "checks": _checks, "cases": results,
		"catalogue": INDEX_SHA, "portraits": data.portraits.size(), "cg": data.cg.size()}
