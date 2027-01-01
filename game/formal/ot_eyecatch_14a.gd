extends RefCounted
## Exact incoming s04_13b tail and s04_14a original named-call boundary.

const Data := preload("res://fast/data.gd")
const SCENE := "s04_14a.sob"
const PREVIOUS := "s04_13b.sob"
const INCOMING := "OT:s04_13b.sob@SOB_CODE:37324:jump:OT:s04_14a.sob"
const OUTGOING := "OT:s04_14a.sob@SOB_CODE:26700:jump:OT:s04_15a.sob"
const NEXT := "s04_15a.sob"
const STEP := "ot-approx:s04_14a.sob:968"
const PRELUDE := "g08:ot_s04_14a:bg[0]"
const EYE_ID := "ot-native-eye:s04_14a.sob:932"
const SKIP := "ot.14a_scskip"
const SKIP_ID := "ot-scskip:s04_14a.sob:488"
const RECIPE_FILE := "presentation-ot-14a-eye-r01.json"
const RECIPE_BYTES := 4832
const RECIPE_SHA := "6d6908c3f7fd339e12e952f1a45896d990342d60a3ba1a0e61379b78de1d7629"
const ORIGINAL_SHA := "f40ba027177c9cfcbdb08e4af77d2eb851024ccfeaec6ba008f880ad8ae23b19"
const PREVIOUS_TAIL := [[36800,109848], [36840,105816], [37004,106396], [37044,105816], [37108,105064]]


static func recipe_for(root: String) -> Dictionary:
	var packet := Data.bounded(root.path_join(RECIPE_FILE), RECIPE_BYTES, RECIPE_SHA)
	if packet.is_empty():
		return {}
	var doc: Variant = JSON.parse_string(packet.get_string_from_utf8())
	if not doc is Dictionary or doc.get("schema") != "wingless-ot-14a-eye/1":
		return {}
	return doc["recipe"]


static func bind_entry(previous: Dictionary, target: Dictionary, edge: Dictionary, tail: Array,
		epoch: String, previous_visit: String, visit: String) -> Dictionary:
	if (previous != {"source":"OT","scene":PREVIOUS,"step":INCOMING}
			or target != {"source":"OT","scene":SCENE,"step":PRELUDE}
			or edge != {"step":INCOMING,"kind":"jump","edge_id":""}
			or epoch.is_empty() or previous_visit.is_empty() or previous_visit == visit
			or tail.size() < PREVIOUS_TAIL.size()):
		return {}
	var actual := tail.slice(-PREVIOUS_TAIL.size())
	for i: int in PREVIOUS_TAIL.size():
		var record: Dictionary = actual[i]
		var pc: int = PREVIOUS_TAIL[i][0]
		if (record.get("id") != "ot-approx:%s:%d" % [PREVIOUS, pc]
				or record.get("pc") != pc or record.get("callee") != PREVIOUS_TAIL[i][1]
				or record.get("status") != "ot_stage_approx_complete" or record.get("flags", {}).get("905") != 0):
			return {}
	return {"epoch":epoch,"visit_id":visit,"previous_visit_id":previous_visit,"phase":"incoming"}


static func matches_anchor(step: Dictionary) -> bool:
	var origin: Dictionary = step.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	return (step.get("command") == "ot.stage_approx" and step.get("id") == STEP
		and step.get("verified_source_cue") == true and origin.get("system") == "original_source"
		and site.get("coordinate") == "SOB_CODE" and site.get("offset") == 968 and site.get("callee") == 106844)


static func known_flags(flags: Dictionary) -> bool:
	for name: String in ["727","728","786","806","864","892","905","910","914","915"]:
		if not flags.get(name) is int:
			return false
	# Seek replay and original external RET have a different outer owner.
	return flags["892"] == 0 and flags["905"] == 0 and flags["910"] == 0


static func prepare(frame: Dictionary, flags: Dictionary, settings: Dictionary) -> bool:
	flags["862"] = 4
	flags["863"] = 1211
	flags["867"] = 3
	if int(settings.get("h9_0_13", 0)) & flags["727"]:
		frame["initial_g806"] = flags["806"]
		flags["806"] = (int(flags["806"]) + 1) & 0xffffffff
		flags["912:1"] = flags["728"]
		frame["phase"] = "prompt"
		return true
	flags["786"] = 0
	frame["phase"] = "card_pending"
	return false


static func scskip_frame(caller: Dictionary, frame: Dictionary) -> Dictionary:
	return {"epoch":frame.epoch,"visit_id":frame.visit_id,"caller":caller.duplicate(true),
		"callee":{"source":"OT","scene":"scskip.sob"}, "request_pc":488,"yield_pc":512,"resume_pc":516,
		"stack_frame_id":"%s/%s/OT:%s@488" % [frame.epoch,frame.visit_id,SCENE]}


static func scskip_action(child: Dictionary) -> Dictionary:
	return {"id":SKIP_ID,"command":SKIP,"wait":"complete",
		"args":{"pc":488,"child":child,"input_owner":"ScSkip","h699_pc":18880},
		"origin":{"system":"original_source","source_sha256":ORIGINAL_SHA,
			"site":{"coordinate":"SOB_CODE","offset":488}}}


static func matches_prompt(location: Dictionary, action: Dictionary) -> bool:
	var args: Dictionary = action.get("args", {})
	var child: Dictionary = args.get("child", {})
	return (location.get("source") == "OT" and location.get("scene") == SCENE and location.get("step") == SKIP_ID
		and action.get("id") == SKIP_ID and action.get("command") == SKIP and action.get("wait") == "complete"
		and args.get("pc") == 488 and args.get("h699_pc") == 18880
		and child.get("request_pc") == 488 and child.get("yield_pc") == 512 and child.get("resume_pc") == 516
		and child.get("epoch") == location.get("epoch") and child.get("visit_id") == location.get("visit_id")
		and child.get("stack_frame_id") == location.get("operation_id")
		and child.get("caller") == {"source":"OT","scene":SCENE,"step":STEP}
		and child.get("callee") == {"source":"OT","scene":"scskip.sob"})


static func complete_prompt(frame: Dictionary, flags: Dictionary, receipt: Dictionary) -> String:
	var selected: Variant = receipt.get("ui_action")
	if (frame.get("phase") != "prompt" or receipt.get("status") != "complete"
			or receipt.get("input_origin") != "control" or receipt.get("chapter_pc") != 488
			or not selected is int or selected not in [0,1]):
		return "unbound"
	if flags["910"] != 0:
		return "outer_parent_unbound"
	flags["786"] = 0
	flags["864"] = 1
	flags["909"] = 1
	flags["912"] = int(selected == 0)
	if selected == 0:
		var next_seen: bool = flags["728"] != 0
		if not next_seen:
			flags["806"] = frame["initial_g806"]
		frame["phase"] = "skipped_body"
		return "skip"
	flags["806"] = frame["initial_g806"]
	frame["phase"] = "card_pending"
	return "keep"
