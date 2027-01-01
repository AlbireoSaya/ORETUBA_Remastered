extends RefCounted
const HD := preload("res://formal/hd_framing.gd")
const PortraitHooks := preload("res://motion/actors/hooks.gd")
const StoryEvents := preload("res://motion/events/hooks.gd")

const Compiled := preload("res://formal/ota_compiled_program.gd")
const BackgroundRestore := preload("res://formal/ota_background_restore.gd")
const InheritedForeground := preload("res://formal/ota_inherited_foreground.gd")
const StageOps := preload("res://formal/ota_stage_ops.gd")
const StageDisplay := preload("res://formal/ota_stage_display_more.gd")
const ExtraDisplay := preload("res://formal/ota_stage_extra_display.gd")
const ZoomHistory := preload("res://formal/ota_zoomflip_history.gd")
## The original TOB's two background/foreground pages and display-task owner.

const SIZE := Vector2i(800, 600)
# OTA YY_01 and R YY_32 decode to the same 800×600 RGBA8 canvas.
const COCKPIT_HD := "res://media/08/083e9d73a18c29a571b5670836c407d33221ac4a6d1955dc9038067b31886261.png"
const COCKPIT_HD_SHA := "083e9d73a18c29a571b5670836c407d33221ac4a6d1955dc9038067b31886261"
const COCKPIT_HD_BYTES := 3292855
const COCKPIT_ORIGINAL := "res://media/r05/objects/5e/5e359f9267b1eed89096a384077ea71d2f866487e4d50e07f7286c4dbb3ed9da.png"
# Fraction of crop overflow removed at the left and top for each directed event CG.
const COVER_ALIGNMENT := {"ota:pic.lpk:asu61.elg": Vector2(0.5, 0.1)}
const Eye := preload("res://formal/ota_eyecatch.gd")
const Eye13 := preload("res://formal/ota_eyecatch13.gd")
const EyeVariant := preload("res://formal/ota_eyecatch_variant.gd")
const EyeControl := preload("res://formal/ota_eyecatch_control.gd")
const WorkImage := preload("res://formal/ota_stage_work_image.gd")
const Blur := preload("res://formal/ota_stage_background_blur.gd")
const Foreground := preload("res://formal/ota_foreground_rows.gd")
const OpeningOps := preload("res://formal/ota_opening_ops.gd")
const StageCamera := preload("res://formal/ota_stage_camera.gd")
const StageZoom := preload("res://formal/ota_stage_zoom.gd")
const BackgroundFilter := preload("res://formal/ota_stage_background_filter.gd")
const Haze := preload("res://formal/ota_stage_background_distortion.gd")
const Particles := preload("res://formal/ota_particle_ops.gd")
const Trail := preload("res://formal/ota_stage_camera_trail.gd")
const ActorStyle := preload("res://formal/ota_actor_style.gd")
const OtaBan := preload("res://formal/ota_ban_native_policy.gd")
const PcMapped := preload("res://formal/pc_native_portrait_texture.gd")
const ActorAmbient := preload("res://formal/ota_actor_ambient.gd")
const BackgroundNoise := preload("res://formal/ota_stage_noise.gd")
const NumericCamera := preload("res://formal/ota_stage_numeric_camera.gd")
const BackgroundCross := preload("res://formal/ota_stage_background_cross.gd")
const Quake := preload("res://formal/ota_stage_screen_quake.gd")
const BG19_CAMERA_RECORD := "8bb4b39532a2b852b049d37caebe7d019b126813e2f1e068f1ebda021d810178"
const SHADE := """
shader_type canvas_item;
render_mode unshaded;
void fragment() {
	vec4 pixel = texture(TEXTURE, UV);
	float grey = floor(dot(round(pixel.rgb * 255.0), vec3(77.0, 150.0, 29.0)) / 256.0);
	float y = floor(UV.y * 600.0);
	if (y < 75.0 || y >= 525.0) {
		grey = 0.0;
	}
	COLOR = vec4(vec3(grey / 255.0), pixel.a);
}
"""
const COMPOSITE := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D outgoing : filter_nearest, repeat_disable;
uniform sampler2D incoming : filter_nearest, repeat_disable;
uniform sampler2D rule_map : filter_nearest, repeat_disable;
uniform sampler2D zoom_texture : filter_nearest, repeat_disable;
uniform sampler2D ota_cosine_words : filter_nearest, repeat_disable;
uniform ivec3 ota_style_args;
uniform float phase = 1.0;
uniform float softness = 0.0;
uniform int transition = 0;
uniform int quake_history = 0;
uniform vec2 quake_shifts[64];
uniform bool quake_black_border = false;
uniform bool preserve_detail = false;
""" + StageOps.DISPLAY_FUNCTIONS + StageDisplay.DISPLAY_FUNCTIONS + ExtraDisplay.DISPLAY_FUNCTIONS + """
void fragment() {
	vec2 uv = UV;
	bool black_edge = false;
	if (quake_history > 0) {
		vec2 pixel = floor(uv * vec2(800.0, 600.0)) + vec2(0.5);
		for (int i = 0; i < quake_history; i++) {
			vec2 source = pixel - quake_shifts[i];
			if (all(greaterThanEqual(source, vec2(0.0))) && all(lessThan(source, vec2(800.0, 600.0)))) {
				uv = preserve_detail ? uv - quake_shifts[i] / vec2(800.0, 600.0) : source / vec2(800.0, 600.0);
				break;
			}
			if (quake_black_border) {
				black_edge = true;
				break;
			}
		}
	}
	vec4 before = texture(outgoing, uv);
	vec4 after = texture(incoming, uv);
	float step = floor(phase * 256.0);
	if (transition == 1) {
		float y = floor(uv.y * 600.0);
		float cut = 300.0 - floor((256.0 - step) * 300.0 / 256.0);
		if (y < 300.0 - cut) {
			after = texture(outgoing, vec2(uv.x, uv.y + cut / 600.0));
		} else if (y >= 300.0 + cut) {
			after = texture(outgoing, vec2(uv.x, uv.y - cut / 600.0));
		}
	} else if (transition == 2 && phase < 1.0) {
		float mask = round(texture(rule_map, uv).r * 255.0);
		float threshold = floor(floor(phase * 255.0) * (256.0 + softness) / 256.0);
		float lower = threshold - softness;
		if (mask >= threshold) {
			after = before;
		} else if (mask >= lower) {
			float amount = 255.0 + trunc((lower - mask) * 255.0 / softness);
			after = floor(mix(round(before * 255.0), round(after * 255.0), amount / 256.0)) / 255.0;
		}
	} else if (transition == 3) {
		float y = floor(uv.y * 600.0);
		float cut = floor(step * 300.0 / 256.0);
		float shift = (300.0 - cut) / 600.0;
		if (y < cut) {
			after = texture(incoming, vec2(uv.x, uv.y + shift));
		} else if (y >= 600.0 - cut) {
			after = texture(incoming, vec2(uv.x, uv.y - shift));
		} else {
			after = before;
		}
	} else if (transition == 4) {
		after = ota_hblur(uv, phase);
	} else if (transition == 5) {
		after = texture(zoom_texture, uv);
	} else if (transition == 6) {
		after = ota_zoom_reveal(uv, phase);
	} else if (transition == 7) {
		after = ota_wave(uv, phase, ota_style_args);
	} else if (transition == 8) {
		after = ota_scroll(uv, phase, ota_style_args);
	} else if (transition == 9) {
		after = ota_mosaic(uv, phase);
	} else if (transition == 10) {
		after = ota_rotaxis(uv, phase, ota_style_args.x);
	} else if (transition == 11) {
		after = ota_rotcenter(uv, phase);
	} else if (transition == 12 && phase < 1.0) {
		vec2 distance_from_left_center = vec2(uv.x / 1.05, (uv.y - 0.5) / 1.4);
		if (dot(distance_from_left_center, distance_from_left_center) > phase * phase) {
			after = before;
		}
	} else if (phase < 1.0) {
		after = floor(mix(round(before * 255.0), round(after * 255.0), floor(phase * 255.0) / 256.0)) / 255.0;
	}
	COLOR = vec4(black_edge ? vec3(0.0) : after.rgb, 1.0);
}
"""

var _stage: Control
var _surface: ColorRect
var _mix: ShaderMaterial
var _targets: Array[SubViewport] = []
var _page_roots: Array[Control] = []
var _backgrounds: Array[TextureRect] = []
var _solids: Array[ColorRect] = []
var _cast: Array[Control] = []
var _actor_nodes: Array[Dictionary] = []
var _hazes: Array[Haze] = []
var _pages: Array[Dictionary] = []
var _front := 0
var _job := {}
var _catalog
var _serial := 0
var _paused := false
var _display_waiting := false
var _skip_display := false
var _row_waiting := false
var _skip_row := false
var _eye: Eye
var _eye_variant: Eye
var _eye_13 := false
var _quake: Quake
var _opening_ops := OpeningOps.new()
var _particles := Particles.new()
var _effects_enabled := true
var _trail := Trail.new()
var _blur := Blur.new()
var _noise := BackgroundNoise.new()
var _numeric := NumericCamera.new()
var _background_cross := BackgroundCross.new()
var _actor_light: Dictionary = {}
var _camera := StageCamera.new()
var _zoom: ZoomHistory
var _wave_words: ImageTexture


func _init(stage: Control) -> void:
	_stage = stage


func apply(location: Dictionary, action: Dictionary, catalog) -> Dictionary:
	var origin: Dictionary = action.get("origin", {}).get("site", {})
	var pc := int(origin.get("offset", -1))
	var owned: bool = Compiled.admits(location, action) if Compiled.owns(location) else location.get("scene") in ["11_1a", "11_1b", "11_2a"]
	if location.get("source") != "OTA" or not owned \
			or location.get("step") != "ota:%s:%d" % [location.get("scene"), pc] \
			or origin.get("coordinate") != "TOB_FILE" or str(origin.get("record_sha256", "")).length() != 64:
		return _fail(pc, "ota_stage_wrong_original_location")
	var raw_opcode: Variant = origin.get("opcode")
	var opcode := -1 if raw_opcode == null else int(raw_opcode)
	var args: Dictionary = action.get("args", {})
	var values := _values(args.get("parameters", []))
	if location.get("scene") == "11_2a" and pc == 1014 and origin.get("record_sha256") != BG19_CAMERA_RECORD:
		return _fail(pc, "ota_bg19_camera_record_unbound")
	_catalog = catalog
	if _surface == null:
		_initialize_surface()
	if not _surface.visible:
		_adopt_common_stage()
		_activate()
	match opcode:
		34:
			var bg := _resource(location, args, "background_image")
			if bg.is_empty():
				return _fail(pc, "ota_original_background_unbound")
			_set_background(_page(values[1]), bg)
		35:
			_set_background(_page(values[1]), {}, _rgb(int(values[0])))
		61:
			if not Compiled.owns(location):
				return await _opening_ops.apply(self, location, action, _catalog, args.get("initial_fast", false))
			if values.size() != 6 or values[5] not in [null, 0, 1]:
				return _fail(pc, "ota_particles_original_recipe_unbound")
			_complete_display()
			var index := _page(values[5])
			var spawned := _particles.start(self, location, action, _catalog, _effects_enabled)
			if spawned.get("ok") == true:
				_noise.clear_page(self, index)
				if _pages[index].get("object_quake", {}).get("duration_ms") == 0:
					_pages[index].erase("object_quake")
					_layout()
				if _pages[index].effects.has("haze") and not _pages[index].effects.get("haze_on_camera", false):
					_clear_distortion(index)
					_draw(index)
				if _opening_ops._paper_page == index:
					_opening_ops.clear()
			return spawned
		111:
			return await _opening_ops.flash(self, pc, values, args.get("initial_fast", false))
		56:
			var waited := await _camera.wait(self, pc, values, args.get("initial_fast", false))
			if waited.get("interrupted", false) and _pages[waited.page].effects.get("haze_on_camera", false):
				_clear_distortion(waited.page)
				_draw(waited.page)
			return waited
		91:
			return await _wait_display(pc, values[0] == 1)
		109:
			return await _wait_object_effect(pc, values, args.get("initial_fast", false))
		93:
			if values.size() != 1 or not (values[0] == null or (values[0] is int and values[0] >= 0)):
				return _fail(pc, "ota_original_cross_duration_unbound")
			var duration := 1000 if values[0] in [null, 0] else int(values[0])
			_transition(float(duration), 0)
			return _ok(pc, "registered").merged({"duration_ms": duration})
		97:
			var pending := 1 - _front
			_clear_attached_effect(pending)
			_pages[pending] = _blank()
			_hazes[pending] = null
			_draw(pending)
			_transition(float(values[0]), 0)
		_:
			if opcode == -1 and ((location.get("scene") == "11_1b" and pc == 1147)
					or (location.get("scene") == "11_2a" and pc == 465)
					or (location.get("scene") == "13_1b" and pc == 999)):
				return await _run_eye(location, action, pc)
			if opcode in [73, 78, 79, 81, 82, 85, 90, 102]:
				return await _run_foreground(pc, opcode, values, location, args)
			return _apply_scene_visual(pc, opcode, values, location, args)
	return _ok(pc, "registered" if opcode == 97 else "applied")


func _apply_scene_visual(pc: int, opcode: int, values: Array, location: Dictionary, args: Dictionary) -> Dictionary:
	match opcode:
		71:
			return ActorAmbient.set_follow(_actor_light, pc, values)
		74:
			var tone := StageOps.apply_actor_tone(_pages, _front, pc, values)
			if tone.get("ok", false):
				for index in 2:
					_paint_rows(index)
			return tone
		75, 86:
			var style := ActorStyle.apply(_pages, _front, pc, opcode, values, _catalog, Foreground.cancel_at_end)
			for index: int in style.get("dirty_pages", []):
				_paint_rows(index)
			return style
		76:
			var placement := StageOps.place_actor_offstage(_pages, _front, pc, values)
			for index: int in placement.get("dirty_pages", []):
				_paint_rows(index)
			return placement
		96:
			var effect := StageOps.display_recipe(values)
			if effect.is_empty():
				effect = StageDisplay.recipe(values)
			if effect.is_empty():
				effect = ExtraDisplay.recipe(values)
			if effect.is_empty():
				return _fail(pc, "ota_original_display_effect_unbound")
			var milliseconds := 0.0 if args.get("initial_fast", false) else float(effect.duration_ms)
			_transition(milliseconds, int(effect.kind), {}, 0.0, effect.get("style", Vector3i.ZERO), true)
			return _ok(pc, "registered").merged({"duration_ms": effect.duration_ms})
		107, 108, 110:
			var request := StageOps.object_quake(opcode, values, randi())
			if request.is_empty():
				return _fail(pc, "ota_original_object_quake_unbound")
			if opcode != 110:
				_complete_display()
				if request.job.get("duration_ms") == 0:
					_clear_attached_effect(_page(request.page))
			StageOps.set_object_quake(_pages, _front, request)
			_layout()
			return _ok(pc, "registered" if opcode != 110 else "applied")
		37:
			return BackgroundFilter.apply(self, pc, values)
		38:
			return _blur.apply(self, pc, values)
		39:
			return _place_background_origin(pc, values)
		40, 41:
			return WorkImage.apply(self, pc, opcode, values)
		42:
			return StageZoom.crop_source_window(self, pc, values)
		43, 45:
			return StageZoom.apply(self, pc, opcode, values, args.get("initial_fast", false))
		48:
			var index := _page(values[1])
			var bg := _backgrounds[index]
			if location.get("scene") == "11_2a" and pc == 1014 and values == ["+8", 1]:
				if bg.texture == null or bg.size != Vector2(800, 1200) or bg.texture.get_size() != Vector2(1600, 2400) \
						or _pages[index].background.get("asset_key") != "ota:pic.lpk:bg19.elg":
					return _fail(pc, "ota_original_bg19_geometry_unbound")
				# The original same-version op48 changes only Y by +200 native
				# units, keeping the destination rectangle and origin sign.
				_pages[index].erase("pan")
				var camera: Vector2 = _pages[index].camera + Vector2(0, 200)
				_pages[index].camera = camera
				bg.position = -camera
				_fit_background(index)
				return _ok(pc, "applied").merged({"camera": [camera.x, camera.y],
					"source_rect": [camera.x, camera.y, SIZE.x, SIZE.y],
					"native_size": [800, 1200], "raster_size": [1600, 2400]})
			return _camera.place(self, pc, values)
		47:
			return _camera.start(self, pc, values, args.get("initial_fast", false))
		49:
			return _numeric.apply(self, pc, values, _effects_enabled and not args.get("initial_fast", false))
		50:
			return _trail.apply(self, pc, values, args.get("initial_fast", false))
		57:
			if values.size() == 1 and values[0] in [null, 0, 1]:
				var index := _page(values[0])
				if _pages[index].effects.get("haze_on_camera", false):
					_clear_distortion(index)
					_draw(index)
			return _camera.stop(self, pc, values)
		58:
			return _noise.apply(self, pc, values, location, args, _effects_enabled)
		59:
			return _start_distortion(pc, values, _effects_enabled)
		60:
			return _background_cross.apply(self, pc, values)
		63, 64:
			if values.size() != (3 if opcode == 63 else 2) or values[0] not in [null, 0, 1]:
				return _fail(pc, "ota_original_attached_effect_arguments")
			var index := _page(values[0])
			var persistent_quake: bool = _pages[index].get("object_quake", {}).get("duration_ms") == 0
			if opcode == 64 and not _has_persistent_effect(index) and not persistent_quake:
				return _ok(pc, "complete")
			if persistent_quake:
				_pages[index].erase("object_quake")
				_layout()
			else:
				_clear_attached_effect(index)
			_draw(index)
		80:
			_complete_display()
			var rows := Foreground.apply(_pages, _front, pc, opcode, values, location, args, _catalog)
			if not rows.ok:
				return rows
			for index: int in rows.dirty_pages:
				_paint_rows(index)
			if location.get("scene") == "11_1b" and pc == 37581 and _job.is_empty() \
					and _pages[_front].background.is_empty() and _pages[_front].color == Color.BLACK:
				_stage.clear()
		94:
			if (values.size() != 3 or not values[0] is int
					or (values[1] != null and not values[1] is int)
					or (values[2] != null and not values[2] is int)):
				return _fail(pc, "ota_original_rule_arguments")
			var rule := _resource(location, args, "transition_rule")
			if rule.is_empty():
				return _fail(pc, "ota_original_rule_unbound")
			# The original op94 handler substitutes 1000ms for zero and 32 for widths below one.
			var duration_ms := 1000.0 if values[1] == null or values[1] == 0 else float(values[1])
			var softness := 32.0 if values[2] == null or int(values[2]) < 1 else float(values[2])
			_transition(duration_ms, 2, rule, softness)
			return _ok(pc, "registered").merged({"duration_ms": duration_ms, "rule_softness": softness,
				"source_rule": values[0]})
		95:
			if values == [29, 1000, 0]:
				# The original reveals from the left and commits the paired page at retirement.
				_transition(1000.0, 12, {}, 0.0, Vector3i.ZERO, true)
				return _ok(pc, "registered").merged({"duration_ms": 1000, "original_style": 29})
			if values[0] != 86 or values[2] != 1:
				return _fail(pc, "ota_original_trans_style_unbound")
			_transition(float(values[1]), 1)
			return _ok(pc, "registered")
		99, 100:
			return _named_picture_transition(pc, opcode, values, location, args)
		101:
			var picture := _resource(location, args, "named_scene_image")
			if picture.is_empty() or values[1] != 86 or values[3] not in [0, 1]:
				return _fail(pc, "ota_original_named_transition_unbound")
			if values[3] == 1:
				_complete_display()
			var target := 1 - _front
			Foreground.apply(_pages, _front, pc, 80, [1, -1], location, args, _catalog)
			_set_background(target, picture)
			_transition(float(values[2]), 1 if values[3] == 1 else 3)
			return _ok(pc, "registered")
		104:
			if values.slice(1) != [-1, 32, -1]:
				return _fail(pc, "ota_original_clear_cross_recipe_unbound")
			_complete_display()
			_copy_front_into_pending()
			Foreground.apply(_pages, _front, pc, 80, [1, -1], location, args, _catalog)
			_paint_rows(1 - _front)
			_transition(300.0 if values[0] in [null, 0] else float(values[0]), 0)
			return _ok(pc, "registered")
		92:
			if not values.is_empty():
				return _fail(pc, "ota_original_quake_finish_arguments_unbound")
			_quake = null
			_present_quake()
			return _ok(pc, "complete")
		105, 106:
			var shake := Quake.recipe(opcode, values)
			if shake.is_empty():
				return _fail(pc, "ota_original_quake_recipe_unbound")
			for page in _pages:
				page.erase("object_quake")
			_layout()
			if args.get("initial_fast", false):
				_quake = null
				_present_quake()
				return _ok(pc, "complete")
			_quake = Quake.new(Time.get_ticks_usec(), shake.x, shake.duration_ms, shake.y, shake.subtype, shake.black_border)
			return _ok(pc, "registered").merged(shake)
		_:
			return _fail(pc, "ota_original_visual_not_implemented")
	return _ok(pc, "applied")


func _named_picture_transition(pc: int, opcode: int, values: Array, location: Dictionary, args: Dictionary) -> Dictionary:
	var ruled := opcode == 100
	var option_start := 4 if ruled else 2
	var duration_index := 2 if ruled else 1
	if values.size() != option_start + 4 or not values[0] is String \
			or values.slice(option_start) != [null, null, null, null] \
			or not (values[duration_index] is int and values[duration_index] > 0):
		return _fail(pc, "ota_original_named_picture_recipe_unbound")
	var picture := _resource(location, args, "named_scene_image")
	if picture.is_empty():
		return _fail(pc, "ota_original_named_picture_unavailable")
	var rule := {}
	if ruled:
		if not values[1] is int or not values[3] is int or values[3] < 0:
			return _fail(pc, "ota_original_named_picture_rule_unbound")
		rule = _resource(location, args, "transition_rule")
		if rule.get("asset_key") != "ota:sys.lpk:rule%03d.elg" % int(values[1]):
			return _fail(pc, "ota_original_named_picture_rule_unbound")
	_complete_display()
	var pending := 1 - _front
	var cleared := Foreground.apply(_pages, _front, pc, 80, [1, -1], location, args, _catalog)
	if cleared.get("ok") != true:
		return cleared
	_set_background(pending, picture)
	_transition(float(values[duration_index]), 2 if ruled else 0, rule, float(values[3]) if ruled else 0.0)
	return _ok(pc, "registered").merged({"duration_ms": values[duration_index], "source_rule": values[1] if ruled else null})


func _start_distortion(pc: int, values: Array, enabled: bool) -> Dictionary:
	var recipe := Haze.recipe(values)
	if recipe.is_empty():
		return _fail(pc, "ota_original_haze_recipe_unbound")
	var index := _page(values[4])
	var page := _pages[index]
	if page.effects.has("haze") and page.effects.get("haze_on_camera", false) != recipe.camera_slot:
		return _fail(pc, "ota_original_concurrent_distortions_unbound")
	if not enabled:
		return _ok(pc, "effect_setting_off")
	if _backgrounds[index].texture == null:
		return _fail(pc, "ota_original_haze_background_unbound")
	if recipe.camera_slot:
		page["pan"] = {"mode": "distortion"}
	else:
		_clear_attached_effect(index)
	var haze := Haze.new()
	haze.begin(_backgrounds[index], recipe, page.color)
	_hazes[index] = haze
	page.effects["haze"] = haze.snapshot()
	page.effects["haze_on_camera"] = recipe.camera_slot
	return _ok(pc, "registered")


func _has_persistent_effect(index: int) -> bool:
	var effects: Dictionary = _pages[index].effects
	return _particles.source_mode(index) != 0 or _opening_ops._paper_page == index \
		or _noise.configured(self, index) or (effects.has("haze") and not effects.get("haze_on_camera", false))


func _clear_attached_effect(index: int) -> void:
	_noise.clear_page(self, index)
	_particles.clear_page(index)
	if _opening_ops._paper_page == index:
		_opening_ops.clear()
	var effects: Dictionary = _pages[index].effects
	if effects.has("haze") and not effects.get("haze_on_camera", false):
		_clear_distortion(index)


func _clear_distortion(index: int) -> void:
	var page := _pages[index]
	if page.get("pan", {}).get("mode") == "distortion":
		page.erase("pan")
	page.effects.erase("haze")
	page.effects.erase("haze_on_camera")
	_hazes[index] = null


func _place_background_origin(pc: int, values: Array) -> Dictionary:
	if values.size() != 3 or not values[0] is int or not values[1] is int or values[2] not in [null, 0, 1]:
		return _fail(pc, "ota_original_camera_origin_recipe_unbound")
	var index := _page(values[2])
	var background := _backgrounds[index]
	if background.texture == null or _pages[index].background.is_empty():
		return _fail(pc, "ota_original_camera_origin_background_unbound")
	# Original op39 settles the display and detaches only the selected page's camera task.
	_complete_display()
	var page := _pages[index]
	var camera := Vector2(values[0], values[1])
	var adopted := page.erase("adopted_background_box")
	var zoomed := page.erase("zoom_crop")
	page.erase("pan")
	var changed: bool = adopted or zoomed or camera != page.camera
	page.camera = camera
	if adopted or zoomed:
		_draw(index)
	elif changed:
		background.position = -camera
		_fit_background(index)
	return _ok(pc, "applied").merged({"camera": [values[0], values[1]],
		"source_rect": [values[0], values[1], SIZE.x, SIZE.y], "native_size": [background.size.x, background.size.y],
		"raster_size": [background.texture.get_width(), background.texture.get_height()], "redraw": changed})


func _run_foreground(pc: int, opcode: int, values: Array, location: Dictionary, args: Dictionary) -> Dictionary:
	if opcode == 85:
		var wait_result := Foreground.apply(_pages, _front, pc, opcode, values, location, args, _catalog)
		if wait_result.get("status") != "waiting":
			for index: int in wait_result.get("dirty_pages", []):
				_paint_rows(index)
			return wait_result
		var serial := _serial
		var selection: Variant = values[0]
		_skip_row = false
		_row_waiting = values[3] == 1
		while serial == _serial and Foreground.busy(_pages, _front, selection):
			await _stage.get_tree().process_frame
			if _skip_row and serial == _serial:
				for index: int in Foreground.finish(_pages, _front, selection):
					_paint_rows(index)
				break
		_row_waiting = false
		return _ok(pc, "complete") if serial == _serial else _fail(pc, "superseded")
	if Foreground.requires_display_settle(_pages, _front, opcode, values):
		_complete_display()
	var target_index := -1
	var lighting_page := -1
	var previous_bitmap := ""
	var slot := ""
	if opcode in [73, 102] and values.size() == 5 and values[0] is int:
		slot = str(values[0])
		target_index = (1 - _front) if opcode == 102 else _page(values[3])
		lighting_page = _front if opcode == 102 else target_index
		previous_bitmap = str(_pages[lighting_page].rows.get(slot, {}).get("bitmap_identity", ""))
	var result := Foreground.apply(_pages, _front, pc, opcode, values, location, args, _catalog)
	if result.get("ok"):
		if target_index >= 0:
			var row: Dictionary = _pages[target_index].rows.get(slot, {})
			var new_bitmap: String = row.get("bitmap_identity", "")
			if not new_bitmap.is_empty() and new_bitmap != previous_bitmap:
				ActorAmbient.shade_new(row, _pages[lighting_page], _actor_light)
		var copy: Dictionary = result.get("copy_background", {})
		if not copy.is_empty():
			_copy_background(int(copy.from), int(copy.to))
		for index: int in result.get("dirty_pages", []):
			_paint_rows(index)
		var display_ms := float(result.get("display_ms", -1.0))
		if display_ms >= 0.0:
			_transition(display_ms, 0)
	return result


func _copy_background(from: int, to: int) -> void:
	var rows: Dictionary = _pages[to].rows
	_pages[to] = _pages[from].duplicate(true)
	_pages[to].erase("pan")
	_pages[to].rows = rows
	if _hazes[from] != null:
		_pages[to].effects.haze = _hazes[from].snapshot()
	_hazes[to] = null
	_draw(to)


func _copy_front_into_pending() -> void:
	_copy_background(_front, 1 - _front)


func _run_eye(location: Dictionary, action: Dictionary, pc: int) -> Dictionary:
	var use_eye_13: bool = location.get("scene") == "13_1b" and pc == 999
	if _eye == null or use_eye_13 != _eye_13:
		_eye_13 = use_eye_13
		_eye = Eye13.new() if use_eye_13 else Eye.new()
	var serial := _serial
	var result: Dictionary = await _eye.play(_stage, _catalog, action, location)
	if serial != _serial:
		return _fail(pc, "superseded")
	return result


func run_common_eyecatch(location: Dictionary, action: Dictionary, catalog) -> Dictionary:
	var pc := int(action.get("origin", {}).get("site", {}).get("offset", -1))
	if not EyeControl.matches_action(location, action):
		return _fail(pc, "ota_eyecatch_wrong_original_location")
	if _eye_variant != null:
		return _fail(pc, "ota_eyecatch_already_active")
	var serial := _serial
	_eye_variant = EyeVariant.new(action.args.eye_recipe)
	var result: Dictionary = await _eye_variant.play(_stage, catalog, action, location)
	if serial != _serial:
		return _fail(pc, "superseded")
	_eye_variant = null
	return result


func _initialize_surface() -> void:
	_surface = ColorRect.new()
	_surface.name = "OTAOriginalStage"
	_surface.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_surface.hide()
	_stage.add_child(_surface)
	_zoom = ZoomHistory.new(_surface)
	_stage.resized.connect(_layout)
	_stage.get_viewport().size_changed.connect(_layout)
	_stage.get_tree().process_frame.connect(_tick)
	_stage.tree_exiting.connect(_detach, CONNECT_ONE_SHOT)
	var shader := Shader.new()
	shader.code = COMPOSITE
	_mix = ShaderMaterial.new()
	_mix.shader = shader
	_surface.material = _mix
	for index in 2:
		var target := SubViewport.new()
		target.size = SIZE
		target.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_surface.add_child(target)
		_targets.append(target)
		var black := ColorRect.new()
		black.color = Color.BLACK
		target.add_child(black)
		black.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		var plane := Control.new()
		plane.size = Vector2(SIZE)
		plane.clip_contents = true
		target.add_child(plane)
		_page_roots.append(plane)
		var solid := ColorRect.new()
		solid.size = Vector2(SIZE)
		plane.add_child(solid)
		_solids.append(solid)
		var background := _texture_node(plane)
		_backgrounds.append(background)
		_hazes.append(null)
		var layers := Control.new()
		layers.mouse_filter = Control.MOUSE_FILTER_IGNORE
		plane.add_child(layers)
		_cast.append(layers)
		_actor_nodes.append({})
		_pages.append(_blank())
		_draw(index)
	_layout()
	_present()


func _activate() -> void:
	for target: SubViewport in _targets:
		target.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_surface.show()


func set_covered_by_movie(covered: bool) -> void:
	if _surface == null or not _surface.visible:
		return
	for target: SubViewport in _targets:
		target.render_target_update_mode = SubViewport.UPDATE_DISABLED if covered else SubViewport.UPDATE_ALWAYS


func _detach() -> void:
	var tree := _stage.get_tree()
	if tree != null and tree.process_frame.is_connected(_tick):
		tree.process_frame.disconnect(_tick)


func _layout() -> void:
	if _pages.size() != 2 or _stage.size.x <= 0 or _stage.size.y <= 0:
		return
	var previous := int(_job.get("outgoing", _front))
	var wide := HD.wide(_stage.size) or _covers_window(_incoming_page()) or _covers_window(previous)
	var canvas := Vector2(SIZE)
	var box: Rect2 = Rect2(Vector2.ZERO, _stage.size) if wide else _stage._scaled_rect(Rect2(Vector2.ZERO, canvas), canvas)
	_surface.position = box.position
	_surface.size = box.size

	# Use the same raster while displaying, blending or shifting an HD page.
	# Effects that compute a source-pixel kernel retain their original lattice.
	var grid := Vector2i((box.size * _stage.get_screen_transform().get_scale().abs()).round()) if wide else SIZE
	var native_kernel: bool = int(_job.get("kind", 0)) in range(4, 12)
	var detailed := _page_has_extra_detail(_incoming_page()) or (not _job.is_empty() and _page_has_extra_detail(previous))
	if HD.wide(_stage.size):
		# The kernels sample normalized page coordinates. Bound expensive
		# kernels close to the original height without changing aspect.
		grid = Vector2i(1072, 603) if native_kernel else HD.page_raster(_stage)
	elif not native_kernel and (wide or detailed):
		grid = _physical_grid(box.size)
	grid = grid.max(Vector2i.ONE)
	_mix.set_shader_parameter("preserve_detail", grid.x > SIZE.x or grid.y > SIZE.y)
	var factors := Vector2(grid) / canvas
	for index in 2:
		var cover := _covers_window(index)
		var zoom := maxf(factors.x, factors.y) if cover else minf(factors.x, factors.y)
		var key: String = _pages[index].background.get("asset_key", "")
		var align: Vector2 = COVER_ALIGNMENT[key] if cover else Vector2(0.5, 0.5)
		_targets[index].size = grid
		_targets[index].gui_snap_controls_to_pixels = not HD.wide(_stage.size)
		var plane := _page_roots[index]
		plane.clip_contents = not HD.wide(_stage.size)
		_cast[index].size = canvas
		_cast[index].clip_contents = not HD.wide(_stage.size)
		for actor: TextureRect in _actor_nodes[index].values():
			HD.page_actor(actor)
		plane.scale = Vector2.ONE * zoom
		plane.position = (Vector2(grid) - canvas * zoom) * align + StageOps.object_offset(_pages[index]) * zoom
		var field := HD.GATE if HD.wide(_stage.size) and not cover else HD.NORMAL
		_solids[index].position = field.position
		_solids[index].size = field.size
		_fit_background(index)
	# A cross can refer to either page. Wait for both projections before
	# copying the peer transform, including during a settings change.
	for index in 2:
		var page := _pages[index]
		var mode: String = page.get("pan",{}).get("mode","")
		if mode == NumericCamera.MODE or page.effects.has(NumericCamera.STOPPED):
			_numeric.paint(self, index)
		if mode == BackgroundCross.MODE:
			_background_cross.paint(self, index)


func _physical_grid(logical_box: Vector2) -> Vector2i:
	return Vector2i((logical_box * HD.Frame.density(_stage)).round())


func _fit_background(index: int) -> void:
	var page := _pages[index]
	var bg := _backgrounds[index]
	# Keep size and all camera tasks in original pixels. Only the visual
	# node's scale and position change, including while switching aspect.
	var native := Rect2(-Vector2(page.camera), bg.size)
	var crop: Rect2 = page.get("zoom_crop",Rect2())
	var trail: bool = page.get("pan",{}).get("mode") == Trail.MODE and bg.size == HD.PC
	if trail:
		native.position = Vector2.ZERO
	elif crop.has_area():
		native.position = -crop.position * HD.PC / crop.size
	elif page.has("adopted_background_box"):
		native.position = page.adopted_background_box.position
	if bg.has_meta(&"hd_projected"):
		bg.scale = Vector2.ONE
		bg.position = native.position
		bg.remove_meta(&"hd_projected")
	if bg.texture == null or not HD.wide(_stage.size) or _covers_window(index):
		HD.Sampling.request(bg, false)
		HD.matte(bg, false)
		return
	var box := HD.backdrop(page.background, native)
	if not HD.family(HD.key(page.background)).is_empty():
		if crop.has_area() and not trail:
			box = HD.zoomed(page.background, StageZoom.source_size(page, bg), crop)
		if page.has("object_quake"):
			# Use the maximum remaining amplitude to avoid rhythmic zoom
			# and gaps at the edge when the whole source page translates.
			var job: Dictionary = page.object_quake
			var axis := preload("res://system/visual_options.gd").offset(Vector2(job.axis).abs())
			if job.duration_ms > 0:
				axis *= 1.0 - clampf(job.elapsed_ms / float(job.duration_ms),0,1)
			var extra := axis * 2.0 / HD.GATE.size
			var factor := 1.0 + maxf(extra.x,extra.y)
			var pivot := HD.GATE.get_center()
			box = Rect2(pivot+(box.position-pivot)*factor,box.size*factor)
	if box != native and native.has_area():
		bg.scale = box.size / native.size
		bg.position = box.position
		bg.set_meta(&"hd_projected", true)
	HD.sample(bg, page.background, page.effects.is_empty() and not trail and not crop.has_area())
	HD.matte(bg, box.is_equal_approx(HD.NORMAL))


func _has_more_samples(node: TextureRect) -> bool:
	if node.texture == null or not node.visible or node.modulate.a <= 0.0:
		return false
	var raster := node.texture.get_size()
	if node.texture is PcMapped:
		raster = raster.max(node.texture.shared_extent)
	return raster.x > node.size.x or raster.y > node.size.y


func _page_has_extra_detail(index: int) -> bool:
	if _has_more_samples(_backgrounds[index]):
		return true
	for node: TextureRect in _actor_nodes[index].values():
		if _has_more_samples(node):
			return true
	return false


func _covers_window(index: int) -> bool:
	return COVER_ALIGNMENT.has(_pages[index].background.get("asset_key", ""))


func _texture_node(parent: Node) -> TextureRect:
	var node := TextureRect.new()
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_SCALE
	node.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(node)
	return node


func _blank() -> Dictionary:
	return {"background": {}, "color": Color.BLACK, "rows": {}, "effects": {}, "camera": Vector2.ZERO}


func _adopt_common_stage() -> void:
	var previous: Dictionary = _stage.snapshot()
	var surface_box := HD.safe(_stage.size)
	if surface_box.size.x <= 0.0 or surface_box.size.y <= 0.0:
		return
	var page := _blank()
	var background: Dictionary = previous.get("background", {}).get("asset", {})
	var common_bg: TextureRect = _stage.get("_background")
	if not background.is_empty() and _catalog.texture(background) != null:
		page.background = background.duplicate(true)
		var source_rect: Array = previous.background.get("args", {}).get("rect", [])
		if HD.wide(_stage.size) and source_rect.size() == 4:
			# The page must retain the native crop, never the display crop.
			var native: Rect2 = _stage._decode_rect(source_rect)
			page.camera = -native.position
			if native.size != _stage._vector(background.get("geometry", {}).get("native_size"), HD.PC):
				page["adopted_background_box"] = native
		else:
			page["adopted_background_box"] = _from_common_box(common_bg.get_rect(), surface_box)
	var live_rows: Dictionary = _stage.get("_sprite_nodes")
	for key: String in previous.get("layers", {}):
		if key not in ["0", "1", "2", "3", "4"] or not live_rows.has(key):
			continue
		var legacy: Dictionary = previous.layers[key]
		var node: TextureRect = live_rows[key]
		var rect := _from_common_box(node.get_rect(), surface_box)
		page.rows[key] = {"asset": legacy.asset.duplicate(true),
			"rect": [rect.position.x, rect.position.y, rect.size.x, rect.size.y],
			"origin": [rect.position.x, rect.position.y], "dimensions": [rect.size.x, rect.size.y],
			"anchor": [400, 600], "rank": 20000 - int(legacy.get("z", 0)),
			"opacity": legacy.get("opacity", 1.0), "dirty": true}
	_pages[_front] = page
	_draw(_front)
	_present()


func _from_common_box(world: Rect2, surface_box: Rect2) -> Rect2:
	var ratio := Vector2(SIZE) / surface_box.size
	return Rect2((world.position - surface_box.position) * ratio, world.size * ratio)


func _set_background(index: int, bg: Dictionary, color := Color.BLACK) -> void:
	var page := _pages[index]
	page.erase(WorkImage.KEY)
	_hazes[index] = null
	page.background = bg
	page[ActorAmbient.BACKGROUND_CLASS] = ActorAmbient.background_class(str(bg.get("asset_key", "")))
	page.color = color
	page.effects = {}
	page.camera = Vector2.ZERO
	page.erase("pan")
	page.erase("zoom_crop")
	page.erase("adopted_background_box")
	_draw(index)


func _resource(location: Dictionary, args: Dictionary, role: String) -> Dictionary:
	for candidate: Dictionary in args.get("resources", []):
		if candidate.get("role") != role or candidate.get("kind") != "image":
			continue
		var row: Dictionary = _catalog.find(location, {"asset_key": candidate.asset_key,
			"use_id": candidate.use_id, "site": candidate.site, "role": role}, "image", true)
		if row.get("status") == "staged":
			var asset: Dictionary = _catalog.descriptor(row)
			asset["asset_key"] = candidate.asset_key
			if _catalog.texture(asset) != null:
				return asset
	return {}


func _cockpit_texture(asset: Dictionary) -> Texture2D:
	var request: Variant = asset.get("image_selection_request")
	var native: Variant = asset.get("geometry", {}).get("native_size")
	if (not request is Dictionary or request.get("source") != "OTA" or request.get("scene") != "54_1"
			or request.get("site") != "tob:3856" or request.get("use_id") != 82595
			or request.get("role") != "background_image" or request.get("asset_key") != "ota:pic.lpk:yy_01.elg"
			or asset.get("asset_key") != request.get("asset_key") or asset.get("operation") != "file"
			or asset.get("files", {}).get("main") != COCKPIT_ORIGINAL
			or not native is Array or native.size() != 2 or native[0] != 800 or native[1] != 600):
		return null
	return _catalog.verified_picture_texture(COCKPIT_HD, COCKPIT_HD_SHA, COCKPIT_HD_BYTES, [1934, 1450])


func _draw(index: int) -> void:
	var page := _pages[index]
	_noise.paint(self, index)
	_solids[index].color = page.color
	var bg := _backgrounds[index]
	var cockpit := _cockpit_texture(page.background)
	_event_page(index)
	bg.texture = cockpit if cockpit != null else (
		null if page.background.is_empty() else _catalog.texture(page.background))
	bg.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR if cockpit != null or HD.wide(_stage.size) else CanvasItem.TEXTURE_FILTER_NEAREST
	bg.scale = Vector2.ONE
	bg.size = Vector2(SIZE)
	if bg.texture != null:
		# TOB camera offsets and page rectangles use original image units.
		bg.size = _stage._vector(page.background.get("geometry", {}).get("native_size"), bg.texture.get_size())
	bg.position = -page.camera
	if page.has("adopted_background_box"):
		bg.position = page.adopted_background_box.position
		bg.size = page.adopted_background_box.size
	bg.material = null
	_fit_background(index)
	_blur.paint(bg, page, index)
	if WorkImage.paint(bg, page):
		_fit_background(index)
		StageZoom.layout(self, index)
		_trail.paint(self, index)
		_numeric.paint(self, index)
		_background_cross.paint(self, index)
		_paint_rows(index)
		return
	StageZoom.layout(self, index)
	if page.effects.has("haze"):
		var state := _hazes[index].snapshot() if _hazes[index] != null else page.effects.haze as Dictionary
		var haze := Haze.new()
		haze.attach(bg, state)
		_hazes[index] = haze
	elif page.effects.has("filter37") and bg.texture != null:
		BackgroundFilter.paint(bg, page.effects.filter37, Vector2i(StageZoom.source_size(page, bg)))
	elif page.effects.has("grey_bars"):
		var shader := Shader.new()
		shader.code = SHADE
		var material := ShaderMaterial.new()
		material.shader = shader
		bg.material = material
	_trail.paint(self, index)
	_numeric.paint(self, index)
	_background_cross.paint(self, index)
	_paint_rows(index)
	if index == _front and _job.is_empty() and page.effects.is_empty():
		_event_page(index,true)


func _paint_rows(index: int) -> void:
	var rows := Foreground.draw_rows(_pages[index].rows)
	var nodes := _actor_nodes[index]
	for key: String in nodes.keys():
		if not rows.has(key):
			var retired: TextureRect = nodes[key]
			PortraitHooks.drop(retired)
			_cast[index].remove_child(retired)
			retired.queue_free()
			nodes.erase(key)
	var ordered: Array = rows.keys()
	ordered.sort_custom(func(a, b): return int(rows[a].get("rank", 20000)) > int(rows[b].get("rank", 20000)))
	for rank_index in ordered.size():
		var key: String = ordered[rank_index]
		var row: Dictionary = rows[key]
		var raw_row: Dictionary = _pages[index].rows.get(key, {})
		var asset: Dictionary = row.get("asset", {})
		var original_pixels: bool = raw_row.has(ActorAmbient.AMBIENT_STYLE) or not raw_row.get("actor_tone", {}).is_empty()
		var image: Texture2D = ActorStyle.original_bitmap(_catalog, asset) if raw_row.has("actor_blur_radius") \
			else _catalog.texture(asset, {"pc_original_pixels": original_pixels})
		var node: TextureRect = nodes.get(key)
		if node == null:
			node = _texture_node(_cast[index])
			nodes[key] = node
		if image != null:
			image = ActorAmbient.texture_for_row(image, raw_row)
			image = ActorStyle.texture_for_row(image, raw_row)
		var previous := PortraitHooks.Pages.previous(node) if node.texture != image else {}
		if not previous.is_empty():
			PortraitHooks.Pages.cancel(node)
		node.texture = image
		var request: Variant = asset.get("image_selection_request")
		var physical_key: String = asset.get("files", {}).get("main", "")
		var direct_hd: bool = image!=null and image.get_script()==PcMapped and request is Dictionary \
			and (OtaBan.matches(request, physical_key.get_file().get_basename()) or image.shared_extent.x>0.0)
		node.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR if direct_hd or HD.wide(_stage.size) else CanvasItem.TEXTURE_FILTER_NEAREST
		if image == null:
			PortraitHooks.drop(node,false)
			continue
		var rect: Array = row.get("rect", [0, 0, image.get_width(), image.get_height()])
		node.position = Vector2(rect[0], rect[1])
		node.size = Vector2(rect[2], rect[3])
		HD.page_actor(node)
		Foreground.apply_render_transform(node, _pages[index].rows.get(key, {}))
		node.modulate.a = float(row.get("opacity", 1.0))
		StageOps.paint_actor_tone(node, _pages[index].rows.get(key, {}))
		_actor_row(index,key,node,asset,raw_row,previous)
		if node.get_index() != rank_index:
			_cast[index].move_child(node, rank_index)
	if index == _front and _job.is_empty():
		_layout()


func _transition(milliseconds: float, kind: int, rule: Dictionary = {}, softness := 0.0,
	style := Vector3i.ZERO, defer_swap := false) -> void:
	if not _job.is_empty():
		_complete_display()
	var outgoing := _front
	var incoming := 1 - outgoing
	if not defer_swap or milliseconds <= 0.0:
		_front = incoming
	if milliseconds <= 0.0:
		_present()
		return
	_job = {"duration": milliseconds / 1000.0, "elapsed": 0.0, "kind": kind, "rule": rule,
		"softness": softness, "style": style, "outgoing": outgoing}
	if defer_swap:
		_job["incoming"] = incoming
	_present()


func _complete_display() -> void:
	if _job.is_empty():
		return
	if _job.kind == StageOps.DISPLAY_ZOOMFLIP_HISTORY:
		_zoom.reset()
		_mix.set_shader_parameter("zoom_texture", null)
	_advance_wave(1.0)
	_release_wave()
	_front = _incoming_page()
	_job.clear()
	_present()


func _present() -> void:
	_layout()
	_mix.set_shader_parameter("outgoing", _targets[int(_job.get("outgoing", _front))].get_texture())
	_mix.set_shader_parameter("incoming", _targets[_incoming_page()].get_texture())
	_mix.set_shader_parameter("transition", _job.get("kind", 0))
	_mix.set_shader_parameter("ota_style_args", _job.get("style", Vector3i.ZERO))
	if _job.get("kind") == StageDisplay.WAVE and _wave_words == null:
		_wave_words = StageDisplay.cosine_texture()
		_mix.set_shader_parameter("ota_cosine_words", _wave_words)
	_mix.set_shader_parameter("softness", _job.get("softness", 0.0))
	var rule: Dictionary = _job.get("rule", {})
	_mix.set_shader_parameter("rule_map", null if rule.is_empty() else _catalog.texture(rule))
	_present_phase()
	for index in 2:
		_event_page(index,index == _front and _job.is_empty() and _pages[index].effects.is_empty())
	_actor_page()


func _present_phase() -> void:
	var phase := _display_phase()
	if not _scene_pairs.is_empty() or _scene_pending:
		_advance_wave(phase)
	_mix.set_shader_parameter("phase", phase)
	if _job.get("kind") == StageOps.DISPLAY_ZOOMFLIP_HISTORY:
		var frame := _zoom.sample(phase, _targets[int(_job.outgoing)].get_texture(), _targets[_incoming_page()].get_texture())
		_mix.set_shader_parameter("zoom_texture", frame)


func _incoming_page() -> int:
	return int(_job.get("incoming", _front))


func _display_phase() -> float:
	return 1.0 if _job.is_empty() else floorf(float(_job.elapsed) * 1000.0 + 0.0001) / (float(_job.duration) * 1000.0)


func _present_quake() -> void:
	_layout()
	if _quake == null or not preload("res://system/visual_options.gd").shake:
		_mix.set_shader_parameter("quake_history", 0)
		_mix.set_shader_parameter("quake_black_border", false)
		return
	var shifts := _quake.history()
	_mix.set_shader_parameter("quake_black_border", _quake.black_border)
	_mix.set_shader_parameter("quake_history", mini(shifts.size(), Quake.MAX_VISIBLE_HISTORY))
	shifts.resize(Quake.MAX_VISIBLE_HISTORY)
	_mix.set_shader_parameter("quake_shifts", shifts)


func _tick() -> void:
	if _paused or _surface == null or not _surface.visible:
		return
	var delta := _stage.get_process_delta_time()
	ActorStyle.release_tasks(_pages)
	if not StageOps.tick_object_quakes(_pages, delta * 1000.0).is_empty():
		_layout()
	if _quake != null:
		if not _quake.tick(delta * 1000.0):
			_quake = null
		_present_quake()
	for index in 2:
		var haze: Haze = _hazes[index]
		if haze != null and not haze.tick(delta):
			_clear_distortion(index)
			_draw(index)
	_camera.tick(self, delta)
	StageZoom.tick(self, delta)
	_trail.tick(self, delta)
	_numeric.tick(self, delta)
	_background_cross.tick(self, delta)
	for index: int in Foreground.tick(_pages, delta * 1000.0):
		_paint_rows(index)
	_opening_ops.tick(self, delta)
	_particles.tick(self, delta)
	_noise.tick(self)
	if _job.is_empty():
		return
	_job.elapsed += delta
	if _job.elapsed >= _job.duration:
		_complete_display()
	else:
		_present_phase()


func _wait_display(pc: int, allow_input: bool) -> Dictionary:
	var serial := _serial
	_display_waiting = allow_input
	_skip_display = false
	await _stage.get_tree().process_frame
	while serial == _serial and (not _job.is_empty() or _quake != null):
		if _skip_display:
			_complete_display()
			_quake = null
			_present_quake()
			await _stage.get_tree().process_frame
			break
		await _stage.get_tree().process_frame
	if serial != _serial:
		return _fail(pc, "superseded")
	_display_waiting = false
	return _ok(pc, "complete")


func _wait_object_effect(pc: int, values: Array, fast: bool) -> Dictionary:
	if values != [null, 1]:
		return _fail(pc, "ota_original_object_effect_wait_arguments")
	var index := _front
	var job: Dictionary = _pages[index].get("object_quake", {})
	if job.is_empty():
		return _ok(pc, "complete").merged({"page": index, "waited": false})
	if job.get("duration_ms") == 0:
		_pages[index].erase("object_quake")
		_layout()
		return _ok(pc, "complete").merged({"page": index, "waited": false, "retired_persistent": true})
	var serial := _serial
	_row_waiting = true
	_skip_row = fast
	var interrupted := false
	while serial == _serial and _pages[index].has("object_quake"):
		await _stage.get_tree().process_frame
		if serial == _serial and _skip_row:
			interrupted = _pages[index].erase("object_quake")
			_layout()
			break
	if serial != _serial:
		return _fail(pc, "superseded")
	_row_waiting = false
	_skip_row = false
	return _ok(pc, "complete").merged({"page": index, "waited": true, "interrupted": interrupted})


func request_input(event: InputEvent) -> bool:
	if _eye_variant != null and _eye_variant.request_input(event):
		return true
	if _eye != null and _eye.request_input(event):
		return true
	if not _paused and _camera.request_input(event):
		return true
	if _paused or not (_display_waiting or _row_waiting) or event.is_canceled() or event.is_echo() or not event.is_pressed():
		return false
	var key := event as InputEventKey
	var mouse := event as InputEventMouseButton
	var confirm := (key != null and key.keycode in [KEY_ENTER, KEY_KP_ENTER]) \
		or (mouse != null and mouse.button_index == MOUSE_BUTTON_LEFT)
	if confirm:
		_skip_display = _display_waiting
		_skip_row = _row_waiting
	return confirm


func set_paused(paused: bool) -> void:
	_paused = paused
	if _eye != null:
		_eye.set_paused(paused)
	if _eye_variant != null:
		_eye_variant.set_paused(paused)


func set_effects_enabled(enabled: bool) -> void:
	_effects_enabled = enabled


func clear() -> void:
	PortraitHooks.release_scene(_scene_pairs)
	_scene_pending=false
	_scene_changed=false
	_serial += 1
	_display_waiting = false
	_skip_display = false
	_row_waiting = false
	_skip_row = false
	if _eye != null:
		_eye.cancel()
	if _eye_variant != null:
		_eye_variant.cancel()
		_eye_variant = null
	_camera.clear()
	_opening_ops.clear()
	_particles.clear()
	_trail.clear()
	_actor_light.clear()
	_job.clear()
	_quake = null
	if _surface != null:
		_zoom.reset()
		_mix.set_shader_parameter("zoom_texture", null)
		_present_quake()
		_surface.hide()
		for target: SubViewport in _targets:
			target.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_front = 0
		for index in 2:
			_pages[index] = _blank()
			_hazes[index] = null
			_draw(index)
		_present()


func leave() -> void:
	if _surface != null and _surface.visible:
		clear()


func snapshot() -> Dictionary:
	if _surface == null or not _surface.visible:
		return {}
	var prepared := _pages.duplicate(true)
	for index in 2:
		if _hazes[index] != null:
			prepared[index].effects.haze = _hazes[index].snapshot()
	return {"schema": 2, "front": _front, "pages": prepared, "display": _job.duplicate(true),
		"quake": {} if _quake == null else _quake.snapshot(), "opening_ops": _opening_ops.snapshot(),
		"particles": _particles.snapshot(), "actor_light": _actor_light.duplicate(true),
		"foreground_order_revision": 1}


func restore(value: Dictionary, catalog, source_reference: Dictionary = {}) -> void:
	clear()
	if value.get("schema") not in [1, 2] or not value.get("pages") is Array or value.pages.size() != 2 \
			or value.get("front") not in [0, 1] or not value.get("display") is Dictionary:
		return
	_catalog = catalog
	if _surface == null:
		_initialize_surface()
	_pages.assign(value.pages.duplicate(true))
	for index in 2:
		var page: Dictionary = _pages[index]
		if not page.get("background", {}).is_empty():
			page["background"] = _catalog.restore_picture_asset(page["background"], "background_image", "OTA")
			if source_reference.get("source") == "OTA":
				page["background"] = _catalog.restore_platform_snapshot(page["background"], "OTA", "ota_saved_page_background")
				page["background"] = BackgroundRestore.restore(_catalog, page["background"], source_reference)
		for key: String in page.get("rows", {}):
			var row: Dictionary = page.rows[key]
			var peer: Dictionary = value.pages[1-index].get("rows",{}).get(key,{})
			if row.get("asset") is Dictionary:
				row["asset"] = _catalog.restore_ota_foreground(row["asset"], row, source_reference, peer, int(key) if key.is_valid_int() else -1)
				row["asset"] = InheritedForeground.restore(_catalog, row, source_reference)
	if value.get("foreground_order_revision", 0) == 0:
		for page: Dictionary in _pages:
			Foreground.restore_legacy_order(page.rows)
	_actor_light = value.get("actor_light", {}).duplicate(true)
	_front = int(value.front)
	_job = value.display.duplicate(true)
	var quake: Dictionary = value.get("quake", {})
	if not quake.is_empty():
		_quake = Quake.new(0, 0, 0)
		_quake.restore(quake)
		_present_quake()
	if value.schema == 1 and not _job.is_empty():
		_job["outgoing"] = _front
		_front = 1 - _front
	for index in 2:
		_draw(index)
	var opening: Variant = value.get("opening_ops", {})
	if opening is Dictionary and not _opening_ops.restore(self, opening, _catalog):
		push_warning("OTA opening effects snapshot is unavailable.")
	if value.has("particles") and not _particles.restore(self, value.particles, _catalog, _effects_enabled):
		push_warning("OTA attached particles snapshot is unavailable.")
	_present()
	_activate()


func _page(value: Variant) -> int:
	return 1 - _front if value == 1 else _front


func _values(parameters: Variant) -> Array:
	if not parameters is Array:
		return []
	var values := []
	for arg: Dictionary in parameters:
		values.append(int(arg.signed) if arg.has("signed") else arg.get("decoded"))
	return values


func _rgb(value: int) -> Color:
	return Color(float(value >> 16 & 255) / 255.0, float(value >> 8 & 255) / 255.0, float(value & 255) / 255.0)


func _ok(site: int, status: String) -> Dictionary:
	return {"ok": true, "status": status, "site": site}


func _fail(site: int, reason: String) -> Dictionary:
	return {"ok": false, "status": reason, "reason": reason, "site": site}

func _event_page(index: int, show_event := false) -> void:
	StoryEvents.display(_stage,_backgrounds[index],_pages[index].background if show_event else {},{})


func _portrait_rows(index: int) -> Dictionary:
	var result := {}
	var displayed := Foreground.draw_rows(_pages[index].rows)
	for key: String in _actor_nodes[index]:
		var node: TextureRect = _actor_nodes[index][key]
		var raw: Dictionary = _pages[index].rows.get(key,{})
		if node.texture and not raw.has(ActorAmbient.AMBIENT_STYLE) and not raw.has("actor_blur_radius") \
				and raw.get("actor_tone",{}).is_empty():
			result[key] = {"node":node,"asset":displayed.get(key,{}).get("asset",{})}
	return result


func _actor_page() -> void:
	var incoming := _incoming_page()
	var current := _portrait_rows(incoming)
	var old := _portrait_rows(1-incoming)
	_prepare_wave(old,current)
	for pair: Array in _scene_pairs.values():
		old.erase(pair[0].key)
		current.erase(pair[1].key)
	var before := {}
	for key: String in old:
		var node: TextureRect = old[key].node
		if node.has_meta(PortraitHooks.META):
			before[key] = PortraitHooks.Pages.previous(node)
			PortraitHooks.drop(node,true)
		elif _job.is_empty():
			PortraitHooks.Pages.cancel(node)
	PortraitHooks.publish_rows(_stage,current,before,"ota",null,_surface,not _job.is_empty())
	if not _job.is_empty():
		PortraitHooks.mirror_rows(_stage,old,current)


func _actor_row(index: int, key: String, node: TextureRect, asset: Dictionary, raw: Dictionary, previous: Dictionary) -> void:
	for pair: Array in _scene_pairs.values():
		if node == pair[0].node or node == pair[1].node:
			return
	if index == _incoming_page() and not raw.has(ActorAmbient.AMBIENT_STYLE) \
			and not raw.has("actor_blur_radius") and raw.get("actor_tone",{}).is_empty():
		PortraitHooks.publish_rows(_stage,{key:{"node":node,"asset":asset}},{key:previous},"ota",null,_surface)
	elif node.has_meta(PortraitHooks.META):
		PortraitHooks.drop(node,false)


# An authored wave reads the same displaced pixel from both native pages.
# The actor changes with those pages, retaining the native layer order.
var _scene_pairs := {}
var _scene_changed := false
var _scene_pending := false


func _prepare_wave(old: Dictionary, current: Dictionary) -> void:
	if _job.get("kind") != StageDisplay.WAVE or not _scene_pairs.is_empty():
		return
	if old.size() != _actor_nodes[1-_incoming_page()].size() or current.size() != _actor_nodes[_incoming_page()].size():
		return
	var context := PortraitHooks.Motion.stock_context(_stage)
	_scene_pending = context.is_empty()
	if _scene_pending:
		return
	_scene_pairs=PortraitHooks.scene_pairs(context,old,current,true)
	_scene_changed=_display_phase()>=0.5
	for pair: Array in _scene_pairs.values():
		PortraitHooks.scene_actor(_stage,pair,"ota",_surface,_scene_changed)


func _advance_wave(phase: float) -> void:
	if _scene_pending and not _job.is_empty():
		var incoming := _incoming_page()
		_prepare_wave(_portrait_rows(1-incoming),_portrait_rows(incoming))
	if phase >= 0.5 and not _scene_changed and not _scene_pairs.is_empty():
		_scene_changed=true
		for pair: Array in _scene_pairs.values():
			PortraitHooks.scene_actor(_stage,pair,"ota",_surface,true)


func _release_wave() -> void:
	_scene_pending=false
	_scene_changed=false
	for pair: Array in _scene_pairs.values():
		if is_instance_valid(pair[0].node):
			PortraitHooks.drop(pair[0].node,false)
	_scene_pairs.clear()
