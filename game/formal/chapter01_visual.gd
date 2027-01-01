extends RefCounted
const PortraitHooks := preload("res://motion/actors/hooks.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")

const Haze = preload("res://formal/chapter01_haze.gd")
const HAZE_CONTEXT := "source_haze_context"
const EF05A := "OT:PIC.LPK/ef05a.elg"

const CANVAS := Vector2(800, 600)
const TRANSITION := "chapter01:transition"
const FLASH := "chapter01:flash"
const QUAKE := "chapter01:quake"
const ACTION := "ot.chapter01_visual"
const BINDINGS := "presentation-visual-chapter01-media-v2.json"
const NOISE_KEY := "OT:SYS.LPK/noise.elg"
const NOISE_REFERENCE_PATH := "res://media/98/98efccef104a3076203305ed9541c7f7163f3d5a3557f33085a01685ec7318ea.png"
const NOISE_PROJECTION := "source_amount_exact_procedural_grain_approximate"
const RULE_CODE := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D buffer : hint_screen_texture, repeat_disable, filter_nearest;
uniform sampler2D mask : filter_linear;
uniform vec4 frame_rect;
uniform float phase;
void fragment() {
	vec4 old = textureLod(buffer, SCREEN_UV, 0.0);
	if (old.a > 0.0001) { old.rgb /= old.a; }
	vec2 local = (SCREEN_UV - frame_rect.xy) / frame_rect.zw;
	float threshold = texture(mask, local).r;
	COLOR *= old;
	COLOR.a *= 1.0 - smoothstep(threshold - 0.015, threshold + 0.015, phase);
}
"""
const WIPE_CODE := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D buffer : hint_screen_texture, repeat_disable, filter_nearest;
uniform sampler2D incoming : repeat_disable, filter_linear;
uniform vec4 frame_rect;
uniform float phase;
uniform bool from_center;

vec4 former_at(vec2 point) {
	vec4 sample_color = textureLod(buffer, point, 0.0);
	if (sample_color.a > 0.0001) {
		sample_color.rgb /= sample_color.a;
	}
	return sample_color;
}

void fragment() {
	vec2 local = (SCREEN_UV - frame_rect.xy) / frame_rect.zw;
	vec4 composite = vec4(0.0);
	if (all(greaterThanEqual(local, vec2(0.0))) && all(lessThan(local, vec2(1.0)))) {
		// OT trans86 evaluates an 8-bit clock on the 800×600 source canvas.
		float tick = floor(clamp(phase, 0.0, 1.0) * 256.0);
		float amount = from_center ? 256.0 - tick : tick;
		float band = floor(300.0 * amount / 256.0) / 600.0;
		bool upper = local.y < band;
		if (upper || local.y >= 1.0 - band) {
			float shift = (0.5 - band) * (upper ? 1.0 : -1.0);
			if (from_center) {
				composite = former_at(SCREEN_UV + vec2(0.0, shift * frame_rect.w));
			} else {
				composite = texture(incoming, local + vec2(0.0, shift));
			}
		} else if (!from_center) {
			composite = former_at(SCREEN_UV);
		}
	}
	COLOR *= composite;
}
"""
const NOISE_CODE := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D stock : repeat_enable, filter_nearest;
uniform vec2 native_size;
uniform float weight;
void fragment() {
	float frame = floor(TIME * 30.0);
	vec2 shift = vec2(mod(frame * 73.0, 256.0), mod(frame * 107.0, 256.0));
	vec2 ratio = vec2(800.0, 600.0) / native_size;
	vec3 grain = texture(stock, UV * ratio + shift / native_size).rgb - vec3(0.5);
	COLOR.rgb = clamp(COLOR.rgb + grain * weight, 0.0, 1.0);
}
"""

# The original NOISE.ELG pixels are not in the provided kit. Use this
# distinct, visibly labelled fallback for the five reviewed chapter01
# intensities only when the historical stock file is absent. Source weight
# and spare-page lifetime remain exact; procedural grain, frame phase and
# native sampler are approximate and do not replace an available texture.
const NOISE_PROCEDURAL_CODE := """
shader_type canvas_item;
render_mode unshaded;
uniform vec2 native_size = vec2(800.0, 600.0);
uniform float weight;
float grain_hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
void fragment() {
    float frame = floor(TIME * 30.0);
    vec2 shift = vec2(mod(frame * 73.0, 256.0), mod(frame * 107.0, 256.0));
    vec2 p = mod(floor(UV * native_size) + shift, native_size);
    float grain = grain_hash(p) - 0.5;
    COLOR.rgb = clamp(COLOR.rgb + vec3(grain) * weight, 0.0, 1.0);
}
"""

# Source task uses row-dependent offsets in the original 800x600 DrawContext.
# Exact native table/retained-edge framebuffer are not bundled for OT; the GPU
# sampler below is an explicitly bounded, cosine-table approximation.
const HAZE_CODE := """
shader_type canvas_item;
render_mode unshaded;
uniform float elapsed_ms;
uniform float period_ms;
uniform float span;
uniform float magnitude;
uniform float strength;
varying vec4 vertex_tint;
void vertex() {
    vertex_tint = COLOR;
}
void fragment() {
    vec2 canvas = vec2(800.0, 600.0);
    float phase_index = floor(mod(elapsed_ms, max(period_ms, 1.0)) * span / max(period_ms, 1.0));
    float row_index = mod(floor(UV.y * canvas.y) + phase_index, span);
    float shift = trunc(cos(6.28318530718 * row_index / span) * magnitude * strength);
    vec2 target = UV + vec2(shift) / canvas;
    // Source fill_edge=0 keeps the previously rendered destination pixel.
    // A single-pass shader has no retained previous target; use original
    // unshifted texel at the boundary as a documented conservative fallback.
    if (any(lessThan(target, vec2(0.0))) || any(greaterThanEqual(target, vec2(1.0)))) {
        target = UV;
    }
    COLOR = texture(TEXTURE, target) * vertex_tint;
}
"""

const HAZE_STATE := "source_haze"

var _stage: Control
var _pending: Dictionary = {}
var _prior: Dictionary = {}
var _layouts: Dictionary = {}
var _former_group: CanvasGroup
var _former_nodes: Array[TextureRect] = []
var _former_rects: Array[Dictionary] = []
var _flash: ColorRect
var _shake_offset := Vector2.ZERO
var _shake_layer_offset := Vector2.ZERO
var _quake_state: Dictionary = {}
var _transition: Dictionary = {}
var _phase := 0.0
var _wipe_shader: Shader
var _bindings: Dictionary = {}
var _root := ""
var _solid_cache: Dictionary = {}
var _opening_script_slots: Array[int] = []
var _opening_draw_slots: Array[int] = []
var _opening_fog_slots: Array[int] = []
var _opening_hazes: Dictionary
var _opening_retiring: Array[int] = []
var _opening_cross_pc := 0
var _opening_last_pc := 0


func _init(stage: Control) -> void:
	_stage = stage
	_former_group = CanvasGroup.new()
	_former_group.name = "OriginalFormerStage"
	_stage.add_child(_former_group)
	_stage.move_child(_former_group, _stage._layers.get_index() + 1)
	_flash = ColorRect.new()
	_flash.name = "OriginalFlash"
	_flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_flash.color = Color.TRANSPARENT
	_stage.add_child(_flash)
	_stage.move_child(_flash, _former_group.get_index() + 1)
	layout()


func apply(args: Dictionary, catalog, bindings: Dictionary = {}, strict := false, picture_scope: Dictionary = {}) -> Dictionary:
	if args.has("chapter_pc"):
		return await _apply_opening(args, catalog)
	if strict:
		var blocker := _common_blocker(args)
		if not blocker.is_empty():
			return _failed(blocker)
	var duration := float(args.get("duration_ms", 0.0)) / 1000.0
	match args.get("op", ""):
		"copy":
			_pending = _capture()
		"noise", "noise_end_back":
			_ensure_pending()
			var background: Dictionary = _pending["background"]
			if background.is_empty():
				return _failed("original_noise_background_missing")
			if args["op"] == "noise":
				# Source +72460 stops the old selected task (H208 @72676)
				# before testing H9(0,6) @72728. Disabled means no new noise.
				if args.get("effects_enabled",true)==false:
					background["args"].erase("source_noise")
					return {"ok":true,"status":"original_visual_applied","source_noise_option_skipped":true,"source_effect_option":[0,6]}
				var texture := _asset(NOISE_KEY, catalog)
				if texture.is_empty() or _texture(texture, catalog) == null:
					# No fallback for a bound-but-undecodable file, unknown
					# source word, or another strict stage contract.
					var amount: Variant = args.get("amount")
					if strict or not (amount is int or (amount is float and is_finite(amount) and floor(amount)==amount)) or int(amount) not in [128,96,64,32,16] or not _missing_noise_reference(texture,catalog):
						return _failed("original_noise_not_bound")
					background["args"]["source_noise"] = {"amount": int(amount), "projection": NOISE_PROJECTION, "native_size": [800,600]}
					return {"ok":true,"status":"original_visual_applied","fidelity":NOISE_PROJECTION,"source_amount":int(amount),"stock_texture_available":false}
				background["args"]["source_noise"] = {"amount": int(args["amount"]), "asset": texture}
			else:
				background["args"].erase("source_noise")
		"haze_begin":
			if strict:
				if not _common_haze_begin(args, catalog):
					return _failed("ot_stage_haze_owner_unresolved")
				return {"ok": true, "status": "original_visual_applied"}
			# @628 has its own formal background.prepare step. Mirror the same
			# verified media binding into the chapter spare page; do not re-present.
			var bg := _background(args, catalog, {}, false, picture_scope)
			if bg.is_empty():
				return _failed("original_haze_background_not_bound")
			var wave: Array = args.get("wave", [])
			if int(args.get("group", -1)) != 1:
				return _failed("original_haze_page_unsupported")
			if wave.size() != 3 or float(wave[0]) != 1.0 or float(wave[1]) != 0.0 or float(wave[2]) != 10.0 \
					or float(args.get("span", 0)) <= 0.0 or float(args.get("period_ms", 0)) <= 0.0:
				return _failed("original_haze_recipe_invalid")
			_end_transition()
			_ensure_pending()
			_pending["background"] = bg
			if args.get("clear", false):
				_pending["layers"] = {}
				_pending["layouts"] = {}
			# A legacy generic spare may have been prepared by the baseline @628.
			# It is the same source page and is consumed by this chapter path.
			if _stage._pending_background.get("args", {}).get("source_group") == args.get("group"):
				_stage._pending_background = {}
			# Effects are enabled on the supplied host; an explicitly false
			# optional host value still prepares the same image but no task.
			if args.get("effects_enabled", true):
				var state := args.duplicate(true)
				state["elapsed_ms"] = 0.0
				bg["args"][HAZE_STATE] = state
		"haze_end":
			if strict:
				_common_haze_finish(int(args["group"]), false, catalog)
				return {"ok": true, "status": "original_visual_applied"}
			# Native @5940 requests gradual decline on the spare page after white cross.
			_begin_haze_fall(_pending.get("background", {}))
			_begin_haze_fall(_prior.get("background", {}))
		"haze_stop":
			if strict:
				_common_haze_finish(int(args["group"]), true, catalog)
				return {"ok": true, "status": "original_visual_applied"}
			# Native @5972 immediately destroys the owned spare task/derived surface.
			_pending.get("background", {}).get("args", {}).erase(HAZE_STATE)
			_prior.get("background", {}).get("args", {}).erase(HAZE_STATE)
		"prepare", "shot":
			var bg := _background(args, catalog, bindings, strict, picture_scope)
			if bg.is_empty():
				return _failed("original_background_not_bound")
			_end_transition()
			_ensure_pending()
			_pending["background"] = bg
			if args.get("clear", false):
				_pending["layers"] = {}
				_pending["layouts"] = {}
			if args["op"] == "shot" and not _present(args, duration, catalog, bindings, strict, picture_scope):
				return _failed("original_shot_not_bound")
		"present":
			if not _present(args, duration, catalog, bindings, strict, picture_scope):
				return _failed("original_transition_not_bound")
		"clear_back":
			_ensure_pending()
			_pending["layers"] = {}
			_pending["layouts"] = {}
		"clear":
			_pending = _capture()
			_pending["layers"] = {}
			_pending["layouts"] = {}
			if not _present(args, duration, catalog, bindings, strict, picture_scope):
				return _failed("original_clear_not_bound")
		"actor":
			var direct: bool = args.get("direct", false)
			if args.get("present", false) or direct:
				_pending = _capture()
			_ensure_pending()
			if not _actor(args, catalog, bindings, strict, picture_scope):
				return _failed("original_actor_not_bound")
			if (args.get("present", false) or direct) and not _present(args, duration, catalog, bindings, strict, picture_scope):
				return _failed("original_actor_transition_not_bound")
		"move":
			if not _move(args, duration):
				return _failed("original_moving_slot_missing")
		"wait":
			await _stage._wait_tween(TRANSITION)
			if args.get("include_quake", true):
				await _stage._wait_tween(QUAKE)
		"wait_actor":
			await _stage._wait_tween(str(int(args["slot"])))
		"flash":
			var color := _color(args["color"])
			_end_transition()
			_flash.color = Color(color, 0.0)
			var units := floori(duration * 1000.0 / 6.0 + 0.000001)
			var pulse: Tween = _stage.chapter01_tween(FLASH)
			pulse.tween_property(_flash, "color:a", 1.0, float(units) * 0.004)
			pulse.tween_property(_flash, "color:a", 0.0, float(units) * 0.002)
			await _stage._wait_tween(FLASH)
		"quake":
			_quake(args, duration)
		"quake_end":
			_stop_quake()
		_:
			return _failed("original_visual_operation_unknown")
	return {"ok": true, "status": "original_visual_applied"}


func _apply_opening(args: Dictionary, catalog) -> Dictionary:
	var pc := int(args["chapter_pc"])
	if _opening_script_slots.is_empty():
		_opening_script_slots = [0, 1]
		_opening_draw_slots = [0, 1]
		_opening_fog_slots = [-1, -1]
	match pc:
		536, 5828:
			var rgb := 0 if pc == 536 else 0xffffff
			var milliseconds := 800 if pc == 536 else 1200
			if args.get("op") != "shot" or int(args.get("color", -1)) != rgb:
				return _failed("original_opening_solid_unbound")
			if not _opening_duration(args, milliseconds):
				return _failed("original_opening_cross_duration_unbound")
			_end_transition()
			_ensure_pending()
			_pending["background"] = _background({"color": rgb}, catalog)
			_pending["background"]["args"][HAZE_CONTEXT] = _opening_script_slots[1]
			if args.get("clear", true):
				_pending["layers"] = {}
				_pending["layouts"] = {}
			if not _opening_present(pc, args, catalog):
				return _failed("original_opening_solid_not_presented")
		576, 5868:
			if args.get("op") != "wait":
				return _failed("original_opening_wait_unbound")
			# The original helper yields before its first activity query.
			await _stage.get_tree().process_frame
			await _stage._wait_tween(TRANSITION)
			_opening_last_pc = pc
			return {"ok": true, "status": "complete", "site": pc}
		628:
			if args.get("op") != "prepare" or int(args.get("group", -1)) != 1 or args.get("asset_key") != EF05A:
				return _failed("original_ef05a_use_unbound")
			var row: Dictionary = catalog.find({"source": "OT", "scene": "s01_01a.sob",
				"step": "ot:s01_01a.sob:628"}, {"asset_key": EF05A, "use_id": 4966, "site": 628}, "image", true)
			var asset: Dictionary = catalog.descriptor(row)
			var geom: Dictionary = asset["geometry"]
			var native_fields: Dictionary = geom.get("native_bindings", {})
			if not geom.has("native_origin") and native_fields.get("elg_offset_x") == 0 and native_fields.get("elg_offset_y") == 0:
				geom = geom.merged({"native_origin": [0, 0]}, true)
				asset["geometry"] = geom
			if (_stage._vector(geom.get("native_origin"), Vector2.INF) != Vector2.ZERO
					or _stage._vector(geom.get("native_size"), Vector2.ZERO) != CANVAS):
				return _failed("original_ef05a_geometry_unbound")
			if row.get("status") != "staged" or _texture(asset, catalog) == null:
				return _failed("original_ef05a_media_unbound")
			_ensure_pending()
			_pending["background"] = {"asset": asset, "args": {"canvas": [800, 600],
				"rect": [0, 0, 800, 600], HAZE_CONTEXT: _opening_script_slots[1]}}
		724:
			if args.get("op") != "fog_attach" or not args.get("enabled") is bool:
				return _failed("original_h214_effect_gate_unbound")
			_close_opening_slot(1)
			if args["enabled"]:
				var ctx: int = _opening_script_slots[1]
				var bg: Dictionary = _pending.get("background", {})
				var geom: Dictionary = bg.get("asset", {}).get("geometry", {})
				if (bg.get("args", {}).get(HAZE_CONTEXT, -1) != ctx
						or _stage._vector(geom.get("native_size"), Vector2.ZERO) != CANVAS):
					return _failed("original_h214_source_context_unbound")
				# The original H207 success path drops the front script reference;
				# its physical DrawContext remains independent of the script slot.
				_opening_fog_slots[0] = -1
				_opening_hazes[ctx] = Haze.new()
				_opening_fog_slots[1] = ctx
		772:
			if args.get("op") != "present" or not _opening_duration(args, 2000):
				return _failed("original_opening_cross_duration_unbound")
			if _pending.get("background", {}).get("args", {}).get(HAZE_CONTEXT, -1) != _opening_script_slots[1]:
				return _failed("original_ef05a_pending_context_unbound")
			if not _opening_present(pc, args, catalog):
				return _failed("original_ef05a_not_presented")
		5940, 5972:
			if args.get("op") != "fog_release":
				return _failed("original_haze_release_unbound")
			match args.get("operation"):
				"lower":
					if pc != 5940:
						return _failed("original_h215_site_unbound")
					var haze: Haze = _opening_hazes.get(_opening_fog_slots[1])
					if haze != null:
						haze.begin_fall()
				"clear":
					_close_opening_slot(1)
				"none":
					pass
				_:
					return _failed("original_haze_release_unbound")
		_:
			return _failed("original_opening_visual_site_unknown")
	_opening_last_pc = pc
	return {"ok": true, "status": "original_visual_applied", "site": pc}


func _opening_duration(args: Dictionary, nominal: int) -> bool:
	var duration: Variant = args.get("duration_ms", -1)
	return duration == 0 if args.get("immediate", false) else duration == nominal


func _opening_present(pc: int, args: Dictionary, catalog) -> bool:
	var duration := float(args["duration_ms"]) / 1000.0
	if not _present({"native_alpha_steps": true}, duration, catalog):
		return false
	# G820 script references change on submission. The rendered DrawContexts
	# keep their old physical destination until the transition's last frame.
	_opening_script_slots.reverse()
	_opening_fog_slots.reverse()
	if duration > 0.0:
		_opening_cross_pc = pc
	else:
		_opening_draw_slots = _opening_script_slots.duplicate()
	return true


func _close_opening_slot(slot: int) -> void:
	var ctx := _opening_fog_slots[slot]
	if _opening_hazes.has(ctx):
		_retire_opening_haze(ctx)
	_opening_fog_slots[slot] = -1


func _retire_opening_haze(ctx: int) -> void:
	var haze: Haze = _opening_hazes[ctx]
	haze.close()
	_opening_hazes.erase(ctx)
	_opening_retiring.append(ctx)


func advance_opening_haze(delta: float) -> void:
	# H208 invalidates the derived surface immediately. On the next
	# manager update, its cleared membership is retired.
	_opening_retiring.clear()
	for ctx: int in _opening_hazes.keys():
		var haze: Haze = _opening_hazes[ctx]
		if not haze.advance(delta * 1000.0):
			_retire_opening_haze(ctx)


func _forget_haze_binding(node: TextureRect) -> void:
	for haze: Haze in _opening_hazes.values():
		haze.forget(node)


# Phase-2 scenes own a reviewed, bounded stage sequence. Do not cut short
# an unresolved predecessor transition/motion merely because its next opcode
# is recognizable: this would silently replace native task ordering.
func _common_blocker(args: Dictionary) -> String:
	var op: String = args.get("op", "")
	if op in ["wait", "wait_actor", "quake_end"]:
		return ""
	if not _transition.is_empty():
		return "ot_stage_common_overlap_transition_unproved"
	if op in ["copy", "prepare", "shot", "present", "clear", "clear_back", "actor"]:
		for slot: String in _stage._sprite_nodes:
			var motion: Dictionary = _stage._remaining_motion(slot)
			if not motion.is_empty():
				return "ot_stage_common_overlap_actor_unproved"
		if not _quake_state.is_empty():
			return "ot_stage_common_overlap_quake_unproved"
	if (op in ["copy", "clear"] or (op == "actor" and (args.get("direct", false) or args.get("present", false)))) \
			and _stage._background_data.get("args", {}).has(HAZE_STATE):
		return "ot_stage_common_haze_copy_unproved"
	if op in ["shot", "present", "clear", "flash"] and (args.has("rule") or args.has("wipe")):
		return "ot_stage_common_special_transition_unproved"
	return ""


func new_common_scope() -> bool:
	if not _common_blocker({"op": "copy"}).is_empty():
		return false
	# Reconstruct only layouts with exact native geometry. A preceding
	# legacy stage may have moved a different sprite or used a scaled canvas;
	# never infer its actor center from stale chapter position metadata.
	_layouts = {}
	for slot: String in _stage._sprite_data:
		var layer: Dictionary = _stage._sprite_data[slot]
		var geometry: Dictionary = layer.get("asset", {}).get("geometry", {})
		var rect: Array = layer.get("rect", [])
		var canvas: Array = layer.get("canvas", [])
		var origin: Array = geometry.get("native_origin", [])
		var native_size: Array = geometry.get("native_size", [])
		if rect.size() != 4 or canvas.size() != 2 or origin.size() != 2 or native_size.size() != 2:
			continue
		if float(canvas[0]) != 800.0 or float(canvas[1]) != 600.0 \
				or float(rect[2]) != float(native_size[0]) or float(rect[3]) != float(native_size[1]):
			continue
		_layouts[slot] = [float(rect[0]) - float(origin[0]) + 400.0, float(rect[1]) - float(origin[1])]
	_pending = _capture()
	# A stale generic prepare from a non-owned legacy context must not be
	# interpreted as the new scene's original spare page.
	_stage._pending_background = {}
	return true


func _frame_ready(frame: Dictionary, catalog) -> bool:
	var bg: Dictionary = frame.get("background", {})
	if not bg.is_empty() and _texture(bg.get("asset", {}), catalog) == null:
		return false
	for layer: Dictionary in frame.get("layers", {}).values():
		if _texture(layer.get("asset", {}), catalog) == null:
			return false
	return true


func _common_haze_begin(args: Dictionary, catalog) -> bool:
	var group := int(args.get("group", -1))
	if group not in [0, 1]:
		return false
	var entry: Dictionary
	if group == 0:
		entry = _stage._background_data
	else:
		# Unlike the opening workaround, the general path must have an
		# already-prepared spare and may not replace its source picture.
		entry = _pending.get("background", {})
	if entry.is_empty() or entry.get("asset", {}).has("solid_color"):
		return false
	var bg_args: Dictionary = entry.get("args", {})
	if bg_args.is_empty() or bg_args.has("source_noise"):
		return false
	var wave: Array = args.get("wave", [])
	if wave.size() != 3 or float(wave[0]) != 1.0 or float(wave[1]) != 0.0 or float(wave[2]) != 10.0 \
			or float(args.get("span", 0)) <= 0.0 or float(args.get("period_ms", 0)) <= 0.0 or args.get("hold_ms") != 0:
		return false
	var state := args.duplicate(true)
	state["elapsed_ms"] = 0.0
	state["auto_release"] = true
	# Source switch H9(0,6) is preserved as evidence by compiler, not yet
	# wired to a user setting in the provided consumer. Enabled path only.
	bg_args[HAZE_STATE] = state
	if group == 0:
		paint_noise(_stage._background, bg_args, catalog)
	return true


func _common_haze_finish(group: int, immediate: bool, catalog) -> void:
	var entry: Dictionary = _stage._background_data if group == 0 else _pending.get("background", {})
	if immediate:
		entry.get("args", {}).erase(HAZE_STATE)
		if group == 0 and not entry.is_empty():
			paint_noise(_stage._background, entry.get("args", {}), catalog)
	else:
		_begin_haze_fall(entry)


func _background(args: Dictionary, catalog, bindings: Dictionary = {}, strict := false, picture_scope: Dictionary = {}) -> Dictionary:
	if args.has("color"):
		return {"asset": {"solid_color": args["color"]}, "args": {"canvas": [800, 600], "rect": [0, 0, 800, 600]}}
	var key := String(args.get("asset_key", ""))
	var descriptor: Dictionary = bindings.get(key, {}) if strict else Pictures.chapter_asset(catalog, _asset(key, catalog), key, picture_scope)
	if descriptor.is_empty() or _texture(descriptor, catalog) == null:
		return {}
	var geom: Dictionary = descriptor["geometry"]
	var raster: Array = geom["native_size"]
	var origin: Array = geom.get("native_origin", [0, 0])
	return {"asset": descriptor, "args": {"canvas": [800, 600], "rect": [origin[0], origin[1], raster[0], raster[1]]}}


func _actor(args: Dictionary, catalog, bindings: Dictionary = {}, strict := false, picture_scope: Dictionary = {}) -> bool:
	var slot := str(int(args["slot"]))
	var name := String(args.get("asset_key", ""))
	if name.is_empty():
		_pending["layouts"].erase(slot)
		_pending["layers"].erase(slot)
		return true
	var asset: Dictionary = bindings.get(name, {}) if strict else Pictures.chapter_asset(catalog, _asset(name, catalog), name, picture_scope, Pictures.DISPLAY_ACTOR)
	if asset.is_empty() or _texture(asset, catalog) == null:
		return false
	var layout: Array = _pending["layouts"].get(slot, [400, 0])
	if args.has("x"):
		layout = [args["x"], 0]
	var geometry: Dictionary = asset["geometry"]
	var origin: Array = geometry["native_origin"]
	var size: Array = geometry["native_size"]
	if args.has("position"):
		layout = [_layout_x(args["position"], geometry), 0]
	_pending["layouts"][slot] = layout
	_pending["layers"][slot] = {"asset": asset, "canvas": [800, 600], "z": 20 - int(slot),
		"rect": [layout[0] + origin[0] - 400, layout[1] + origin[1], size[0], size[1]],
		"opacity": 1.0, "clip_to_canvas": true}
	return true


func _move(args: Dictionary, duration: float) -> bool:
	var slot := str(int(args["slot"]))
	var entry: Dictionary = _stage._sprite_data.get(slot, {})
	if not _layouts.has(slot) or entry.is_empty() or not entry["asset"].has("geometry"):
		return false
	var geometry: Dictionary = entry["asset"]["geometry"]
	var origin: Array = geometry["native_origin"]
	var x: float = _layout_x(args["position"], geometry) if args.has("position") else float(args["x"])
	_layouts[slot] = [x, 0]
	_stage._move_sprite(slot, {"position": [x + origin[0] - 400, origin[1]],
		"canvas": [800, 600], "duration_ms": duration * 1000.0}, true)
	return true


func _layout_x(position: String, geometry: Dictionary) -> float:
	var origin: float = geometry["native_origin"][0]
	match position:
		"from_left":
			return 400.0 - origin - geometry["native_size"][0]
		"from_right":
			return 1200.0 - origin
	return 400.0


func _capture() -> Dictionary:
	var image: Dictionary = _stage.snapshot()
	return {"background": image.get("background", {}), "layers": image.get("layers", {}),
		"layouts": _layouts.duplicate(true)}


func _ensure_pending() -> void:
	if _pending.is_empty():
		_pending = _capture()


func _present(args: Dictionary, duration: float, catalog, bindings: Dictionary = {}, strict := false, picture_scope: Dictionary = {}) -> bool:
	_ensure_pending()
	var incoming := _pending
	var previous := _capture()
	if strict and not _frame_ready(incoming, catalog):
		return false
	var mask: Texture2D
	var rule_asset: Dictionary = {}
	if args.has("rule"):
		rule_asset = bindings.get(args["rule"], {}) if strict else Pictures.chapter_asset(catalog,
			_asset(args["rule"], catalog), args["rule"], picture_scope, Pictures.RULE)
		mask = _texture(rule_asset, catalog)
		if mask == null:
			return false
	_end_transition()
	_pending = previous
	if not _install(incoming, catalog):
		return false
	if duration > 0.0:
		_prior = previous.duplicate(true)
		_transition = {"duration": duration, "rule": args.get("rule", "")}
		if rule_asset.get(Pictures.MARKER) == true:
			_transition["rule_asset"] = rule_asset.duplicate(true)
		if args.has("wipe"):
			_transition["wipe"] = args["wipe"]
		if args.get("native_alpha_steps", false):
			_transition["native_alpha_steps"] = true
		_start_transition(catalog, mask, 0.0, duration)
	return true


func prepare_eyecatch_layers(layers: Dictionary) -> void:
	_pending = {"background": _background({"color": 0}, null), "layers": layers, "layouts": {}}


func present_prepared_eyecatch(duration: float, catalog) -> bool:
	return _present({"native_alpha_steps": true}, duration, catalog)


func present_eyecatch_layers(layers: Dictionary, duration: float, catalog) -> bool:
	prepare_eyecatch_layers(layers)
	return present_prepared_eyecatch(duration, catalog)


func eye_transition_active() -> bool:
	var tween: Tween = _stage._tweens.get(TRANSITION)
	return tween != null and tween.is_valid()


func settle_eye_transition() -> void:
	_end_transition()


func release_eyecatch_back_frame() -> void:
	_pending = {}


func _install(frame: Dictionary, catalog) -> bool:
	var bg: Dictionary = frame["background"]
	if not bg.is_empty():
		if not _stage._set_background(bg["asset"], bg["args"], catalog):
			return false
	_stage._portrait_transfer.clear()
	for slot: String in _stage._sprite_nodes.keys():
		if frame.layers.has(slot):
			_stage._portrait_transfer[slot] = PortraitHooks.Pages.previous(_stage._sprite_nodes[slot])
		_stage._destroy_sprite(slot)
	for slot: String in frame["layers"]:
		var original: Dictionary = frame["layers"][slot]
		var args := {"slot": slot, "rect": original["rect"], "canvas": original["canvas"],
			"z": original["z"], "opacity": original.get("opacity", 1.0),
			"clip_to_canvas": original.get("clip_to_canvas", false)}
		if not _stage._show_sprite("stage.sprite_show", args, original["asset"], catalog):
			_stage._portrait_transfer.clear()
			return false
	_stage._portrait_transfer.clear()
	_layouts = frame["layouts"]
	return true


func _start_transition(catalog, mask: Texture2D, start: float, remaining: float) -> void:
	_former_group.modulate.a = 1.0
	_former_group.self_modulate.a = 1.0
	_former_group.material = null
	_add_former({"solid_color": 0}, {"rect": [0, 0, 800, 600], "canvas": [800, 600]}, catalog)
	var bg: Dictionary = _prior.get("background", {})
	if not bg.is_empty():
		_add_former(bg["asset"], bg["args"], catalog)
	var layers: Array = _prior.get("layers", {}).values()
	layers.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return int(a["z"]) < int(b["z"]))
	var former := {}
	for entry: Dictionary in layers:
		var count := _former_nodes.size()
		_add_former(entry["asset"], entry, catalog)
		if _former_nodes.size() > count:
			var slot := str(_prior.layers.find_key(entry))
			former[slot] = {"node":_former_nodes[-1],"asset":entry.asset}
	var wipe: String = _transition.get("wipe", "")
	if mask != null or not wipe.is_empty():
		var material := ShaderMaterial.new()
		if wipe.is_empty():
			var shader := Shader.new()
			shader.code = RULE_CODE
			material.shader = shader
			material.set_shader_parameter("mask", mask)
		else:
			if _wipe_shader == null:
				_wipe_shader = Shader.new()
				_wipe_shader.code = WIPE_CODE
			material.shader = _wipe_shader
			material.set_shader_parameter("from_center", wipe == "center_out")
			material.set_shader_parameter("incoming", _stage._background.texture)
		_former_group.material = material
	layout()
	PortraitHooks.mirror_rows(_stage,former,_stage._portrait_rows())
	_set_transition_phase(start)
	# H251 starts trans86 on its first draw. A frame spent preparing the
	# canvases or compiling the material cannot consume the first strips.
	var tween: Tween = _stage.chapter01_tween(TRANSITION, not wipe.is_empty())
	tween.tween_method(_set_transition_phase, start, 1.0, remaining)
	tween.tween_callback(_release_prior)


func _set_transition_phase(phase: float) -> void:
	_phase = phase
	var material := _former_group.material as ShaderMaterial
	if material != null:
		var shader_phase := phase if _transition.has("wipe") else lerpf(-0.02, 1.02, phase)
		material.set_shader_parameter("phase", shader_phase)
	else:
		var mix := phase
		if _transition.get("native_alpha_steps", false):
			var duration_ms := roundf(float(_transition["duration"]) * 1000.0)
			var elapsed_ms := floorf(phase * duration_ms)
			mix = floorf(elapsed_ms * 255.0 / duration_ms) / 255.0
			# The original blends two composed buffers. Fading children
			# individually changes the result wherever layers overlap.
			_former_group.self_modulate.a = 1.0 - mix
		else:
			_former_group.modulate.a = 1.0 - mix


func _add_former(asset: Dictionary, args: Dictionary, catalog) -> void:
	if args.get("clip_to_canvas", false):
		var rect: Array = args["rect"]
		if rect[0] >= CANVAS.x or rect[0] + rect[2] <= 0.001:
			return
	var image := _texture(asset, catalog)
	if image == null:
		return
	var node: TextureRect = _stage._texture_node(_former_group)
	node.texture = image
	node.modulate.a = float(args.get("opacity", 1.0))
	paint_noise(node, args, catalog)
	_former_nodes.append(node)
	var settings := {"asset": asset, "args": args}
	if not args.has("rect") and asset.has("solid_color"):
		settings["args"] = {"rect": [0, 0, 800, 600], "canvas": [800, 600]}
	_former_rects.append(settings)


func _release_prior() -> void:
	for node: TextureRect in _former_nodes:
		_forget_haze_binding(node)
		_former_group.remove_child(node)
		node.queue_free()
	_former_nodes.clear()
	_former_rects.clear()
	_former_group.material = null
	_prior = {}
	_transition = {}
	_phase = 0.0
	if _opening_cross_pc != 0:
		_opening_draw_slots = _opening_script_slots.duplicate()
		_opening_cross_pc = 0


func _end_transition() -> void:
	_stage._kill(TRANSITION)
	_release_prior()


func _quake(args: Dictionary, duration: float) -> void:
	_stop_quake()
	if duration <= 0.0:
		return
	_quake_state = {"x": float(args.get("x", 0)), "y": float(args.get("y", 0)),
		"duration": duration, "background_only": args.get("background_only", false), "progress": 0.0}
	_start_quake(0.0)


func _start_quake(progress: float) -> void:
	var remaining := float(_quake_state["duration"]) * (1.0 - progress)
	if remaining <= 0.0:
		_stop_quake()
		return
	var strength := Vector2(_quake_state["x"], _quake_state["y"])
	var background_only: bool = _quake_state["background_only"]
	_place_shake(progress, strength, background_only)
	var tween: Tween = _stage.chapter01_tween(QUAKE)
	tween.tween_method(_place_shake.bind(strength, background_only), progress, 1.0, remaining)
	tween.tween_callback(_finish_quake)


func _finish_quake() -> void:
	_place_shake(0.0, Vector2.ZERO, false)
	_quake_state = {}


func _stop_quake() -> void:
	_stage._kill(QUAKE)
	_finish_quake()


func _place_shake(progress: float, strength: Vector2, background_only: bool) -> void:
	if not _quake_state.is_empty():
		_quake_state["progress"] = progress
	var factor := minf(_stage.size.x / CANVAS.x, _stage.size.y / CANVAS.y)
	var wave := Vector2(sin(progress * 10.0 * TAU), sin(progress * 13.0 * TAU))
	var next := preload("res://system/visual_options.gd").offset(wave * strength * (1.0 - progress) * factor)
	var layer_offset := Vector2.ZERO if background_only else next
	_stage._background.position += next - _shake_offset
	var margin := preload("res://system/visual_options.gd").offset(strength.abs() * (1.0 - progress) * factor)
	_stage.HD.overscan(_stage._background, _stage._background_data.get("asset", {}), _stage.size, margin, next)
	_stage._layers.position += layer_offset - _shake_layer_offset
	_shake_offset = next
	_shake_layer_offset = layer_offset


func _haze_strength(state: Dictionary) -> float:
	var elapsed := float(state.get("elapsed_ms", 0.0))
	var rise := float(state.get("rise_ms", 0.0))
	var strength := clampf(elapsed / rise, 0.0, 1.0) if rise > 0.0 else 1.0
	if state.has("fall_start_ms"):
		var fall := float(state.get("fall_ms", 0.0))
		strength = float(state.get("fall_origin_strength", strength)) * (clampf(1.0 - (elapsed - float(state["fall_start_ms"])) / fall, 0.0, 1.0) if fall > 0.0 else 0.0)
	return strength


func _begin_haze_fall(entry: Dictionary) -> void:
	var state: Dictionary = entry.get("args", {}).get(HAZE_STATE, {})
	if not state.is_empty() and not state.has("fall_start_ms"):
		if state.get("auto_release", false):
			state["fall_origin_strength"] = _haze_strength(state)
		state["fall_start_ms"] = float(state.get("elapsed_ms", 0.0))


func _tick_haze(entry: Dictionary, milliseconds: float) -> void:
	var state: Dictionary = entry.get("args", {}).get(HAZE_STATE, {})
	if not state.is_empty():
		state["elapsed_ms"] = float(state.get("elapsed_ms", 0.0)) + milliseconds
		if state.get("auto_release", false) and state.has("fall_start_ms") \
				and float(state["elapsed_ms"]) - float(state["fall_start_ms"]) >= float(state.get("fall_ms", 0.0)):
			entry.get("args", {}).erase(HAZE_STATE)


func _update_haze_material(node: TextureRect, args: Dictionary) -> void:
	var state: Dictionary = args.get(HAZE_STATE, {})
	if state.is_empty():
		if node.has_meta(HAZE_STATE):
			node.material = null
			node.remove_meta(HAZE_STATE)
		return
	if not node.has_meta(HAZE_STATE) or node.material == null:
		return
	var material := node.material as ShaderMaterial
	material.set_shader_parameter("elapsed_ms", float(state.get("elapsed_ms", 0.0)))
	material.set_shader_parameter("strength", _haze_strength(state))


func tick(delta: float) -> void:
	if delta <= 0.0:
		return
	var milliseconds := delta * 1000.0
	_tick_haze(_stage._background_data, milliseconds)
	_tick_haze(_pending.get("background", {}), milliseconds)
	_tick_haze(_prior.get("background", {}), milliseconds)
	_update_haze_material(_stage._background, _stage._background_data.get("args", {}))
	for index in _former_nodes.size():
		_update_haze_material(_former_nodes[index], _former_rects[index].get("args", {}))


func _missing_noise_reference(texture:Dictionary,catalog)->bool:
	if not catalog.physical_path(NOISE_REFERENCE_PATH).is_empty():
		return false
	if texture.is_empty():
		return true
	return texture.get("asset_key")==NOISE_KEY and texture.get("operation")=="file" and texture.get("files",{})=={"main":NOISE_REFERENCE_PATH}


func paint_noise(node: TextureRect, args: Dictionary, catalog) -> void:
	_forget_haze_binding(node)
	node.material = null
	if node.has_meta(HAZE_STATE):
		node.remove_meta(HAZE_STATE)
	if args.has(HAZE_CONTEXT):
		var haze: Haze = _opening_hazes.get(int(args[HAZE_CONTEXT]))
		if haze != null:
			haze.attach(node)
		return
	var haze: Dictionary = args.get(HAZE_STATE, {})
	if not haze.is_empty():
		var material := ShaderMaterial.new()
		var shader := Shader.new()
		shader.code = HAZE_CODE
		material.shader = shader
		material.set_shader_parameter("period_ms", float(haze["period_ms"]))
		material.set_shader_parameter("span", float(haze["span"]))
		material.set_shader_parameter("magnitude", float(haze["wave"][2]))
		node.material = material
		node.set_meta(HAZE_STATE, true)
		_update_haze_material(node, args)
		return
	var noise: Dictionary = args.get("source_noise", {})
	if noise.is_empty():
		return
	var material := ShaderMaterial.new()
	var shader := Shader.new()
	if noise.get("projection")==NOISE_PROJECTION:
		# Explicit recipe survives snapshot/restore and is not a fake media
		# descriptor. Recovered real stock still wins on next source call.
		var amount:Variant=noise.get("amount")
		if not (amount is int or (amount is float and is_finite(amount) and floor(amount)==amount)) or int(amount) not in [128,96,64,32,16] or not noise.get("native_size") is Array or noise.native_size.size()!=2 or noise.native_size[0]!=800 or noise.native_size[1]!=600:
			return
		shader.code=NOISE_PROCEDURAL_CODE
		material.shader=shader
		material.set_shader_parameter("native_size",Vector2(800,600))
	else:
		var stock := _texture(noise.get("asset",{}), catalog)
		if stock == null:
			return
		shader.code = NOISE_CODE
		material.shader = shader
		material.set_shader_parameter("stock", stock)
		material.set_shader_parameter("native_size", stock.get_size())
	# Source intensity and lifetime retained; shader sampling approximate.
	material.set_shader_parameter("weight", float(noise["amount"]) / 255.0)
	node.material = material


func layout() -> void:
	if not _quake_state.is_empty():
		_shake_offset = Vector2.ZERO
		_shake_layer_offset = Vector2.ZERO
		_stage._layers.position = Vector2.ZERO
		_place_shake(float(_quake_state["progress"]), Vector2(_quake_state["x"], _quake_state["y"]), _quake_state["background_only"])
	for index in _former_nodes.size():
		var node := _former_nodes[index]
		var entry := _former_rects[index]
		_stage._layout_background(node, entry)
		if entry["args"].get("clip_to_canvas", false):
			_stage._update_sprite_clip(node, CANVAS)
	var box: Rect2 = _stage._scaled_rect(Rect2(Vector2.ZERO, CANVAS), CANVAS)
	if _stage.HD.wide(_stage.size):
		box = Rect2(Vector2.ZERO, _stage.size)
	_flash.position = box.position
	_flash.size = box.size
	var material := _former_group.material as ShaderMaterial
	if material != null:
		var viewport: Viewport = _stage.get_viewport()
		var view: Vector2 = viewport.get_visible_rect().size
		var transform: Transform2D = viewport.global_canvas_transform * _stage.get_global_transform_with_canvas()
		var area := transform * box
		material.set_shader_parameter("frame_rect", Vector4(area.position.x / view.x,
			area.position.y / view.y, area.size.x / view.x, area.size.y / view.y))


func snapshot() -> Dictionary:
	var result := {"pending": _pending.duplicate(true), "prior": _prior.duplicate(true),
		"layouts": _layouts.duplicate(true), "transition": _transition.duplicate(true), "phase": _phase,
		"quake": _quake_state.duplicate(true)}
	if not _opening_script_slots.is_empty():
		var hz := {}
		for ctx: int in _opening_hazes:
			var haze: Haze = _opening_hazes[ctx]
			hz[str(ctx)] = haze.snapshot()
		result["opening"] = {"script_slots": _opening_script_slots.duplicate(),
			"draw_slots": _opening_draw_slots.duplicate(), "pending_cross": _opening_cross_pc,
			"fog_slots": _opening_fog_slots.duplicate(), "last_pc": _opening_last_pc,
			"retiring": _opening_retiring.duplicate(), "hazes": hz}
	return result


func restore(value: Dictionary, catalog) -> void:
	clear()
	_pending = value.get("pending", {}).duplicate(true)
	_layouts = value.get("layouts", {}).duplicate(true)
	_prior = value.get("prior", {}).duplicate(true)
	_transition = value.get("transition", {}).duplicate(true)
	var opening: Dictionary = value.get("opening", {})
	if not opening.is_empty():
		_opening_script_slots.assign(opening["script_slots"].map(func(id: Variant) -> int: return int(id)))
		_opening_draw_slots.assign(opening["draw_slots"].map(func(id: Variant) -> int: return int(id)))
		_opening_fog_slots.assign(opening["fog_slots"].map(func(id: Variant) -> int: return int(id)))
		_opening_retiring.assign(opening.get("retiring", []).map(func(id: Variant) -> int: return int(id)))
		_opening_cross_pc = int(opening["pending_cross"])
		_opening_last_pc = int(opening["last_pc"])
		for ctx: String in opening.get("hazes", {}):
			var haze := Haze.new()
			if haze.restore(opening["hazes"][ctx]):
				_opening_hazes[int(ctx)] = haze
			else:
				push_error("OT chapter haze snapshot contains invalid derived offsets")
		paint_noise(_stage._background, _stage._background_data.get("args", {}), catalog)
	var phase := float(value.get("phase", 0.0))
	var remaining := float(_transition.get("duration", 0.0)) * (1.0 - phase)
	if not _prior.is_empty() and remaining > 0.0:
		var mask: Texture2D
		if not String(_transition.get("rule", "")).is_empty():
			var rule_asset: Dictionary = _transition.get("rule_asset", {})
			if rule_asset.is_empty():
				rule_asset = _asset(_transition["rule"], catalog)
			mask = _texture(rule_asset, catalog)
		_start_transition(catalog, mask, phase, remaining)
	_quake_state = value.get("quake", {}).duplicate(true)
	if not _quake_state.is_empty():
		_start_quake(clampf(float(_quake_state.get("progress", 0.0)), 0.0, 1.0))


func clear() -> void:
	_end_transition()
	for haze: Haze in _opening_hazes.values():
		haze.close()
	_opening_hazes.clear()
	_opening_script_slots.clear()
	_opening_draw_slots.clear()
	_opening_fog_slots.clear()
	_opening_retiring.clear()
	_opening_cross_pc = 0
	_opening_last_pc = 0
	_stage._kill(FLASH)
	_stop_quake()
	_flash.color = Color.TRANSPARENT
	_pending = {}
	_layouts = {}


func solid(asset: Dictionary) -> Texture2D:
	var value := int(asset["solid_color"])
	if not _solid_cache.has(value):
		var pixel := Image.create_empty(1, 1, false, Image.FORMAT_RGBA8)
		pixel.fill(_color(value))
		_solid_cache[value] = ImageTexture.create_from_image(pixel)
	return _solid_cache[value]


func _asset(key: String, catalog) -> Dictionary:
	if _root != catalog.root:
		_root = catalog.root
		_bindings.clear()
		var path: String = _root.path_join(BINDINGS)
		if FileAccess.file_exists(path):
			var config: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
			if config is Dictionary and config.get("schema") == "wingless-chapter01-visual-media/1":
				_bindings = config.get("assets", {})
	return _bindings.get(key, {})


func _texture(asset: Dictionary, catalog) -> Texture2D:
	return solid(asset) if asset.has("solid_color") else catalog.texture(asset)


func _color(value: int) -> Color:
	return Color8((value >> 16) & 255, (value >> 8) & 255, value & 255)


func _failed(reason: String) -> Dictionary:
	return {"ok": false, "status": reason}
