extends RefCounted
## Two verified original page banks with R24's noise, actor and quake devices.

const Visual := preload("res://formal/otr_visual_dispatcher.gd")
const Portrait := preload("res://formal/otr_portrait_model.gd")
const Motion := preload("res://formal/ota_foreground_rows.gd")
const Quake := preload("res://formal/ota_stage_screen_quake.gd")
const NoiseShader := preload("res://formal/ota_stage_noise.gd")
const PICTURES_SHA := "63eaa4f0da7ac9b36afa6e68367899d80aa086b0ce4e33396ffa51e98cc7498b"
const SCENE := "s03_24.tob"
const ACTOR_KEY := "0:3"
const CANVAS := Vector2(800, 600)
const NOISE_SIZE := 480000
const NOISE_PERIOD := 100
const NOISY_TRANSITION := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D old_page : filter_linear, repeat_disable;
uniform sampler2D new_page : filter_linear, repeat_disable;
uniform sampler2D old_actors : filter_linear, repeat_disable;
uniform sampler2D new_actors : filter_linear, repeat_disable;
uniform sampler2D noise_pixels : filter_nearest, repeat_disable;
uniform vec2 alpha_pair;
uniform ivec2 offset_pair;
uniform float phase;
void fragment(){
	ivec2 q = min(ivec2(UV * vec2(800.0,600.0)),ivec2(799,599));
	int at = q.y * 800 + q.x;
	int oa = (at + offset_pair.x) % 480000;
	int ob = (at + offset_pair.y) % 480000;
	vec3 a = mix(texture(old_page,UV).rgb, texelFetch(noise_pixels,ivec2(oa % 800,oa / 800),0).rgb,alpha_pair.x);
	vec3 b = mix(texture(new_page,UV).rgb, texelFetch(noise_pixels,ivec2(ob % 800,ob / 800),0).rgb,alpha_pair.y);
	vec4 fa = texture(old_actors,UV);
	vec4 fb = texture(new_actors,UV);
	a = mix(a,fa.rgb,fa.a);
	b = mix(b,fb.rgb,fb.a);
	COLOR = vec4(mix(a,b,phase),1.0);
}
"""

var _stage
var _catalog
var _visual
var _owner: Dictionary = {}
var _pins: Dictionary = {}
var _noise_pages: Array[Dictionary] = [{}, {}]
var _noise_node: TextureRect
var _noise_texture: Texture2D
var _noise_rng := RandomNumberGenerator.new()
var _motion_pages := [{"rows": {}}, {"rows": {}}]
var _quake
var _quake_shift := Vector2.ZERO
var _last_ms := -1
var _last_transition := -1
var _cross_noise: ShaderMaterial
var _noise_texture_site := -1
var _motion_sites := [-1, -1]
var _resume_pages: Array[Dictionary] = []


func bind(stage, catalog, path: String, cursor: Dictionary) -> bool:
	if not _owner.is_empty() or not _context_valid(cursor) or not _load_pins(path, catalog):
		return false
	_stage = stage
	_catalog = catalog
	_visual = Visual.new(stage, Portrait.new(), catalog)
	if not _visual.bind_live_visible(cursor).get("ok", false):
		return false
	_owner = cursor.duplicate(true)
	_noise_rng.randomize()
	_stage.resized.connect(_layout_noise)
	return true


func _load_pins(path: String, catalog) -> bool:
	if FileAccess.get_sha256(path) != PICTURES_SHA:
		return false
	var proof: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not proof is Dictionary or proof.get("schema") != "wingless-r24-picture-donor-evidence/1" \
			or proof.get("rows", []).size() != 7 or catalog.picture_library_status() != "active":
		return false
	for pin: Dictionary in proof.rows:
		_pins[int(str(pin.request.site).get_slice("@", 1))] = pin
	return true


func dispatch(record: Dictionary, cursor: Dictionary, now: int, settings: Dictionary) -> Dictionary:
	if (not _same_owner(cursor) or record.get("sha256") != cursor.get("record_sha256")
			or record.get("pc") != cursor.get("source_pc") or not settings.get("effects_enabled") is bool
			or not settings.get("source_skip_latched") is bool or not settings.get("actor_animation_enabled") is bool
			or not settings.get("pump_ok") is bool or settings.pump_ok != true):
		return _error("r24_original_visual_owner_or_settings")
	var state := tick(now, cursor)
	if state.get("ok") != true:
		return state
	var pc: int = int(record.pc)
	var op: int = int(record.op)
	var args: Array = record.args.map(func(word: Variant) -> Variant:
		return int(word) if word is float and is_finite(word) and floorf(word) == word else word)
	var row := {"scene": SCENE, "source_condition": {"kind": "always"}, "source_operand_values": args,
		"origin_site": {"start": pc, "sha256": record.sha256, "native": "op%d" % op}}
	var device_settings := settings.duplicate(true)
	if not device_settings.effects_enabled:
		device_settings["source_skip_latched"] = true
	var ctx := cursor.merged({"source_now_ms": now, "source_settings": device_settings}, true)
	var page: int = _visual.model.physical(0)
	var spare: int = _visual.model.physical(1)
	match op:
		35, 73, 102:
			var image := _image(pc, cursor, str(_pins.get(pc, {}).get("request", {}).get("role", "")))
			if image.is_empty():
				return _error("r24_original_texture_unavailable")
			if op == 35:
				row["bindings"] = {image.asset_key: image}
				row["source_resources"] = [{"asset_key": image.asset_key, "role": "background_image"}]
				return _visual.run(row, ctx)
			if op == 73:
				if args != [3, "CHR\\CIN048.ELG", 0, 1, null]:
					return _error("r24_original_actor_wire")
				# The original non-character CIN record uses the untouched ELG anchor.
				return _visual.portrait.load_actor(spare, 3, 0, image, args[1], 0)
			var prepared: Dictionary = _visual.model.prepare_background(ctx, 1, image, _visual._background_args(image))
			if not prepared.ok:
				return prepared
			var cleared: Dictionary = _visual.model.clear_actors(ctx, 1)
			if not cleared.ok:
				return cleared
			_noise_pages[spare] = {}
			return _visual.render.submit(row, ctx, now, device_settings, _catalog)
		59:
			if args.size() != 4 or args.slice(1) != [0, 1, 1] or int(args[0]) not in [128, 64, 32, 16]:
				return _error("r24_noise_recipe")
			if settings.effects_enabled:
				var use := _image(pc, cursor, "noise_texture")
				if use.is_empty():
					return _error("r24_original_noise_texture_unavailable")
				_noise_texture = _catalog.texture(use)
				if _noise_texture == null or _noise_texture.get_size() != CANVAS:
					return _error("r24_original_noise_geometry")
				_noise_texture_site = pc
			_noise_pages[spare] = {"alpha": int(args[0]), "enabled": settings.effects_enabled,
				"offset": _noise_rng.randi_range(0, NOISE_SIZE - 1), "next": now + NOISE_PERIOD}
			return _ok("r24_noise_registered", {"page": spare, "opacity": int(args[0]), "period_ms": NOISE_PERIOD})
		64:
			if args.size() != 3 or args[0] not in [0, 1] or args.slice(1) != [1, null]:
				return _error("r24_noise_retirement_wire")
			var retired: int = _visual.model.physical(int(args[0]))
			_noise_pages[retired].clear()
			_refresh_noise()
			return _ok("r24_noise_retired", {"page": retired})
		81:
			return _new_motion(pc, page, args, settings)
		85:
			var actor: Dictionary = _motion_pages[page].rows.get("3", {})
			if actor.has("job") and (actor.job.get("repeat", false) or settings.source_skip_latched):
				_finish_motion(page)
			return _ok("r24_actor_wait", {"busy": actor.has("job")})
		86:
			_finish_motion(page)
			return _ok("r24_source_actor_finished")
		90:
			# Native op90 copies the settled background/actor image. Persistent
			# tasks keep their distinct physical owners until op59 or op64.
			return _visual.run(row, ctx)
		91:
			if _quake != null and settings.source_skip_latched:
				_stop_quake()
			return _ok("r24_original_display_wait", {"busy": _quake != null or not _visual.render.active.is_empty()})
		106:
			if args != [30, 30, 500, null, null, 1]:
				return _error("r24_original_quake_wire")
			_finish_motion(0)
			_finish_motion(1)
			if not settings.source_skip_latched and settings.effects_enabled:
				_quake = Quake.new(_noise_rng.randi(), 30, 500, 30)
			return _ok("r24_original_quake_registered", {"duration_ms": 500, "active": _quake != null})
		_:
			var result: Dictionary = _visual.run(row, ctx)
			if result.get("ok") == true and op == 93:
				_refresh_noise()
				if _clock_visual_failed():
					return _error("r24_original_noise_cross_layer_unavailable")
			return result


func tick(now: int, cursor: Dictionary) -> Dictionary:
	if not _same_owner(cursor) or now < _last_ms:
		return _error("r24_stage_clock_or_owner")
	var dt := 0 if _last_ms < 0 else now - _last_ms
	_last_ms = now
	for effect: Dictionary in _noise_pages:
		while effect.get("enabled", false) and now >= int(effect.next):
			effect.offset = _noise_rng.randi_range(0, NOISE_SIZE - 1)
			effect.next += NOISE_PERIOD
	var state: Dictionary = _visual.tick(now, cursor)
	if not state.ok:
		return state
	for index: int in Motion.tick(_motion_pages, float(dt)):
		_draw_motion(index)
	if _quake != null:
		if _quake.tick(float(dt)):
			var box: Rect2 = _stage._scaled_rect(Rect2(Vector2.ZERO, CANVAS), CANVAS)
			_set_quake(Vector2(_quake.offset) * box.size / CANVAS)
		else:
			_stop_quake()
	_refresh_noise()
	return state


func _new_motion(pc: int, page: int, args: Array, settings: Dictionary) -> Dictionary:
	var plan: Dictionary = Motion._opening_actor_plan(args)
	var a: Dictionary = _visual.portrait.slot_state(page, 0, 3)
	if plan.is_empty() or a.get("asset", {}).get("asset_key") != "OTR:chr.lpk:cin048.elg" or page != _visual.model.visible_front:
		return _error("r24_original_cin048_motion_unbound")
	_finish_motion(page)
	var rows: Dictionary = _motion_pages[page].rows
	if not rows.has("3"):
		rows["3"] = {"name": "CIN048.ELG", "bitmap_identity": str(a.visual_id), "asset": a.asset,
			"origin": [int(a.origin.x), int(a.origin.y)], "dimensions": [int(a.size.x),int(a.size.y)],
			"rect": [int(a.position.x), int(a.position.y), int(a.size.x),int(a.size.y)], "opacity": float(a.alpha) / 255.0}
	var result: Dictionary = Motion._opening_actor_motion(rows, page, pc, plan, {
		"foreground_motion_enabled": settings.actor_animation_enabled, "initial_fast": settings.source_skip_latched})
	if result.get("ok") == true and rows.has("3"):
		_motion_sites[page] = pc
	_draw_motion(page)
	return result


func _finish_motion(page: int) -> void:
	var rows: Dictionary = _motion_pages[page].rows
	var row: Dictionary = rows.get("3", {})
	if row.has("job"):
		Motion.cancel_at_end(rows, 3, row)
		_draw_motion(page)


func _draw_motion(page: int) -> void:
	if page != _visual.model.visible_front:
		return
	var row: Dictionary = _motion_pages[page].rows.get("3", {})
	var node: TextureRect = _stage._sprite_nodes.get(ACTOR_KEY)
	if row.is_empty() or not is_instance_valid(node):
		return
	var r: Array = row.rect
	var box: Rect2 = _stage._scaled_rect(Rect2(float(r[0]),float(r[1]),float(r[2]),float(r[3])), CANVAS)
	node.position = box.position
	node.size = box.size
	node.modulate.a = float(row.opacity)
	var native: Dictionary = row.get("actor_transform", {})
	var zoom: float = native.get("zoom", 1.0)
	node.pivot_offset = (Vector2(400,600) - Vector2(float(row.origin[0]),float(row.origin[1]))) * box.size / Vector2(float(r[2]),float(r[3]))
	node.position += (zoom - 1.0) * node.pivot_offset
	node.rotation = -TAU * float(native.get("rotation_steps", 0)) / 512.0
	node.scale = Vector2(zoom,zoom)


func _image(pc: int, cursor: Dictionary, role: String) -> Dictionary:
	var pin: Dictionary = _pins.get(pc, {})
	var request: Dictionary = pin.get("request", {})
	if pin.is_empty() or pin.get("source_record_sha256") != cursor.get("record_sha256") or request.get("source") != "OTR" \
			or request.get("scene") != SCENE or request.get("role") != role or request.get("site") != "%s@%d" % [SCENE,pc]:
		return {}
	var donor: Dictionary = pin.existing_donor
	var image: Dictionary = _catalog.picture_selection(donor.request, {"original_site_admitted": true})
	if image.get("rendition", {}).get("parts", []) != [donor.part] or _catalog.picture_selection_texture(image) == null:
		return {}
	var digest: String = donor.part.sha256
	return {"asset_key": request.asset_key, "operation": "file", "files": {"main": "res://media/%s/%s.png" % [digest.left(2),digest]},
		"geometry": {"native_size": pin.native_size, "native_origin": pin.native_origin,
			"native_bindings": {"anchor": {"x": pin.native_origin[0], "y": pin.native_origin[1]}}}}


func _refresh_noise() -> void:
	var effect: Dictionary = _noise_pages[_visual.model.visible_front]
	var active: Dictionary = _visual.render.active
	if _noise_texture != null and not active.is_empty() and active.recipe.source_native == "op93":
		if int(active.owner) != _last_transition:
			_last_transition = int(active.owner)
			var prior := _split_frame(active.old_frame)
			var following := _split_frame(active.new_frame)
			if prior.is_empty() or following.is_empty():
				_cross_noise = null
				return
			_cross_noise = ShaderMaterial.new()
			var shader := Shader.new()
			shader.code = NOISY_TRANSITION
			_cross_noise.shader = shader
			_cross_noise.set_shader_parameter("old_page", prior.background)
			_cross_noise.set_shader_parameter("new_page", following.background)
			_cross_noise.set_shader_parameter("old_actors", prior.actors)
			_cross_noise.set_shader_parameter("new_actors", following.actors)
			_cross_noise.set_shader_parameter("noise_pixels", _noise_texture)
			_visual.render.overlay.material = _cross_noise
			_visual.render.material = _cross_noise
		if _cross_noise == null:
			return
		var incoming: Dictionary = _noise_pages[_visual.model.logical_front]
		_cross_noise.set_shader_parameter("alpha_pair", Vector2(_opacity(effect),_opacity(incoming)))
		_cross_noise.set_shader_parameter("offset_pair", Vector2i(int(effect.get("offset",0)),int(incoming.get("offset",0))))
		if is_instance_valid(_noise_node):
			_noise_node.hide()
		return
	if not effect.get("enabled",false) or _noise_texture == null:
		if is_instance_valid(_noise_node):
			_noise_node.hide()
		return
	if not is_instance_valid(_noise_node):
		_noise_node = TextureRect.new()
		_noise_node.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_noise_node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		var shader := Shader.new()
		shader.code = NoiseShader.SHADER
		var material := ShaderMaterial.new()
		material.shader = shader
		_noise_node.material = material
		_stage.add_child(_noise_node)
		_stage.move_child(_noise_node, _stage._layers.get_index())
	_noise_node.texture = _noise_texture
	_noise_node.material.set_shader_parameter("first", int(effect.offset))
	_noise_node.material.set_shader_parameter("opacity", _opacity(effect))
	_layout_noise()
	_noise_node.show()


func _split_frame(frame: Dictionary) -> Dictionary:
	var background: Image = _visual.render.preview._compose({"background": frame.background, "layers": {}}, _catalog)
	if background == null:
		return {}
	var actors := Image.create_empty(800,600,false,Image.FORMAT_RGBA8)
	var layers: Array = frame.layers.values()
	layers.sort_custom(func(a: Dictionary,b: Dictionary) -> bool: return int(a.get("z",0)) < int(b.get("z",0)))
	for layer: Dictionary in layers:
		if not _visual.render.preview._paint(actors,layer.asset,layer,_catalog,false):
			return {}
	return {"background": ImageTexture.create_from_image(background), "actors": ImageTexture.create_from_image(actors)}


func _clock_visual_failed() -> bool:
	return _noise_texture != null and not _visual.render.active.is_empty() and _cross_noise == null


func _layout_noise() -> void:
	if is_instance_valid(_noise_node):
		var rect: Rect2 = _stage._scaled_rect(Rect2(Vector2.ZERO,CANVAS),CANVAS)
		_noise_node.position = rect.position
		_noise_node.size = rect.size


func _opacity(effect: Dictionary) -> float:
	return float(effect.get("alpha", 0)) / 255.0 if effect.get("enabled",false) else 0.0


func _set_quake(value: Vector2) -> void:
	value = preload("res://system/visual_options.gd").offset(value)
	var change := value - _quake_shift
	_quake_shift = value
	_stage._background.position += change
	_stage._layers.position += change


func _stop_quake() -> void:
	_set_quake(Vector2.ZERO)
	_quake = null


func retire() -> void:
	if _owner.is_empty():
		return
	_stop_quake()
	_stage.resized.disconnect(_layout_noise)
	if is_instance_valid(_noise_node):
		_noise_node.queue_free()
	_visual.retire()
	_owner.clear()
	_pins.clear()


func capture_reading() -> Dictionary:
	if _owner.is_empty() or _quake != null or _last_ms < 0:
		return {}
	return {"pages":_visual.model.checkpoint(), "transition":_visual.render.active.duplicate(true),
		"motion":_motion_pages.duplicate(true), "motion_sites":_motion_sites.duplicate(),
		"noise":_noise_pages.duplicate(true), "noise_site":_noise_texture_site, "rng":_noise_rng.state,
		"last_ms":_last_ms}


func prepare_reading(stage, catalog, path: String, saved: Dictionary, live_stage: Dictionary,
		source, cursor: Dictionary, now: float) -> bool:
	if not _load_pins(path, catalog) or not saved.get("pages") is Dictionary or not saved.get("transition") is Dictionary:
		return false
	var pin: Dictionary = saved.pages.duplicate(true)
	var expected_sequence := 1
	for finished_pc: int in [1586,2005,2499,6445]:
		if finished_pc < cursor.source_pc:
			expected_sequence += 1
	if not pin.get("scope") is Dictionary or not _reading_owner(pin.scope, cursor) \
			or pin.scope.get("source_pc") != 146 or pin.scope.get("record_sha256") != source._records[146].sha256 \
			or not pin.get("pages") is Array or pin.pages.size() != 2 or not pin.get("transition") is Dictionary:
		return false
	if not pin.get("sequence") is int or pin.sequence != expected_sequence or pin.get("logical_front") != (expected_sequence & 1) \
			or pin.get("logical_spare") != (1 - pin.logical_front) or pin.get("visible_front") not in [0, 1]:
		return false
	_stage = stage
	_catalog = catalog
	_visual = Visual.new(stage, Portrait.new(), catalog)
	var bg := _image(1111, {"record_sha256":source._records[1111].sha256}, "background_image")
	var cin := _image(1167, {"record_sha256":source._records[1167].sha256}, "character_image")
	if bg.is_empty() or cin.is_empty() or not _visual.portrait.restore(pin.get("actors", {})):
		return false
	for page: int in range(2):
		var model: Variant = pin.pages[page]
		if not model is Dictionary or not model.get("background") is Dictionary \
				or not model.get("actual_old_product_frame") is Dictionary \
				or not model.get("background_verified") is bool or not model.get("actor_bank_verified") is bool:
			return false
		var asset: Dictionary = model.background.get("asset", {})
		var original_product_black: bool = expected_sequence == 1 and page == 0
		var original_white: bool = expected_sequence == 5 and page == pin.logical_front
		if original_product_black:
			if model.background_verified or model.actor_bank_verified or not model.background.is_empty() \
					or model.actual_old_product_frame.get("background", {}).get("asset") != {"solid_color":0} \
					or not model.actual_old_product_frame.get("layers", {}).is_empty():
				return false
		elif not model.background_verified or not model.actor_bank_verified or not model.actual_old_product_frame.is_empty() \
				or asset != ({"solid_color":16777215} if original_white else bg) \
				or not _visual.render._same(model.background.get("args"), _visual._background_args(asset)):
			return false
		var layers: Dictionary = _visual.portrait.layers(page)
		if original_product_black or original_white:
			if not layers.is_empty():
				return false
		elif layers.size() != 1 or layers.get(ACTOR_KEY, {}).get("asset") != cin \
				or not _visual.portrait.pages[page][ACTOR_KEY].task.is_empty():
			return false
	var transition: Dictionary = pin.transition
	pin["transition"] = {}
	_visual.model.scope = pin.scope
	if not _visual.model.rollback_checkpoint(pin):
		return false
	var front: Dictionary = _visual.model.visible_frame()
	if front.is_empty() or not _visual.render._same(live_stage.get("background"), front.background):
		return false
	var live_layers: Dictionary = live_stage.get("layers", {})
	if live_layers.size() != front.layers.size():
		return false
	for key: String in front.layers:
		if not _visual.render._same(live_layers.get(key, {}).get("asset"), front.layers[key].asset):
			return false
	if not _prepare_effects(saved, source, cursor, now, cin.geometry):
		return false
	var active: Dictionary = saved.transition
	if active.is_empty():
		return transition.is_empty() and pin.visible_front == pin.logical_front
	if cursor.source_pc != 6463 or transition.get("source_pc") != 6445 or transition.get("scope") != pin.scope \
			or transition.get("owner") != pin.sequence or transition.get("old_page") != pin.logical_spare \
			or transition.get("new_page") != pin.logical_front or pin.visible_front != pin.logical_spare:
		return false
	var exact := {"type":-1,"subtype":0,"duration_ms":1000,"source_native":"op99","raw_stack":[1000]}
	if not _visual.render._same(active.get("recipe"), exact) or not _visual.render._same(transition.get("recipe"), exact) \
			or active.get("owner") != pin.sequence or not active.get("scope") is Dictionary \
			or not _reading_owner(active.scope, cursor) or active.scope.get("source_pc") != 6445 \
			or active.scope.get("record_sha256") != source._records[6445].sha256 \
			or not active.get("start_ms") is int or active.start_ms < 0 or active.start_ms > _last_ms \
			or active.get("last_ms") != _last_ms or _last_ms - active.start_ms >= 1000 \
			or active.get("old_frame") != front or active.get("new_frame") != _visual.model.logical_frame(0):
		return false
	var before: Dictionary = _visual.render.preview.prepare_display_page(active.old_frame, catalog)
	var after: Dictionary = _visual.render.preview.prepare_display_page(active.new_frame, catalog)
	if before.is_empty() or after.is_empty():
		return false
	_visual.model.active_transition = transition.duplicate(true)
	_visual.render.active = active.duplicate(true)
	_resume_pages = [before, after]
	return true


func _prepare_effects(saved: Dictionary, source, cursor: Dictionary, now: float, cin: Dictionary) -> bool:
	if not saved.get("last_ms") is int or saved.last_ms != int(now) or not saved.get("rng") is int \
			or not saved.get("noise") is Array or saved.noise.size() != 2 \
			or not saved.get("motion") is Array or saved.motion.size() != 2 \
			or not saved.get("motion_sites") is Array or saved.motion_sites.size() != 2:
		return false
	_last_ms = saved.last_ms
	var noise_alpha := [0,0]
	var latest_motion := -1
	for pc: int in [2763,2978,3172,3332,3500,3796,5569,5864]:
		if pc < cursor.source_pc:
			latest_motion = pc
	if cursor.source_pc < 1645:
		noise_alpha[1] = 128
	elif cursor.source_pc < 2064:
		noise_alpha[0] = 64
	elif cursor.source_pc < 2558:
		noise_alpha[1] = 32
	elif cursor.source_pc < 2863:
		noise_alpha[0] = 16
	for index: int in range(2):
		var noise: Variant = saved.noise[index]
		var motion: Variant = saved.motion[index]
		var pc: Variant = saved.motion_sites[index]
		if not noise is Dictionary or not motion is Dictionary or not motion.get("rows") is Dictionary or not pc is int:
			return false
		if noise_alpha[index] == 0:
			if not noise.is_empty():
				return false
		elif noise.get("alpha") != noise_alpha[index] or not noise.get("enabled") is bool \
				or not noise.get("offset") is int or noise.offset < 0 or noise.offset >= NOISE_SIZE \
				or not noise.get("next") is int or (noise.enabled and (noise.next <= _last_ms or noise.next > _last_ms + NOISE_PERIOD)):
			return false
		var rows: Dictionary = motion.rows
		if index == 1 or latest_motion < 0:
			if pc != -1 or not rows.is_empty():
				return false
		elif rows.size() != 1 or not rows.get("3") is Dictionary or pc != latest_motion \
				or not _visual.render._same(rows["3"].get("origin"), cin.native_origin) \
				or not _visual.render._same(rows["3"].get("dimensions"), cin.native_size) \
				or not _motion_valid(rows["3"]):
			return false
		_noise_pages[index] = noise.duplicate(true)
	var site: Variant = saved.get("noise_site")
	if site != -1:
		if not site is int or site not in [1216,1550,1969,2463] or site >= cursor.source_pc:
			return false
		var asset := _image(site, {"record_sha256":source._records[site].sha256}, "noise_texture")
		_noise_texture = _catalog.texture(asset) if not asset.is_empty() else null
		if _noise_texture == null or _noise_texture.get_size() != CANVAS:
			return false
	elif _noise_pages.any(func(effect: Dictionary) -> bool: return effect.get("enabled", false)):
		return false
	_noise_texture_site = site
	_noise_rng.state = saved.rng
	_motion_pages = saved.motion.duplicate(true)
	_motion_sites = saved.motion_sites.duplicate()
	return true


func _motion_valid(row: Dictionary) -> bool:
	for key: String in ["origin","dimensions","rect"]:
		if not row.get(key) is Array or row[key].size() != (4 if key == "rect" else 2):
			return false
		for number: Variant in row[key]:
			if not _finite(number) or absf(float(number)) > 8192.0:
				return false
	if row.dimensions[0] <= 0 or row.dimensions[1] <= 0 or row.rect.slice(2) != row.dimensions \
			or not _finite(row.get("opacity")) or row.opacity < 0.0 or row.opacity > 1.0:
		return false
	var trans: Variant = row.get("actor_transform", {})
	if not trans is Dictionary or not _finite(trans.get("zoom",1.0)) or trans.get("zoom",1.0) <= 0.0 \
			or not _finite(trans.get("rotation_steps",0)):
		return false
	if not row.has("job"):
		return true
	var job: Variant = row.job
	if not job is Dictionary or not job.get("primed") is bool or not job.get("repeat") is bool \
			or not job.get("segment_ms") is int or job.segment_ms <= 0 or not job.get("segments") is int \
			or job.segments <= 0 or not _finite(job.get("elapsed_ms")) or job.elapsed_ms < 0:
		return false
	# These are the arrays the native movement evaluator will consume next.
	for key: String in ["from","to"]:
		if not job.get(key) is Array or job[key].size() != 4 or not job[key].all(_finite):
			return false
	if not job.get("waypoints") is Array or not job.get("vertical_excursions") is Array \
			or job.waypoints.size() != job.segments or job.vertical_excursions.size() != job.segments:
		return false
	for point: Variant in job.waypoints:
		if not point is Array or point.size() != 4 or not point.all(_finite):
			return false
	if not job.vertical_excursions.all(_finite) or not job.get("rank_at_end") is int:
		return false
	var spans: Variant = job.get("spans", [])
	if not spans is Array or (not spans.is_empty() and spans.size() != job.segments):
		return false
	var duration := 0
	for span: Variant in spans:
		if not span is int or not span in range(1,10001):
			return false
		duration += span
	return job.get("total_ms") == duration and job.elapsed_ms < duration


func _finite(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))


func _reading_owner(stored: Dictionary, cursor: Dictionary) -> bool:
	if not _context_valid(stored):
		return false
	for key: String in ["epoch","visit_id","source_owner","frame_id"]:
		if stored.get(key) != cursor.get(key):
			return false
	return true


func restore_reading(cursor: Dictionary) -> bool:
	var model = _visual.model
	if not _stage._chapter_visual()._install(model.visible_frame(), _catalog):
		return false
	model.scope["epoch"] = cursor.epoch
	var active: Dictionary = _visual.render.active
	if not active.is_empty():
		model.active_transition.scope["epoch"] = cursor.epoch
		active.scope["epoch"] = cursor.epoch
		_visual.render._show(_resume_pages[0], _resume_pages[1], null, active.recipe)
		var fraction: float = float(_last_ms - active.start_ms) / float(active.recipe.duration_ms)
		_visual.render.material.set_shader_parameter("phase", fraction)
	_resume_pages.clear()
	_owner = cursor.duplicate(true)
	_stage.resized.connect(_layout_noise)
	_draw_motion(model.visible_front)
	_refresh_noise()
	return true

func _context_valid(cursor: Dictionary) -> bool:
	return cursor.get("source") == "OTR" and cursor.get("scene") == SCENE and cursor.get("actual_source_owner") == true \
		and cursor.get("actual_source_cursor") == true and cursor.get("frame_id") is String and not str(cursor.frame_id).is_empty()


func _same_owner(cursor: Dictionary) -> bool:
	if _owner.is_empty() or not _context_valid(cursor):
		return false
	for key: String in ["epoch","visit_id","source_owner","frame_id"]:
		if cursor.get(key) != _owner.get(key):
			return false
	return true


func _ok(status: String, detail := {}) -> Dictionary:
	return {"ok":true, "status":status}.merged(detail)


func _error(status: String) -> Dictionary:
	return {"ok":false, "status":status}
