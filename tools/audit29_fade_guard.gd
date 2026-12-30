extends SceneTree
## Read the real OT chapter data through the production projection.
## The store also contains 25 non-chapter scripts. No media playback,
## slots, profile writes or story traversal are required.
const Session := preload("res://formal/session.gd")
const Guard := preload("res://formal/ot_legacy_fade_guard.gd")
const ORIGINAL_SE809_SHA := "1f8f8330ca2734c13035f7ad0228ec65016514cf9d7f09a11d545d748f3d0918"
const OTHER_TAILS := {
	"s01_05.sob": ["g08:ot_s01_05:stage[3]", "line-95", "line-103", 5184, "se815",
		"722a0fc805889e2ad5ed1a95af20d98434ff11abe8e09f89ffdf77b1adf2f2c9"],
	"s03_24.sob": ["g08:ot_s03_24:stage[5]", "line-100", "line-108", 5352, "se907",
		"f6d396466b5eb65c7c983a6e59f6d7ef583ddda28b69d45b2457bc40ba1c8ff7"],
	"s04_03d.sob": ["g08:ot_s04_03d:stage[59]", "line-719", "line-721", 31704, "se023",
		"cfd2754aeef21a64656cf04537a5492c66e13c642c535260105e081c2c23a20a"],
}
var session := Session.new()
var pulses := {}
var sounds := {}
var other_tails := {}
var companions := 0
var pass_through := 0
var views := 0
var original := 0


func _initialize() -> void:
	call_deferred("_start")


func _start() -> void:
	quit(0 if run() else 1)


func run() -> bool:
	if DisplayServer.get_name() != "headless" or AudioServer.get_driver_name() != "Dummy" \
			or not Engine.get_write_movie_path().is_empty() or not session._prepare():
		return false
	for scene: String in session._store._scene_files.OT:
		var modes := [false]
		var key := "OT:" + scene
		if session._cues.whole_plan.patches.has(key):
			modes.append(true)
		if session._cues.inherited_plan.patches.has(key):
			modes.append("inherited")
		if session._cues.opening_plan.patches.has(key):
			modes.append("opening")
		for mode: Variant in modes:
			var doc := session._load_target_scene({"source":"OT", "scene":scene}, mode)
			if doc.is_empty() or not _check(scene, doc.steps):
				printerr("FAIL ", scene, " ", mode)
				return false
			views += 1
	print("Checked OT programs ", views, " unique old pulses ", pulses.size(), " early SE809 ", sounds.size(),
		" early SE038 ", companions, " other early effects ", other_tails.size(),
		" original cues held at source ", original, " untouched controls ", pass_through)
	return views == 447 and pulses.size() == 237 and sounds.size() == 290 and companions == 1 \
			and other_tails.size() == 3 and original == 326 and pass_through == 3849


func _check(scene: String, steps: Array) -> bool:
	var row: Array = Guard.PINS.get(scene, [{}, -1, -1])
	var tail: Array = OTHER_TAILS.get(scene, [])
	var effect: String = tail[4] if not tail.is_empty() else "se809"
	var digest: String = tail[5] if not tail.is_empty() else ORIGINAL_SE809_SHA
	if scene == "s03_12a.sob" and not _companion(steps):
		return false
	var due := false
	var last_old := ""
	var previous := ""
	var cue_id := "ot.se:%s:%d" % [scene,row[2]]
	for step: Dictionary in steps:
		if step.kind == "line":
			previous = step.id
		# All original cues go through. The pinned later one must
		# be a verified original command, separated by a dialogue line.
		var command: String = step.get("command", "")
		if command not in ["audio.se_play", "audio.ot_source_se", "stage.fade"]:
			continue
		var loc := {"source":"OT","scene":scene,"step":step.id,"epoch":"fresh","visit_id":"11"}
		var action := step.merged({"epoch":"fresh","visit_id":"11"}, true)
		var matched := Guard.retain(loc, action)
		if command == "audio.ot_source_se":
			if matched:
				return false
			if step.id == cue_id and due:
				if step.get("verified_source_cue") != true or step.get("status") != "selected" \
						or step.origin.site.get("callee") != 130904 or step.args.get("asset_key") != "OT:SE.LPK/%s.ogg" % effect \
						or step.args.get("operation") != "one_shot" or step.args.get("audio_slot") != 8 \
						or step.args.get("reference_media_sha256") != digest \
						or previous != step.get("approx_source_predecessor") or last_old == previous:
					printerr("Wrong original ", step.id)
					return false
				if not tail.is_empty():
					if previous != tail[2] or step.origin.site.get("offset") != tail[3] or other_tails.has(scene):
						return false
					other_tails[scene] = true
				original += 1
				due = false
			continue
		if not matched:
			pass_through += 1
			continue
		if not _negative(loc, action):
			printerr("Excess scope ", action.id)
			return false
		if command == "stage.fade":
			pulses[step.id] = true
		elif step.id == "g08:ot_s03_12a:stage[96]":
			companions += 1
		else:
			if due:
				return false
			last_old = previous
			due = true
			if tail.is_empty():
				sounds[step.id] = true
			elif step.id != tail[0] or last_old != tail[1]:
				return false
			else:
				var swapped := action.duplicate(true)
				swapped.media.product_asset = "legacy_game:story_assets/se__ot_se809.ogg"
				if Guard.retain(loc, swapped):
					return false
	if due:
		printerr("Missing original ", cue_id)
	return not due


func _companion(steps: Array) -> bool:
	var sequence := ["line-632", "g08:ot_s03_12a:stage[96]", "g08:ot_s03_12a:stage[97]",
		"line-634", "ot.source.line:s03_12a.sob:27864", "ot.source.line:s03_12a.sob:27996",
		"ot.source.line:s03_12a.sob:28088", "ot.se:s03_12a.sob:28184", "ot.se:s03_12a.sob:28400",
		"ot.se:s03_12a.sob:28448"]
	var index := 0
	for step: Dictionary in steps:
		if index >= sequence.size() or sequence[index] != step.id:
			continue
		if index in [1,2]:
			var action := step.merged({"epoch":"fresh","visit_id":"11"}, true)
			var loc := {"source":"OT","scene":"s03_12a.sob","step":step.id,"epoch":"fresh","visit_id":"11"}
			if not Guard.retain(loc, action):
				return false
			action = action.duplicate(true)
			action.media.product_asset = "legacy_game:story_assets/se__ot_se%s.ogg" % ("809" if index == 1 else "038")
			if Guard.retain(loc, action):
				return false
		if index >= 7:
			if step.get("command") != "audio.ot_source_se" or step.get("status") != "selected" \
					or step.get("verified_source_cue") != true or step.args.get("audio_slot") != 8:
				return false
			if index == 7 and (step.args.get("asset_key") != "OT:SE.LPK/se038.ogg" \
					or step.args.get("reference_media_sha256") != "4c636a63ec013d4a18fc4faab32c3c6a34b7d3dff84aac3ee608598314397533"):
				return false
			if index == 8 and step.args.get("operation") != "one_shot_stop":
				return false
			if index == 9 and step.args.get("asset_key") != "OT:SE.LPK/se809.ogg":
				return false
		index += 1
	return index == sequence.size()


func _negative(loc: Dictionary, action: Dictionary) -> bool:
	for source: String in ["OTA", "OTR", "OTV", "Prelude", "NP"]:
		if Guard.retain(loc.merged({"source":source}, true), action):
			return false
	for change: Dictionary in [{"epoch":"other"}, {"visit_id":"12"}, {"step":"other"}, {"scene":"other.sob"}]:
		if Guard.retain(loc.merged(change, true), action):
			return false
	var wrong := action.duplicate(true)
	wrong.origin.site = "stage[998]"
	for bad: Dictionary in [wrong, action.merged({"native_dispatched":true}), action.merged({"when":{}}),
			action.merged({"actions":[]}), action.merged({"ot_recall_visit":{}}),
			action.merged({"wait":"complete"},true), action.merged({"priority":"native"},true)]:
		if Guard.retain(loc, bad):
			return false
	wrong = action.duplicate(true)
	if action.command == "stage.fade":
		wrong.args.phase_ms[1] += 1
		if Guard.retain(loc, wrong):
			return false
		wrong = action.duplicate(true)
		wrong.args.mode = "other"
	else:
		wrong.media.product_asset = "legacy_game:story_assets/se__ot_se829.ogg"
		if Guard.retain(loc, wrong):
			return false
		wrong = action.duplicate(true)
		wrong.args.suppress_on_skip = false
	return not Guard.retain(loc, wrong)
