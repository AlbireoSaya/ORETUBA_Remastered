extends RefCounted
## Run only from an isolated formal test host. No storage operations.
const Endings := preload("res://motion/endings.gd")
const Progress := preload("res://formal/flow_product_progress.gd")
const Slots := preload("res://formal/slot_progress.gd")
const KEYS := ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"]
const CASES := [
	["asu21", "asu20"], ["miy01", "miy05"], ["hiy10a", "hiy09"],
	["nar25", "nar13"], ["ai_36a", "ai_38"], ["kob28a", "kob27"], ["mis76", "mis74a"]
]
const FLOW := "flow_good_end_returns_v1"
const CONFIRMED := "h12_confirmed_endings"


class History:
	extends RefCounted
	var _order := ['["test","OTV:M09_02","line-20"]']
	var returned := true

	func read_confirmed_line_bookmark(_key: String) -> Dictionary:
		return {"runtime": {"product_id": "main",
			"reference": {"source": "OTV", "scene": "M09_02", "step": "line-20"},
			"state": {"side": {"OTV": {"movie_returned": returned}}}}}


static func _expect(out: Dictionary, ok: bool, reason: String) -> void:
	out["checks"] += 1
	if not ok:
		out["ok"] = false
		if out["errors"].size() < 16:
			out["errors"].append(reason)


static func _fixture(mask: int) -> Dictionary:
	var p := {FLOW: {}, CONFIRMED: {}}
	for n in KEYS.size():
		if (mask & (1 << n)) != 0:
			var key: String = KEYS[n]
			p[CONFIRMED if key == "ai" else FLOW][key] = true
	return p


static func _expected(mask: int) -> Array[String]:
	var ids: Array[String] = []
	for n in CASES.size():
		if (mask & (1 << n)) != 0:
			for id: String in CASES[n]:
				ids.append(id)
	if (mask & 32) != 0:
		ids.append("tl2_bg1")
	return ids


static func run() -> Dictionary:
	var out := {"ok": true, "checks": 0, "errors": []}
	var all_ids := _expected(127)
	_expect(out, Endings.IDS == all_ids, "scene order")
	for mask in 128:
		var p := _fixture(mask)
		var before := var_to_bytes(p)
		var want := _expected(mask)
		var tag := str(mask) + "/"
		_expect(out, Endings.unlocked(p, "personal") == want, tag + "personal")
		var ids: Array[String] = []
		for row: Dictionary in Endings.choices(p, "personal"):
			ids.append(row["id"])
			_expect(out, row["label"] is String and not row["label"].is_empty(), tag + "label")
		_expect(out, ids == want, tag + "choice order")
		_expect(out, Endings.unlocked({}, "cleared") == all_ids, tag + "cleared")
		_expect(out, Endings.unlocked(p, "") == [], tag + "unsettled")
		for id: String in all_ids:
			var expected := id if id in want else ""
			_expect(out, Endings.resolve(id, p, "personal") == expected, tag + id)
			_expect(out, Endings.resolve(id, {}, "cleared") == id, tag + id + "/cleared")
			_expect(out, Endings.resolve(id, p, "") == "", tag + id + "/switch")
			_expect(out, Endings.resolve(id, p, "personal") == expected, tag + id + "/again")
		_expect(out, before == var_to_bytes(p), tag + "write")
	for bad: Variant in [null, true, 1, "1", "true", [], "cleared"]:
		_expect(out, Endings.unlocked(bad, "cleared").is_empty(), "non-profile")
		_expect(out, Endings.unlocked({FLOW: bad, CONFIRMED: bad}, "personal").is_empty(), "non-bank")
		_expect(out, Endings.resolve(bad, {}, "cleared") == "", "invalid scene")
		if not bad is bool:
			_expect(out, Endings.unlocked({FLOW: {"kobato": bad}, CONFIRMED: {"ai": bad}}, "personal").is_empty(), "non-bool")
	for id: String in ["", "auto", "ASU21", "asu21 ", "kobato", "res://art/routes/asu21.png", "miy"]:
		_expect(out, Endings.resolve(id, {}, "cleared") == "", "fallback/" + id)
	var other := {
		FLOW: {"ai": true, "all": true, "miy": true, "kobato": false},
		CONFIRMED: {"all": true, "misaki": true, "asuka": true, "kobato": true},
		"side_ota": {"0": 1, "1": 1, "2": 1, "3": 2, "movie_v25": 1},
		"np_asuka_clear": true, "np_asuka_flag1921": 1, "prelude_source": {"1": 1},
		"h12_seen_films": {"asuka": true, "ai": true}, "h12_heard_music": {"kobato": true},
		"ot_flags": {"1": 1, "2": 1, "3": 1, "4": 1, "755": 1}, "otr_flags": {"712": 1, "713": 1}
	}
	_expect(out, Endings.unlocked(other, "personal").is_empty(), "side stories or films")
	var old := {"otv_misaki_clear": true, "otv_misaki_movie_viewed": true, "otv_read_bank": {}}
	for chapter in range(418, 445):
		old["otv_read_bank"][str(chapter)] = 1
	_expect(out, Endings.unlocked(old, "personal").is_empty(), "unverified old OTV")
	var history := History.new()
	history.returned = false
	_expect(out, Endings.unlocked(Progress.restore_legacy(old, {"history": history}), "personal").is_empty(), "OTV missing return")
	history.returned = true
	_expect(out, Endings.unlocked(Progress.restore_legacy(old, {"history": history}), "personal") == _expected(64), "confirmed old OTV")
	old["otv_read_bank"].erase("418")
	_expect(out, Endings.unlocked(Progress.restore_legacy(old, {"history": history}), "personal").is_empty(), "OTV missing chapter")
	_expect(out, Endings.unlocked(Slots.merge(_fixture(1), _fixture(48)), "personal") == _expected(49), "same-domain merge")
	_expect(out, Endings.unlocked(_fixture(1), "personal") == _expected(1), "new source profile")
	var changing := _fixture(0)
	_expect(out, Endings.resolve("ai_38", changing, "personal") == "", "before return")
	changing[CONFIRMED]["ai"] = true
	_expect(out, Endings.resolve("ai_38", changing, "personal") == "ai_38", "after return")
	changing[CONFIRMED].clear()
	_expect(out, Endings.resolve("ai_38", changing, "personal") == "", "reset")
	return out
