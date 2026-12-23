extends RefCounted
## The two exact opening plain crosses may be completed by their source white
## wrapper before an accelerated reader has spent the 2000ms dwell. No other
## common transition overlap is inferred by this guard.
const SITES := {
	"s02_01a.sob": {"tail":5368,"image":"res://media/5d/5dd36a65c0e5551864f11f1b4736298cb49dd3e0842bb3f9cf992f4e70a17b81.png","raster":[800,600]},
	"s03_01a.sob": {"tail":6564,"image":"res://media/77/772f2febcedbbc971befe0382cbb4d758c6459ee0661371adff8c99730411040.png","raster":[1920,1440]},
}
const PIN := "ot_route_source_pin"


static func mark_opening_transition(stage, args: Dictionary, location: Dictionary) -> void:
	var scene: String = location.get("scene","")
	if location.get("source") != "OT" or not SITES.has(scene) or location.get("step") != "ot-stage:%s:772" % scene:
		return
	if args.get("op") != "present" or args.get("duration_ms") != 2000 or not _normal_gate(args):
		return
	var chapter = stage._chapter01
	if chapter == null or chapter._transition.is_empty() or chapter._transition.has("wipe") \
			or not String(chapter._transition.get("rule","")).is_empty() or chapter._transition.get("duration") != 2.0:
		return
	if not _opening_frame(stage, SITES[scene]):
		return
	chapter._transition[PIN] = _pin(location,772)


static func complete_before_white(stage, args: Dictionary, location: Dictionary) -> bool:
	var scene: String = location.get("scene","")
	if location.get("source") != "OT" or not SITES.has(scene):
		return false
	var spec: Dictionary = SITES[scene]
	if location.get("step") != "ot-stage:%s:%d" % [scene,spec.tail]:
		return false
	if args.get("op") != "shot" or args.get("color") != 16777215 or args.get("duration_ms") != 1200 \
			or args.get("clear") != true or not _normal_gate(args):
		return false
	var chapter = stage._chapter01
	if chapter == null or chapter._transition.get(PIN,{}) != _pin(location,772) \
			or chapter._transition.get("duration") != 2.0 or chapter._transition.has("wipe") \
			or not String(chapter._transition.get("rule","")).is_empty():
		return false
	if stage._ot_visual_scope != {"source":"OT","scene":scene,"visit_id":location.get("visit_id")}:
		return false
	if not _opening_frame(stage,spec):
		return false
	# Source OT3148 +39816→+39136→+105384: H253,H252 commit
	# previous present before H414 fills other page and H251 starts white.
	# This host already installed the logical incoming context under former
	# overlay. Releasing that former overlay commits the same physical page
	# exactly once. Never fabricate a second swap or stop its active haze.
	chapter._end_transition()
	return true


static func _opening_frame(stage,spec: Dictionary) -> bool:
	var chapter = stage._chapter01
	if chapter == null or not stage._sprite_nodes.is_empty() or not chapter._quake_state.is_empty() \
			or not stage._pending_background.is_empty() or not stage._previous_data.is_empty() \
			or not stage._eye_asset.is_empty() or not is_zero_approx(stage._fade.color.a):
		return false
	var front: Dictionary = stage._background_data
	var asset: Dictionary = front.get("asset",{})
	var args: Dictionary = front.get("args",{})
	if asset.get("files",{}).get("main") != spec.image or asset.get("operation") != "file" \
			or not _numbers(asset.get("geometry",{}).get("native_size"),[800,600]) \
			or not _numbers(asset.get("geometry",{}).get("native_origin"),[0,0]) \
			or not _numbers(asset.get("geometry",{}).get("raster_size"),spec.raster) \
			or not _numbers(args.get("canvas"),[800,600]) or not _numbers(args.get("rect"),[0,0,800,600]):
		return false
	var haze: Dictionary = args.get("source_haze",{})
	if not _numbers(haze.get("wave"),[1,0,10]) or haze.get("span") != 400 or haze.get("period_ms") != 3000 \
			or haze.get("rise_ms") != 1000 or haze.get("fall_ms") != 1000 or haze.get("hold_ms") != 0 \
			or haze.get("group") != 1 or haze.get("fill_edge") != 0 or haze.get("priority") != 0 \
			or not _numbers(haze.get("source_effect_option"),[0,6]) or not _normal_gate(haze) \
			or haze.has("fall_start_ms") or not (haze.get("elapsed_ms") is float or haze.get("elapsed_ms") is int) \
			or float(haze["elapsed_ms"]) < 0.0:
		return false
	# G820 script slots have swapped at registration: active fog belongs
	# front, spare black contains no task. Same-family OT opening proof
	# explicitly says white preparation does not cancel front haze.
	return _black_empty(chapter._pending) and _black_empty(chapter._prior)


static func _black_empty(frame: Dictionary) -> bool:
	var bg: Dictionary = frame.get("background",{})
	var a: Dictionary = bg.get("args",{})
	return bg.get("asset",{}).get("solid_color",-1) == 0 and a.size() == 2 \
		and _numbers(a.get("canvas"),[800,600]) and _numbers(a.get("rect"),[0,0,800,600]) \
		and frame.get("layers",{}).is_empty() and frame.get("layouts",{}).is_empty()


static func _pin(location: Dictionary, pc: int) -> Dictionary:
	return {"source":"OT","scene":location.get("scene"),"visit_id":location.get("visit_id"),"pc":pc}


static func _normal_gate(args: Dictionary) -> bool:
	var gate: Variant = args.get("source_gate")
	return gate is Dictionary and gate.size() == 2 and gate.get("flag") == 905 and gate.get("equals") == 0


static func _numbers(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for index in expected.size():
		if not (actual[index] is int or actual[index] is float) or not is_equal_approx(float(actual[index]),float(expected[index])):
			return false
	return true
