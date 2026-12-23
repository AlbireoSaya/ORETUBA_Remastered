extends RefCounted
## Independent phase03-search check. Loaded only by the external runner.
const LR := ["cg:ai_37", "cg:yy_06", "cg:yy_07"]
const BUNNY := ["cg:ai_37", "cg:ai_39", "cg:asu62", "cg:yy_07", "cg:yy_19", "cg:yy_20", "cg:e_yy_19"]
const BOTH := ["cg:ai_37", "cg:yy_07"]
const FILTERS := {
	"LR2001": LR, "ＬＲ２００１": LR, "巴尼D": BUNNY, "巴尼Ｄ": BUNNY,
	"LR2001 巴尼Ｄ": BOTH, "ＬＲ２００１ 巴尼D": BOTH
}


func _type(host, term: String) -> void:
	for i in term.length():
		for down: bool in [true, false]:
			var key := InputEventKey.new()
			key.unicode = term.unicode_at(i)
			key.keycode = term.to_upper().unicode_at(i)
			key.physical_keycode = key.keycode
			key.pressed = down
			Input.parse_input_event(key)
			await host._frames()


func run(host) -> Dictionary:
	var failures: Array[String] = []
	var seen := {}
	host.main.action("gallery")
	host.main.gallery_command("cg")
	await host._frames(3)
	var viewer = host.main.get_node_or_null("Gallery")
	if viewer == null or host.state().get("tab") != "cg":
		return {"ok": false, "failures": ["CG gallery unavailable"]}
	for term: String in FILTERS:
		await host.key(KEY_F)
		await _type(host, term)
		var state: Dictionary = host.state()
		var ids: Array = viewer.book.matches.duplicate()
		seen[term] = ids
		if state.get("query") != term.to_lower() or state.get("results") != ids.size() or ids != FILTERS[term]:
			failures.append("search " + term)
		await host.key(KEY_ESCAPE)
	await host.key(KEY_F)
	await host.key(KEY_BACKSPACE)
	await host.key(KEY_ESCAPE)
	if not viewer.book.query.is_empty() or viewer.book.matches.size() != 242:
		failures.append("clear search")
	await host.key(KEY_ESCAPE, 3)
	if not host.state().is_empty():
		failures.append("return to title")
	return {"ok": failures.is_empty(), "failures": failures, "matches": seen}
