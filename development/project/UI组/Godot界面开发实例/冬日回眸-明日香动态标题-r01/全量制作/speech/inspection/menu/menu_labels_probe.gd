extends RefCounted
## Check the five renamed branches on the live sheet, without a save or stage.
const Book := preload("res://motion/gateway/catalogue.gd")
const Gallery := preload("res://motion/gateway/gallery.gd")
const INDEX_SHA := "8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355"
# Pose ID, menu label and members in issued catalogue order.
const GROUPS := [
	["cit01e","叉腰点颊",["portrait:cit01e","portrait:cit01m"]],
	["pon01e","伸臂张掌",["portrait:pon01e","portrait:pon01k"]],
	["pon01h","垂臂张掌",["portrait:pon01h"]],
	["hiy07b","屈指靠近下巴",["portrait:extra_hiy_002","portrait:extra_hiy_002_v275","portrait:hiy07b","portrait:hiy07n"]],
	["hiy02b","屈指靠近下巴",["portrait:hiy02b","portrait:hiy02n"]],
]
const KEYS := [KEY_LEFT, KEY_RIGHT, KEY_TAB, KEY_UP, KEY_DOWN, KEY_Q, KEY_E, KEY_C]
const SHIFTS := [[4,-1],[4,1],[3,1],[0,-1],[0,1],[1,-1],[1,1],[2,1]]
var _errors := []
var _checks := 0


func _need(ok: bool, note: String) -> void:
	_checks += 1
	if not ok and _errors.size() < 32:
		_errors.append(note)


func _control(data: Dictionary, labels: Dictionary) -> Book:
	# Same issued IDs, names, pose keys and arm corrections. Disable only the
	# eleven new text rules by giving those test copies unknown digests.
	var context := data.duplicate(true)
	for row: Dictionary in context.portraits:
		if row.id in labels:
			var field := "sha256" if row.has("sha256") else "recipe_id"
			row[field] += "-unreviewed"
	var book := Book.new()
	book.prepare(context)
	book.open("portraits", "")
	return book


func _all_rows(book: Book, control: Book, data: Dictionary, labels: Dictionary) -> void:
	for mode: String in Book.FIELDS:
		var order := []
		for row: Dictionary in data[mode]:
			var id: String = row.id
			order.append(id)
			_need(book.items.get(id) == row and book.modes[id] == mode, id + " raw")
			var words: String = control.keywords[id]
			if id in labels:
				_need(control.caption(id, "pose") == row.pose and words.contains(row.pose), id + " digest")
				words = words.replace(row.pose, labels[id])
			_need(book.keywords[id] == words, id + " words")
			var same := true
			for i in Book.FIELDS[mode].size():
				var key: String = Book.FIELDS[mode][i]
				var before: Dictionary = control._branches[id][i]
				var after: Dictionary = book._branches[id][i]
				var expected: String = labels[id] if key == "pose" and id in labels else before.caption
				same = same and after.caption == expected and after.token == before.token and after.rank_label == before.label
			_need(same, id + " branches and ranking")
		_need(book.ordering[mode] == order, mode + " order")
	_need(book.items.size() == 1909 and book._aliases == control._aliases, "total and alias identities")
	for id: String in ["portrait:hiy_c14x", "portrait:hiy_c15x", "portrait:hiy_e14x"]:
		var value := "手靠髋部" if id == "portrait:hiy_c15x" else "前臂横放"
		_need(book.caption(id, "pose") == value, id + " prior mapping")
	_need(book.caption("portrait:kin02a", "pose") == "背手", "kin02a preserved")
	book.filter("单手举拳")
	_need(book.matches.size() == 5, "other actor retains existing pose")
	for id: String in book.matches:
		_need(book.items[id].actor_id == "nar", id + " existing pose")
	book.filter("")


func _case(g: Gallery, control: Book, group: Array, id: String) -> Dictionary:
	var b := g.book
	var row: Dictionary = b.items[id]
	var title: String = group[1]
	var members: Array = group[2]
	var code := b.code(id)
	_need(b.field(row, "pose") == title and b.caption(id, "pose") == title and
		b._identity(row, "pose") == group[0], id + " label and token")
	for key: String in ["id", "pose", "pose_id", "eligible"]:
		var test := row.duplicate()
		if key == "eligible":
			test[key] = false
		else:
			test[key] += "-changed"
		_need(b.field(test, "pose") == test.pose, id + " guarded " + key)
	var terms := [code, id, row.asset_key]
	terms.append_array(row.aliases)
	for term: String in terms:
		if term.is_empty():
			continue
		g.search_for(term)
		control.filter(term)
		_need(id in b.matches and b.matches == control.matches, id + " old identifier " + term)
		g.search_for(term + " " + title)
		_need(id in b.matches, id + " combined " + term)
	g.search_for(code + " " + row.pose)
	_need(id not in b.matches, id + " obsolete words")
	g.search_for("")
	control.filter("")
	g.choose(id)
	_need(is_same(b.row(), row), id + " raw reference")
	g.command("field:3")
	var selected := false
	for item: Dictionary in b.choices:
		if item.token == group[0]:
			selected = item.text == title and item.id == id and item.count == members.size()
	_need(selected, id + " list")
	g.command("field:4")
	var faces := []
	for item: Dictionary in b.choices:
		faces.append(item.id)
	_need(faces == members, id + " faces")
	control.select(id)
	var reached := []
	for i in KEYS.size():
		g.choose(id)
		var step: Array = SHIFTS[i]
		var old_target := control.shift(step[0], step[1])
		g.handle_key(KEYS[i])
		reached.append(b.current)
		_need(old_target == b.current and g.trial.bookmarks.portraits == old_target, id + " key " + str(i))
	var query: String = row.outfit + " " + row.camera + " " + title
	g.search_for(query)
	_need(b.matches == members, id + " isolated group")
	g.choose(id)
	g.handle_key(KEY_TAB)
	_need(b.current == id, id + " filtered Tab")
	g.handle_key(KEY_RIGHT)
	_need(b.current == reached[1], id + " filtered right")
	g.handle_key(KEY_LEFT)
	_need(b.current == id, id + " filtered left")
	var f: Font = g._sheet._font
	var facet := g._sheet._facet_points("pose", title)
	var widths := [
		f.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, facet).x,
		f.get_string_size(row.actor + "  ·  " + title, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x,
		f.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x
	]
	_need(widths[0] <= 179.0 and widths[1] <= 290.0 and widths[2] <= 290.0, id + " text width")
	return {"id": id, "title": title, "pose_id": group[0], "members": faces, "keys": reached, "widths": widths}


func run(host: SceneTree) -> Dictionary:
	if FileAccess.get_sha256(Book.FILE) != INDEX_SHA:
		return {"ok": false, "failures": ["index version"]}
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Book.FILE))
	var labels := {}
	for group: Array in GROUPS:
		for id: String in group[2]:
			labels[id] = group[1]
	var g := Gallery.new()
	g.size = Gallery.FRAME
	host.root.add_child(g)
	g.trial = {"bookmarks": {}, "voice": false}
	g.tab = "portraits"
	var paper := ColorRect.new()
	paper.color = Color("eff7fa")
	paper.size = g.size
	g.add_child(paper)
	g._sheet = Gallery.Sheet.new()
	g._sheet.size = g.size
	g.add_child(g._sheet)
	g._sheet.setup(g)
	g._read_book()
	g.book.open(g.tab, "")
	var control := _control(data, labels)
	_all_rows(g.book, control, data, labels)
	var reports := []
	for group: Array in GROUPS:
		for id: String in group[2]:
			reports.append(_case(g, control, group, id))
	_need(labels.size() == 11 and reports.size() == 11, "tested members")
	for sample: Array in [["屈指靠近下巴", "portrait:extra_hiy_002_v275", 6, "labels-hiy"],
			["张掌", "portrait:pon01h", 3, "labels-pon"]]:
		g._sheet.search.text = sample[0]
		g.search_for(sample[0])
		_need(g.book.matches.size() == sample[2] and sample[1] in g.book.matches, sample[3] + " results")
		g.choose(sample[1])
		if sample[3] == "labels-pon":
			g.command("field:3")
			_need(g.book.choices.size() == 2, "two separate palm gestures")
		await host._frames(2)
		_need(g._sheet._at(Vector2(200, 340)) == "field:3", "pose hit area")
		host.snap(sample[3], {"id":sample[1], "query":sample[0], "items":g.book.matches.duplicate()})
	g.free()
	return {"ok": _errors.is_empty(), "failures": _errors, "checks": _checks, "cases": reports,
		"catalogue": INDEX_SHA, "portraits": data.portraits.size(), "cg": data.cg.size()}
