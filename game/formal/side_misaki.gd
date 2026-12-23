extends RefCounted

const DONOR := "S01_14J2"
const BODY := "M01_01"
const FILM := "loose::media/data/ED_misaki.usm"
const FILM_USE := 556880

var _owner: WeakRef
var host: RefCounted:
	get:
		return _owner.get_ref()


func _init(owner: RefCounted) -> void:
	_owner = weakref(owner)


func resolve(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String) -> Dictionary:
	var side: Dictionary = host.side_state(state, "OTV").duplicate(true)
	match step["resolver"]:
		"otv.j2_handoff_or_ot_return":
			var gate: Dictionary = state.get("side", {}).get("misaki_gate", {})
			var score: Variant = gate.get("signed_g791")
			if ref["source"] != "OT" or ref["scene"] != "s01_14j2.sob" or gate.get("epoch") != epoch or gate.get("site") != 144 or gate.get("source_scene") != "s01_14i.sob" or gate.get("target") != "s01_14j2.sob" or not (score is int or score is float) or int(score) >= 4:
				return host.blocked("美咲接缝缺少同次原选择与 J2 入场记录")
			var target: Dictionary = host.candidate(ref, step, "OTV", DONOR)
			if target.is_empty():
				return host.blocked("美咲接缝目标缺失")
			side["handoff"] = {"epoch": epoch, "visit_id": visit, "target": target, "save_Flag0_asu_pts": int(score)}
			return host.action("handoff", "flow.retire_source", {"source": "OT", "destination": "OTV"}, host.with_side_state(state, "OTV", side))
		"otv.j2_donor_tail":
			var ack: Dictionary = side.get("ack", {})
			if ack.get("epoch") != epoch or ack.get("target") != DONOR or ack.get("consumed", false):
				return host.blocked("美咲接收方缺少可消费的原 J2 退役回执")
			side["donor_pending"] = {"epoch": epoch, "visit_id": visit}
			var scene: Dictionary = host.store.load_scene("OTV", DONOR)
			var actions: Array[Dictionary] = []
			for record: Dictionary in scene.get("native_controls", []):
				if step["args"]["required_sites"].has(record.get("order")):
					var cue: Dictionary = record["step"]
					if cue.get("command") != "flow.scene_next" and cue.get("command") != "flow.label":
						actions.append(cue)
			if actions.size() != 9:
				return host.blocked("美咲原接驳演出未完整定位")
			return host.action("service", "flow.donor_tail", {"actions": actions}, host.with_side_state(state, "OTV", side))
		"otv.misaki_next":
			side["misaki_ed"] = 1
			side["achievement_requested"] = 7
			side["movie_pending"] = {"epoch": epoch, "visit_id": visit}
			var seen: bool = state.get("profile", {}).get("otv_misaki_movie_viewed", false)
			var media: Dictionary = host.film_media("otv.misaki.ed", ref, FILM, FILM_USE)
			return host.action("video", "movie.start", {"source": "OTV", "asset_key": FILM, "use_id": FILM_USE,
				"native_dispatched": true, "allow_player_skip": true, "seen": seen, "skip_inputs": ["start_edge"] if seen else [], "completion_site": 147530},
				host.with_side_state(state, "OTV", side), media)
		"otv.misaki_empty_stack_end":
			if not side.get("movie_returned", false):
				return host.blocked("美咲结尾缺少原片尾回场")
			side["read_index"] = 444
			var next: Dictionary = host.with_side_state(state, "OTV", side)
			if not next.has("profile"):
				next["profile"] = {}
			next["profile"]["otv_misaki_clear"] = true
			return host.action("service", "system.persist_profile", {"source": "OTV", "save_mode": 8, "title_mode": 0}, next)
	return host.unhandled()


func finish(ref: Dictionary, step: Dictionary, state: Dictionary, epoch: String, visit: String, receipt: Dictionary) -> Dictionary:
	if not host.receipt_matches(receipt, epoch, visit):
		return host.blocked("美咲控制回执与当前访次不符")
	var side: Dictionary = host.side_state(state, "OTV").duplicate(true)
	match step["resolver"]:
		"otv.j2_handoff_or_ot_return":
			var pending: Dictionary = side.get("handoff", {})
			if pending.get("epoch") != epoch or pending.get("visit_id") != visit or receipt.get("owners_retired") != true:
				return host.blocked("美咲接缝仍在等待 OT 输入、舞台和声音退役")
			side.erase("handoff")
			side["ack"] = {"epoch": epoch, "target": DONOR, "source_generation": visit + ":OTV", "consumed": false}
			side["save_Flag0_asu_pts"] = pending["save_Flag0_asu_pts"]
			return host.go(pending["target"], host.with_side_state(state, "OTV", side))
		"otv.j2_donor_tail":
			if side.get("donor_pending", {}).get("visit_id") != visit or receipt.get("status") != "natural":
				return host.blocked("美咲源内接驳仍在等待 Task950–1050")
			side.erase("donor_pending")
			side["ack"]["consumed"] = true
			return host.go(host.candidate(ref, step, "OTV", BODY), host.with_side_state(state, "OTV", side))
		"otv.misaki_next":
			if side.get("movie_pending", {}).get("visit_id") != visit or receipt.get("status") not in ["natural", "ended", "allowed_cancel", "cancelled"] or receipt.get("asset_key") != FILM or int(receipt.get("use_id", -1)) != FILM_USE or receipt.get("released") != true:
				return host.blocked("美咲片尾尚无有效回场回执")
			var skipped: bool = receipt.get("cancel_input") == "player_skip"
			if not skipped and receipt.get("did_start") != true:
				return host.blocked("美咲片尾尚无实际开始回执")
			if skipped and (not host.player_skip_released(receipt) or receipt.get("completion_site") != 147530
					or receipt.get("post_movie_site") != 147592):
				return host.blocked("美咲片尾跳过后仍在等待原黑场回执")
			side.erase("movie_pending")
			side["movie_returned"] = true
			var next: Dictionary = host.with_side_state(state, "OTV", side)
			if not next.has("profile"):
				next["profile"] = {}
			if not skipped:
				next["profile"]["otv_misaki_movie_viewed"] = true
			return host.go(host.candidate(ref, step, "OTV", "M09_02"), next)
		"otv.misaki_empty_stack_end":
			if receipt.get("status") not in ["persisted", "natural"]:
				return host.blocked("美咲篇系统保存未完成")
			return {"kind": "end", "title": "林田美咲篇", "state": state}
	return host.unhandled()

