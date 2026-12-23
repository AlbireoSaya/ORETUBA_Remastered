extends RefCounted
## Supplemental actor probes. Run under the existing private-desktop guard.
## Deliberately outside res://. Geometry measurements are separate from the
## full-frame endpoint comparisons in the release runner.

const IO := preload("res://motion/asset_io.gd")
const Stage := preload("res://motion/actors/stage.gd")
const DT := 1.0 / 60.0
const IDS := ["asu02", "asu02a", "asu02b", "asu02c", "asu02d", "asu02e", "asu02f",
	"asu02g", "asu02h", "asu02i", "asu02j", "asu02k", "asu02l", "asu02m", "asu02n",
	"ai_01", "ai_01a", "ai_01b"]
const CONTACTS := {
	"asu02a": [[Vector2(418,345),Vector2(445,355)]],
	"asu02b": [[Vector2(762,380),Vector2(585,666)], [Vector2(823,635),Vector2(742,694)]],
	"asu02f": [[Vector2(286,947),Vector2(310,940)], [Vector2(682,862),Vector2(610,850)]],
	"asu02j": [[Vector2(490,365),Vector2(470,360)]],
}
var _stage: Stage
var _rows: Dictionary
var _errors: Array[String] = []
var _report := {}


func _check(ok: bool, note: String) -> void:
	if not ok:
		_errors.append(note)


func _choose(key: String, immediate := false) -> void:
	_stage.select(_rows["portrait:" + key], immediate)


func _timing() -> void:
	_choose("asu02", true)
	_stage.tick(0.0, {"t": 1.1, "mouth": 0.72, "voice": true})
	var a := _stage.snapshot()
	_choose("asu02j")
	_stage.tick(4.0 * DT, {"t": 1.1 + 4.0 * DT, "mouth": 0.45, "voice": true})
	var b := _stage.snapshot()
	_check(b.pose_pending and b.id == a.id and b.breath != a.breath and b.mouth == 0.45, "hold stays live")
	for i in 5:
		_stage.tick(0.0, {"t": b.t, "paused": true, "blink": i == 0, "mouth": 0.45})
	var frozen := _stage.snapshot()
	_check(frozen.pose_wait == b.pose_wait and frozen.blink > 0.9, "frozen hold and manual blink")
	_choose("asu02")
	_stage.tick(0.3, {"t": 1.5})
	_check(not _stage.snapshot().pose_pending and _stage.snapshot().id == a.id, "cancel")
	_choose("asu02b")
	_stage.tick(8.0 * DT, {"t": 1.64})
	_choose("asu02j")
	_stage.tick(6.0 * DT, {"t": 1.74})
	_choose("asu02c")
	_stage.tick(2.0 * DT, {"t": 1.74 + 2.0 * DT})
	var penultimate := _stage.snapshot()
	_check(penultimate.id == a.id and penultimate.target == "portrait:asu02c" \
		and absf(penultimate.pose_wait - DT) < 0.000001, "retarget old pose deadline")
	_stage.tick(DT, {"t": 1.79, "paused": true})
	var shown := _stage.snapshot()
	_check(not shown.pose_pending and shown.id == "portrait:asu02c", "deadline follows last requested pose")
	_choose("asu02a")
	_choose("asu02", true)
	_stage.tick(0.3, {"t": 0.3})
	_check(_stage.snapshot().id == a.id and not _stage.snapshot().pose_pending, "reset")
	_choose("asu02e")
	_stage.tick(0.115, {"t": 0.415})
	var mix := _stage.snapshot()
	_check(absf(mix.expression_mix - 0.5) < 0.000001 and not mix.pose_pending, "230 ms expression")
	_choose("asu02")
	_stage.tick(0.116, {"t": 0.531})
	_check(_stage.snapshot().expression_mix == 1.0 and _stage.snapshot().id == a.id, "expression reverse")
	_stage.tick(0.0, {"t": 1.70, "blink": true, "paused": true})
	_choose("asu02b")
	_stage.tick(4.0 * DT, {"t": 1.70 + 4.0 * DT})
	_stage.tick(0.0, {"t": 0.0})
	var rewound := _stage.snapshot()
	_check(rewound.pose_pending and absf(rewound.pose_wait - 5.0 * DT) < 0.000001, "replay preserves deadline")
	_stage.tick(5.0 * DT, {"t": 5.0 * DT})
	_stage.tick(0.0, {"t": 1.70})
	var replayed := _stage.snapshot()
	_check(replayed.id == "portrait:asu02b" and replayed.blink == 0.0, "manual blink cleared on replay")
	_report.timing = [a,b,frozen,penultimate,shown,mix,rewound,replayed]


func _contacts() -> void:
	_report.contacts = {}
	for key: String in CONTACTS:
		_choose(key, true)
		var spread := 0.0
		var lo := INF
		var hi := -INF
		for n in 28:
			_stage.tick(0.19, {"t": n * 0.19})
			var y := _stage.stage_at(Vector2(451,225)).y
			lo = minf(lo, y)
			hi = maxf(hi, y)
			for pair: Array in CONTACTS[key]:
				var a: Vector2 = pair[0]
				var b: Vector2 = pair[1]
				var current := _stage.stage_at(a).distance_to(_stage.stage_at(b))
				spread = maxf(spread, absf(current - a.distance_to(b) * 0.94))
		_report.contacts[key] = {"head_range_px": hi - lo, "max_distance_error_px": spread, "samples": 28}
		_check(spread < 0.20 and hi - lo > 1.0, key + " contact and breathing")


func _aligned_marks(body: Dictionary) -> PackedVector2Array:
	var pivot := Vector2(body.pivot[0], body.pivot[1])
	var marks := PackedVector2Array()
	for t in [0.9, 2.4, 3.7, 5.5]:
		_stage.tick(0.10, {"t": t, "original": false})
		for mark in [Vector2(451,225), Vector2(489,365), Vector2(392,594), Vector2(96,1025), Vector2(851,1018)]:
			var src: Vector2 = pivot + (mark - Vector2(456,1082)) * (0.94 / float(body.scale))
			marks.append(_stage.stage_at(src))
	return marks


func _registration() -> void:
	_report.registration = {}
	for pair in [["asu02a","asu02d"], ["asu02j","asu02g"], ["asu02","asu02i"], ["asu02f","asu02l"]]:
		_choose(pair[0], true)
		var before := _aligned_marks(_stage._profiles["portrait:" + str(pair[0])].body)
		_stage.tick(0.0, {"t": 2.0, "original": true})
		var original := _stage.stage_at(Vector2(451,225))
		_choose(pair[1])
		_stage.tick(0.115, {"t": 2.115, "original": true})
		var key: String = pair[1]
		var data: Dictionary = _stage._profiles["portrait:" + key].body
		var mapped := _stage.stage_at(Vector2(data.head[0], data.head[1]))
		_stage.tick(0.0, {"t": 2.115, "original": false})
		var state := _stage.snapshot()
		var distance := original.distance_to(mapped)
		var after := _aligned_marks(data)
		var drift := 0.0
		for i in after.size():
			drift = maxf(drift,before[i].distance_to(after[i]))
		_report.registration[key] = {"head_delta_px": distance, "max_motion_delta_px": drift, "state": state}
		_check(drift < 0.50 and distance < 1.0 and not state.pose_pending and absf(state.expression_mix - 0.5) < 0.0001,
			key + " cross-canvas face registration")


func _fallback() -> void:
	var row: Dictionary = _rows["portrait:ai_01"].duplicate()
	var profile: Dictionary = _stage._profiles[row.id]
	_stage._profiles.erase(row.id)
	row.erase("body")
	row.erase("facial")
	_stage.select(row, true)
	var missing := _stage.snapshot()
	_check(missing.ready and missing.mode == "static" and missing.error == "unregistered_body", "static fallback")
	_stage._profiles[row.id] = profile
	row.quality = "static"
	_stage.select(row, true)
	var still := _stage.snapshot()
	_check(still.ready and still.mode == "static" and still.error == "static_profile", "explicit static profile")
	var linked: Dictionary = profile.duplicate()
	linked.id = "portrait:probe_parts"
	linked.parts = [{"id":row.id,"file":row.file,"eligible":true,"offset":[0,0],"face_source":true}]
	linked.erase("file")
	_stage.select(linked, true)
	var valid := _stage.snapshot()
	_check(valid.ready and valid.mode == "dynamic" and valid.face.eyes > 0, "component canvas")
	_choose("asu02b")
	row.id = "portrait:probe_missing"
	row.file = ""
	_stage.select(row)
	_stage.tick(0.5, {"t": 0.5})
	var failed := _stage.snapshot()
	_check(not failed.ready and failed.id == valid.id and not failed.pose_pending, "failed replacement")
	_report.fallback = [missing,still,valid,failed]


func _same_block(actual: Image, expected: Image, rect: Rect2i) -> bool:
	return not rect.has_area() or actual.get_region(rect).get_data() == expected.get_region(rect).get_data()


func _component_bytes(row: Dictionary) -> bool:
	var state := _stage.snapshot()
	if not state.ready or state.id != row.id or state.recipe_id != row.recipe_id:
		return false
	# Inspect the actual uploaded pixels before mouth animation and body
	# projection. Compare the source patch, then all four untouched bands.
	var layer: Sprite2D = _stage._slots[0]._shown._sprite
	var actual: Image = layer.texture.get_image()
	var base: Image = IO.image(row.parts[0])
	var patch: Image = IO.image(row.parts[1])
	if not actual or not base or not patch:
		return false
	for image: Image in [actual, base, patch]:
		if image.get_format() != Image.FORMAT_RGBA8:
			image.convert(Image.FORMAT_RGBA8)
	var pt: Array = row.parts[1].offset
	var rect := Rect2i(Vector2i(pt[0],pt[1]),patch.get_size())
	var end := rect.end
	var size := base.get_size()
	return actual.get_size() == size and actual.get_region(rect).get_data() == patch.get_data() \
		and _same_block(actual,base,Rect2i(0,0,size.x,rect.position.y)) \
		and _same_block(actual,base,Rect2i(0,end.y,size.x,size.y - end.y)) \
		and _same_block(actual,base,Rect2i(0,rect.position.y,rect.position.x,rect.size.y)) \
		and _same_block(actual,base,Rect2i(end.x,rect.position.y,size.x - end.x,rect.size.y))


func _components() -> void:
	var count := 0
	var samples := {}
	for row: Dictionary in _rows.values():
		if not str(row.id).begins_with("portrait:") or not row.get("eligible",false) or not row.has("recipe_id"):
			continue
		if row.get("parts",[]).size() != 2 or row.parts[0].get("op") != "base":
			continue
		count += 1
		var key := "%s/%s" % [row.get("character_id",""), str(row.size)]
		if samples.has(key):
			continue
		_stage.select(row, true)
		await RenderingServer.frame_post_draw
		var ok := _component_bytes(row)
		_check(ok, "RGBA replacement " + str(row.id))
		samples[key] = {"id":row.id,"recipe_id":row.recipe_id,"all_bytes":ok}
	_report.components = {"available":count,"samples":samples}


func _multi() -> void:
	_stage.select_slot(0, _rows["portrait:asu02j"], Vector2(400,1081), true)
	_stage.select_slot(1, _rows["portrait:ai_01"], Vector2(1010,1081), true)
	_stage.select_slot(2, _rows["portrait:asu02f"], Vector2(720,1081), true)
	var state := {"t":0.0, "mouth":0.18, "slots":{1:{"mouth":0.72}}}
	for i in 4:
		_stage.tick(DT, state)
		await RenderingServer.frame_post_draw
	var frames := 36
	var cost := 0
	var t0 := Time.get_ticks_usec()
	for i in frames:
		state.t = i * DT
		var start := Time.get_ticks_usec()
		_stage.tick(DT, state)
		cost += Time.get_ticks_usec() - start
		await RenderingServer.frame_post_draw
	var total := Time.get_ticks_usec() - t0
	var a := _stage.snapshot()
	var b := _stage.snapshot(1)
	var c := _stage.snapshot(2)
	_check(a.slot_count == 3 and a.breath != b.breath and a.breath != c.breath, "independent breathing")
	_check(a.mouth == 0.18 and b.mouth == 0.72 and c.mouth == 0.0, "independent speech")
	_check(_stage.stage_at(Vector2(456,1082)).distance_to(Vector2(400,1081)) < 1.0 \
		and _stage.stage_at(Vector2(392,1154),1).distance_to(Vector2(1010,1081)) < 1.0, "per-actor pivot")
	_stage.clear_slot(1)
	_stage.clear_slot(2)
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	_check(_stage.snapshot().slot_count == 1 and not _stage.snapshot(1).ready and _stage.get_child_count() == 1,
		"actor release")
	_report.multi = {"actors":[a,b,c], "frames":frames,
		"mean_tick_ms":cost / (1000.0 * frames), "mean_interval_ms":total / (1000.0 * frames)}


func exercise(host: SceneTree, rows: Dictionary) -> Dictionary:
	_rows = rows
	for key: String in IDS:
		_check(rows.has("portrait:" + key), "missing " + key)
	if _errors.is_empty():
		_stage = Stage.new()
		host.root.add_child(_stage)
		_timing()
		await RenderingServer.frame_post_draw
		_contacts()
		await RenderingServer.frame_post_draw
		_registration()
		await RenderingServer.frame_post_draw
		_fallback()
		await RenderingServer.frame_post_draw
		await _components()
		await _multi()
		_stage.queue_free()
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		_check(not is_instance_valid(_stage), "stage release")
	_report.errors = _errors
	_report.ok = _errors.is_empty()
	return _report
