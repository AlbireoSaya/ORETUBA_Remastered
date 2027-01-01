extends RefCounted
const HD := preload("res://formal/hd_framing.gd")
const FastSound := preload("res://fast/sound.gd")
const FastTint:=preload("res://fast/filters.gd")
const PortraitHooks := preload("res://motion/actors/hooks.gd")
## Chapter-local R page and task owner. Formally admitted program offsets
## are selected by Session, not by audio/visual heuristics or user bookmarks.
const Program = preload("res://formal/otr_aya06_program.gd")
const Eye = preload("res://formal/otr_aya06_eye.gd")
const SourceWindow = preload("res://formal/otr_window_model.gd")
const MixedAudio = preload("res://formal/otr_visual_mixed_audio.gd")
const OtAudio = preload("res://formal/presentation_audio_ot.gd")
const SourceAudioSettings = preload("res://formal/otr_audio_reference_context.gd")
const EffectShader = preload("res://formal/otr_effect_approx.gdshader")
const HazeShader = preload("res://formal/otr_06a_haze_preview.gdshader")
var _haze_rows := preload("res://formal/otr_06a_haze_rows.gd").new()
var _live_pages := preload("res://motion/actors/transition_pages.gd").new()
const QuakeShader = preload("res://formal/otr_aya06_quake.gdshader")
const Motion = preload("res://formal/otr_native_motion.gd")
const CANVAS := Vector2(800,600)
const BG_ARGS := {"canvas":[800,600],"rect":[0,0,800,600]}
const FRAMES := [16.0, -19.0, 11.0, -7.0, 17.0, -14.0, 8.0]
const TRACK_ANCHOR := {"s03c_06a.tob":{53:2352,87:3396}, "s03c_06b.tob":{51:2202,52:15389}, "s03c_06c.tob":{31:2849,87:16264,88:8864}}
const DONOR_CARD_URI := "res://media/r05/objects/12/1212250a6dbe05b08d1eb6cb6bab0f546fabf50cdc26022303e8cb220ce26ff8.png"
const DONOR_SE_URI := "res://media/1f/1f8f8330ca2734c13035f7ad0228ec65016514cf9d7f09a11d545d748f3d0918.ogg"
const DONOR_SE_LANE := "otr:se:aya06_donor"
const ALLEY_PORTRAIT_COLOR_WORD := 6
const BAKED_06A_GRAY := {
	"OTR:pic.lpk:bg37.elg": ["8c97eeec8195ecd0d4ce757af0e0dfa1e35ef903a514c74dd4f9a33502ee26d7",
		"res://media/ce/ce204a25b0002bcf578169ba31af9668748440aabbab886b4b521c520f168964.png"],
	"OTR:chr.lpk:asu03d.elg": ["00cb1e57cec0f5536b4117b18a6d0f51685d89b3aa69e67fc0ec5e47d94bf837",
		"res://media/7e/7e67a8c4a97bc3884688d4be1804ead5b6784d4a8b48de43531aa2812213bfc9.png"],
}

var _program := Program.new()
var _eye := Eye.new()
var _eye_ready := false
var _effects_enabled := true
var _root := ""
var _owner: Dictionary = {}
var _active: Dictionary = {}
var _overlay: TextureRect
var _surfaces: Array[SubViewport] = []
var _surface_haze: Array[ShaderMaterial] = []
var _screen_haze: ShaderMaterial
var _clock := 0.0
var _haze_start := 0.0
var _serial := 0
var _fault := ""
var _physical: Dictionary = {}
var _tones: Dictionary = {}
var _baked_gray: Dictionary = {}
var _running: Dictionary = {}
var _colored_actors: Dictionary = {}
var _background_color_word := 0

func _configure(host) -> bool:
	if host._catalog == null:
		return false
	var root: String = host._catalog.root
	if _root == root:
		return true
	if not _program.configure(root):
		return false
	_root = root
	_eye_ready = _eye.configure(root)
	_physical.clear()
	_tones.clear()
	_baked_gray.clear()
	return true

func _same(loc: Dictionary) -> bool:
	if _owner.is_empty() or loc.get("source") != "OTR":
		return false
	for field: String in ["scene","epoch","visit_id"]:
		if loc.get(field) != _owner.get(field):
			return false
	return true

func foreign(location: Dictionary, host) -> void:
	if not _owner.is_empty() and not _same(location):
		clear(host)

func request_input(event: InputEvent) -> bool:
	return _eye.request_input(event)

func _drop_overlay(commit := false) -> void:
	_live_pages.release(commit)
	_pose_targets.clear()
	_pose_pairs.clear()
	if is_instance_valid(_overlay):
		_overlay.hide()
		_overlay.material = null
		_overlay.texture = null
	for viewport: SubViewport in _surfaces:
		viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
		viewport.queue_free()
	_surfaces.clear()
	_surface_haze.clear()

func clear(host) -> void:
	_serial += 1
	_eye.cancel()
	_drop_overlay()
	if is_instance_valid(_overlay):
		_overlay.queue_free()
	_overlay = null
	if _screen_haze != null and is_instance_valid(host._stage) and is_instance_valid(host._stage._background) 			and host._stage._background.material == _screen_haze:
		host._stage._background.material = null
	_screen_haze = null
	_colored_actors.clear()
	_background_color_word = 0
	_owner = {}
	_active = {}
	_running = {}
	_fault = ""
	_clock = 0.0
	_haze_start = 0.0

func _new_owner(scope: Dictionary, host) -> void:
	clear(host)
	_owner = scope.duplicate(true)
	_owner["generation"] = host._generation

func _frame(index: int) -> Dictionary:
	var src: Dictionary = _program.scenes.get(_owner.get("scene"),{})
	var frames: Array = src.get("frames", [])
	return frames[index] if index >= 0 and index < frames.size() else {}

# The physical proof, recipe, original digest and native geometry are
# checked by the existing catalog. Never use a neighbouring expression,
# and keep tone/flip jobs on their exact original pixel path.
func _actor_view(frame: Dictionary, entry: Dictionary, host) -> Dictionary:
	var asset: Dictionary = entry.asset
	if asset.has("aya06_tone") or _actor_color(frame,entry) != 0:
		return asset
	var request: Dictionary = asset.get("image_selection_request",{})
	if request.get("source") != "OTR" or request.get("scene") != _owner.get("scene") \
			or request.get("role") != "character_image" or request.get("asset_key") != asset.get("asset_key"):
		return asset
	return host._catalog.admit_pc_portrait(asset,request)


func _original(asset: Dictionary, host) -> Texture2D:
	if asset.has("scoped_pc_portrait"):
		return host._catalog.texture(asset)
	if asset.has("solid_color"):
		return host._stage._background_texture(asset,host._catalog)
	var admitted: Dictionary = asset.get("image_selection_request",{})
	if not admitted.is_empty():
		var selected: Dictionary = host._catalog.picture_selection(admitted,{"original_site_admitted":true})
		if not selected.is_empty():
			var texture: Texture2D = host._catalog.picture_selection_texture(selected)
			if texture != null:
				return texture
	for uri: String in asset.get("files",{}).values():
		if not _physical.has(uri):
			var path: String = host._catalog.physical_path(uri)
			_physical[uri] = not path.is_empty() and FastSound.hash_file(path) == uri.get_file().get_basename()
		if not _physical[uri]:
			return null
	return host._catalog.texture(asset)

func _read_image(tex: Texture2D) -> Image:
	var image := FastTint.Art.pixels(tex)
	if image == null or image.is_empty():
		return null
	image = image.duplicate()
	if image.is_compressed() and image.decompress() != OK:
		return null
	image.convert(Image.FORMAT_RGBA8)
	return image

func _prepared_gray(asset: Dictionary, host) -> Dictionary:
	var request: Dictionary = asset.get("image_selection_request", {})
	var key: String = asset.get("asset_key", "")
	var pin: Array = BAKED_06A_GRAY.get(key, [])
	var rule: Dictionary = asset.get("aya06_tone", {})
	if pin.is_empty() or request.get("scene") != "s03c_06a.tob" or request.get("asset_key") != key \
			or rule.get("rgb") != 1 or rule.get("flip_x") != false or rule.get("flip_y") != false:
		return asset
	if not _baked_gray.has(key):
		var selection: Dictionary = host._catalog.picture_selection(request, {"original_site_admitted":true})
		var parts: Array = selection.get("rendition", {}).get("parts", [])
		var path: String = host._catalog.physical_path(pin[1])
		_baked_gray[key] = parts.size() == 1 and parts[0].get("sha256") == pin[0] \
			and not path.is_empty() and FastSound.hash_file(path) == String(pin[1]).get_file().get_basename()
	if not _baked_gray[key]:
		return asset
	var prepared := asset.duplicate(false)
	prepared.erase("image_selection_request")
	prepared["files"] = {"main":pin[1]}
	return prepared

func _texture(asset: Dictionary, host) -> Texture2D:
	var rule: Dictionary = asset.get("aya06_tone",{})
	if rule.is_empty():
		return _original(asset,host)
	var key := JSON.stringify([asset.get("files",{}), rule])
	if _tones.has(key):
		return _tones[key]
	var prepared := _prepared_gray(asset,host)
	if prepared.get("files", {}) != asset.get("files", {}):
		var ready := _original(prepared,host)
		if ready != null:
			_tones[key] = ready
			return ready
	var tex := _original(asset,host)
	var im := _read_image(tex) if tex != null else null
	if im == null:
		return null
	# The actual R 4DEC60 fixture uses byte0=77, byte1=150,
	# byte2=29; the captured fixture is R,G,B,A order.
	var mode := int(rule.get("rgb",0))
	var mapped:Image
	if mode in [1,3]:mapped=FastTint.render(im,10 if mode==1 else 3)
	if mapped!=null:
		im=mapped
	elif mode in [1,3]:
		var bytes := im.get_data()
		for i: int in range(0,bytes.size(),4):
			if mode == 1:
				var luma := (77*int(bytes[i]) + 150*int(bytes[i+1]) + 29*int(bytes[i+2])) >> 8
				bytes[i] = luma
				bytes[i+1] = luma
				bytes[i+2] = luma
			else:
				bytes[i] = 255-bytes[i]
				bytes[i+1] = 255-bytes[i+1]
				bytes[i+2] = 255-bytes[i+2]
		im = Image.create_from_data(im.get_width(),im.get_height(),false,Image.FORMAT_RGBA8,bytes)
	if rule.get("flip_x",false):
		im.flip_x()
	if rule.get("flip_y",false):
		im.flip_y()
	var baked := ImageTexture.create_from_image(im)
	_tones[key] = baked
	return baked

func _set_haze(material: ShaderMaterial) -> void:
	var elapsed := maxf(0.0,_clock-_haze_start)
	material.set_shader_parameter("source_phase_index",float(floori(elapsed*400.0/3000.0)))
	material.set_shader_parameter("source_strength_word",float(floori(512.0 * clampf(elapsed/1000.0,0,1))))
	_haze_rows.publish(material, elapsed)

func _haze() -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = HazeShader
	_set_haze(mat)
	return mat

func _actor_color(frame: Dictionary, entry: Dictionary) -> int:
	if entry.has("actor_color_word"):
		return int(entry.actor_color_word)
	# Source frames 66, 85, 96 and 97 confirm the same original actor color
	# word for both portraits. The flash and gray interior own other pages.
	if _owner.get("scene") == "s03c_06b.tob" and frame.bg.get("asset_key") == "OTR:pic.lpk:bg52b.elg" \
			and not frame.bg.has("aya06_tone"):
		return ALLEY_PORTRAIT_COLOR_WORD
	return 0

func _install(index: int, host) -> bool:
	var f := _frame(index)
	if f.is_empty():
		return false
	var background_args := BG_ARGS
	if f.has("bg_rect"):
		background_args = BG_ARGS.merged({"rect":f.bg_rect,"source_native_background_clip":true},true)
	var chapter_frame := {"background":{"asset":_prepared_gray(f.bg,host),"args":background_args},"layers":{},"layouts":{}}
	var tex := _texture(f.bg,host)
	if tex == null:
		return false
	var sprites: Dictionary = {}
	var views := {}
	for slot: String in f.layers:
		var entry: Dictionary = f.layers[slot]
		var view := _actor_view(f,entry,host)
		var sprite := _texture(view,host)
		if sprite == null:
			return false
		var key := "0:"+slot
		chapter_frame.layers[key] = entry.merged({"canvas":[800,600],"opacity":1.0,"clip_to_canvas":true},true)
		chapter_frame.layers[key]["asset"] = _prepared_gray(view,host)
		views[key] = view
		sprites[key] = sprite
	var stage: Control = host._stage
	if _screen_haze != null and stage._background.material == _screen_haze:
		stage._background.material = null
	_screen_haze = null
	if not stage._chapter_visual()._install(chapter_frame,host._catalog):
		return false
	# Stage snapshots keep the source descriptor, so a saved page can be
	# resolved by the previous package as well as by this prepared rendition.
	stage._background_data["asset"] = f.bg
	stage._background.texture = tex
	_background_color_word = int(f.get("bg_color_word",0))
	if _background_color_word != 0:
		stage._update_sprite_clip(stage._background,CANVAS,true,_background_color_word)
	_colored_actors.clear()
	for key: String in sprites:
		var entry: Dictionary = f.layers[key.trim_prefix("0:")]
		stage._sprite_data[key]["asset"] = entry.asset
		var actor_color := _actor_color(f,entry)
		var node: TextureRect = stage._sprite_nodes[key]
		node.texture = sprites[key]
		if actor_color != 0:
			stage._update_sprite_clip(node,CANVAS,true,actor_color)
			_colored_actors[node] = actor_color
		stage._actor_target(node,views[key],key)
	if f.haze and _effects_enabled:
		_screen_haze = _haze()
		stage._background.material = _screen_haze
	return true

func _entry(viewport: Node, tex: Texture2D, rect: Array, haze: bool, host, actor_color := 0) -> void:
	var node: TextureRect = host._stage._texture_node(viewport)
	node.texture = tex
	node.position = Vector2(rect[0],rect[1])
	node.size = Vector2(rect[2],rect[3])
	if haze:
		var m := _haze()
		node.material = m
		_surface_haze.append(m)
	if actor_color != 0:
		# The SubViewport itself clips these native coordinates to the stage.
		host._stage._update_sprite_clip(node,CANVAS,false,actor_color)

func _surface(frame: Dictionary, host, actors: Dictionary) -> SubViewport:
	if frame.is_empty():
		return null
	var bg := _texture(frame.bg,host)
	if bg == null:
		return null
	var layers: Array = frame.layers.values()
	layers.sort_custom(func(a: Dictionary,b: Dictionary) -> bool: return a.z < b.z)
	var textures: Array[Texture2D] = []
	var views: Array[Dictionary] = []
	for entry: Dictionary in layers:
		var view := _actor_view(frame,entry,host)
		views.append(view)
		var tx := _texture(view,host)
		if tx == null:
			return null
		textures.append(tx)
	var viewport := SubViewport.new()
	viewport.size = host._stage.transition_raster_size(Vector2i(CANVAS), true)
	viewport.disable_3d = true
	var haze: bool = frame.haze and _effects_enabled
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS if haze else SubViewport.UPDATE_ONCE
	var base := ColorRect.new()
	base.color = Color.BLACK
	var field := HD.GATE if HD.wide(Vector2(viewport.size)) else HD.NORMAL
	base.position = field.position
	base.size = field.size
	viewport.add_child(base)
	_entry(viewport,bg,frame.get("bg_rect",BG_ARGS.rect),haze,host,int(frame.get("bg_color_word",0)))
	var picture := viewport.get_child(-1) as TextureRect
	HD.bind_page(picture, frame.bg, picture.get_rect(), HD.wide(Vector2(viewport.size)))
	var cast := HD.cast_group(viewport)
	for i: int in layers.size():
		_entry(cast,textures[i],layers[i].rect,false,host,_actor_color(frame,layers[i]))
		HD.page_actor(cast.get_child(-1))
		var slot := str(frame.layers.find_key(layers[i]))
		actors[slot] = {"node":cast.get_child(-1),"asset":views[i],"word":_actor_color(frame,layers[i])}
	host._stage.add_child(viewport)
	HD.configure_page(viewport)
	_surfaces.append(viewport)
	return viewport

func _layout(host) -> void:
	if is_instance_valid(_overlay):
		var raster: Vector2i = host._stage.transition_raster_size(Vector2i(CANVAS), true)
		for page in _surfaces:
			HD.resize_page(page, raster)
		var cell: Rect2 = Rect2(Vector2.ZERO, host._stage.size) if HD.wide(host._stage.size) else HD.safe(host._stage.size)
		_overlay.position = cell.position
		_overlay.size = cell.size

func _settle(host) -> bool:
	if _active.is_empty():
		return true
	var next := int(_active.to)
	var ages := {}
	for key: String in _pose_pairs:
		ages[key] = maxi(0,floori(_clock-float(_active.start)+0.0001))
	_active = {}
	_drop_overlay(true)
	if ages.is_empty():
		return _install(next,host)
	host._stage.set_meta(&"_portrait_publish_ms",ages)
	var done := _install(next,host)
	host._stage.remove_meta(&"_portrait_publish_ms")
	return done

func _submit_actor_motion(render: Dictionary, site: int, host, immediate: bool) -> bool:
	var slot: String = render.effect.slot
	var from: Dictionary = _frame(int(render.from)).get("layers",{}).get(slot,{})
	var to: Dictionary = _frame(int(render.to)).get("layers",{}).get(slot,{})
	if from.is_empty() or to.is_empty() or from.asset != to.asset:
		return false
	if immediate or not _effects_enabled:
		return _install(int(render.to),host)
	if not _install(int(render.from),host):
		return false
	var hold: TextureRect = host._stage._sprite_nodes.get("0:" + slot)
	if not is_instance_valid(hold):
		return false
	var a: Array = from.rect
	var b: Array = to.rect
	var segment := {"start":Vector2i(int(a[0]),int(a[1])), "end":Vector2i(int(b[0]),int(b[1])),
		"x_wave":int(render.effect.get("x_wave",0)), "x_low":int(render.effect.get("x_low",0)),
		"y_wave":int(render.effect.get("y_wave",0))}
	_active = {"pc":site, "start":_clock,"ms":render.ms,"to":render.to,"effect":render.effect,
		"segment":segment,"extent":Vector2(a[2],a[3]),"actor_node":hold}
	return true

func _submit(render: Dictionary, site: int, host, immediate: bool) -> bool:
	if not _settle(host):
		return false
	if int(render.effect.type) == -5:
		return _submit_actor_motion(render,site,host,immediate)
	if immediate or (not _effects_enabled and (int(render.effect.type) == -4 or int(render.effect.type) >= 0)):
		return _install(int(render.to),host)
	var before := {}
	var after := {}
	var a := _surface(_frame(int(render.from)),host,before)
	var b := a if render.from == render.to else _surface(_frame(int(render.to)),host,after)
	if a == null or b == null:
		return false
	var spec: Dictionary = render.effect
	var effect := int(spec.type)
	var m := ShaderMaterial.new()
	if effect == -4:
		m.shader = QuakeShader
		m.set_shader_parameter("page",a.get_texture())
	else:
		m.shader = EffectShader
		m.set_shader_parameter("old_page",a.get_texture())
		m.set_shader_parameter("new_page",b.get_texture())
		m.set_shader_parameter("effect_type",effect)
		m.set_shader_parameter("effect_subtype",int(spec.get("subtype",0)))
		m.set_shader_parameter("source_a",float(spec.get("a",0)))
		m.set_shader_parameter("source_b",float(spec.get("b",0)))
		m.set_shader_parameter("source_edge_word",float(spec.get("edge",500)))
		m.set_shader_parameter("mix_86_reverse",bool(spec.get("reverse",false)))
		if effect == -2:
			var texture := _original(spec.mask,host)
			if texture == null or texture.get_size() != CANVAS:
				return false
			m.set_shader_parameter("rule_mask",texture)
	if not is_instance_valid(_overlay):
		_overlay = host._stage._texture_node(host._stage)
		_overlay.name = "OTRAya06SourceComposite"
		host._stage.move_child(_overlay,host._stage._eye_top.get_index())
	_begin_poses(host,before,after,site,render)
	if effect == -1 and (not before.is_empty() or not after.is_empty()):
		_live_pages.begin(host._stage,before,after,_pose_targets)
		if not _live_pages._bindings.is_empty():
			for page: SubViewport in _surfaces:
				page.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_overlay.texture = a.get_texture()
	_overlay.material = m
	_overlay.show()
	_layout(host)
	_active = {"pc":site,"from":render.from,"to":render.to,"start":_clock,"ms":render.ms,"effect":spec}
	return true

func tick(delta: float, host) -> void:
	if _owner.is_empty() or host._stage._paused:
		return
	if host._generation != _owner.generation:
		clear(host)
		return
	_clock += maxf(delta,0.0)*1000.0
	if _background_color_word != 0:
		var backdrop: TextureRect = host._stage._background
		var background_material := backdrop.material as ShaderMaterial
		if background_material == null or background_material.get_shader_parameter("pc_color_word") != _background_color_word:
			host._stage._update_sprite_clip(backdrop,CANVAS,true,_background_color_word)
	for node: TextureRect in _colored_actors:
		if is_instance_valid(node):
			var word: int = _colored_actors[node]
			var material := node.material as ShaderMaterial
			if material == null or material.get_shader_parameter("pc_color_word") != word:
				# The normal stage relayout reapplies its generic portrait material.
				host._stage._update_sprite_clip(node,CANVAS,true,word)
	if _screen_haze != null:
		_set_haze(_screen_haze)
	for m: ShaderMaterial in _surface_haze:
		_set_haze(m)
	if _active.is_empty():
		return
	var t := clampf((_clock-float(_active.start))/float(_active.ms),0,1)
	if t >= 1.0:
		if not _settle(host):
			_fault = "source_page_install_failed"
		return
	if _clock-float(_active.start) >= (float(_active.ms)*0.5 if int(_active.effect.type) == 2 else 150.0):
		_cut_poses(host)
	var spec: Dictionary = _active.effect
	if int(spec.type) == -5:
		var node: TextureRect = _active.actor_node
		if not is_instance_valid(node):
			_fault = "source_actor_motion_owner_retired"
			return
		var ms := int(_active.ms)
		var at := Motion.sample(_active.segment,int(t*ms),ms)
		var view: Rect2 = host._stage._scaled_rect(Rect2(Vector2(at),_active.extent),CANVAS)
		node.position = view.position
		node.size = view.size
		host._stage._update_sprite_clip(node,CANVAS,true,int(_colored_actors.get(node,0)))
		return
	if not is_instance_valid(_overlay):
		_fault = "source_page_overlay_retired"
		return
	var m: ShaderMaterial = _overlay.material
	if int(spec.type) == -4:
		# Known native axes, extent and duration; task sample law is a
		# bounded reference approximation, separate from source timing.
		var index := floori(t * float(_active.ms) / 16.67)
		var x: float = FRAMES[index % FRAMES.size()] / 20.0
		var y: float = FRAMES[(index+2) % FRAMES.size()] / 20.0
		var offset := Vector2(x * float(spec.a), y * float(spec.b)) * (1.0 - t)
		m.set_shader_parameter("displacement", preload("res://system/visual_options.gd").offset(offset))
	else:
		m.set_shader_parameter("phase",t)
	_layout(host)

func _fx(provider: Variant) -> Dictionary:
	var selected: Variant = provider.call() if provider is Callable and provider.is_valid() else provider
	return selected.get("effects_reference",{}) if selected is Dictionary else {}

func _skip(provider: Variant) -> bool:
	var fx := _fx(provider)
	return fx.get("helper_117168_mask2",fx.get("H564_held",false)) == true

func _fence(serial: int, host) -> bool:
	return serial == _serial and not _owner.is_empty() and host._generation == _owner.generation

func _wait_page(serial: int, host, provider: Variant) -> bool:
	while _fence(serial,host) and not _active.is_empty() and _fault.is_empty():
		if _skip(provider):
			return _settle(host)
		await host.get_tree().process_frame
	return _fence(serial,host) and _fault.is_empty()

func _wait_delay(ms: int, serial: int, host, provider: Variant) -> bool:
	var target := _clock + ms
	while _fence(serial,host) and _clock < target and not _skip(provider):
		await host.get_tree().process_frame
	return _fence(serial,host)

func _window(row: Dictionary, scope: Dictionary, serial: int, host, provider: Variant) -> Dictionary:
	var model := SourceWindow.new()
	var ctx := scope.merged({"source":"OTR","verified_actual_source_owner":true,"verified_actual_source_cursor":true,
		"source_pc":row.origin_site.start,"source_settings":{"source_skip_latched":_skip(provider),"pump_ok":true}},true)
	if not model.attach(host._source_ui) or not model.bind_owner(ctx):
		return {"ok":false,"status":"source_textbox_unavailable"}
	var result := model.begin(row,ctx)
	var prior := _clock
	while result.get("status") == "otr_window_fade_pending" and _fence(serial,host):
		await host.get_tree().process_frame
		if not _fence(serial,host) or host._stage._paused:
			continue
		ctx.source_settings.source_skip_latched = _skip(provider)
		result = model.tick(maxf(0.0,_clock-prior),ctx)
		prior = _clock
	model.retire()
	return result

func _audio(row: Dictionary, scope: Dictionary, host, provider: Variant) -> Dictionary:
	var rt = host._otr_audio_bridge.runtime
	var site: Dictionary = row.origin_site
	var id: String = row.verified_audio_program_id
	var rec: Dictionary = rt.program.lookup(id)
	if rec.is_empty() or rec.get("scene") != scope.scene or rec.origin_site.sha256 != site.sha256 			or rec.media != row.exact_audio_media or not rt.bind_owner(scope.epoch,scope.source_owner):
		return {"ok":false,"status":"source_audio_identity_or_owner"}
	var loc := {"source":"OTR","epoch":scope.epoch,"visit_id":scope.visit_id,"scene":scope.scene,"step":id}
	var source := {"schema":"otr-source-audio-context/1","source":"OTR","scene":scope.scene,"epoch":scope.epoch,
		"visit_id":scope.visit_id,"source_owner":scope.source_owner,"source_pc":site.start,
		"record_sha256":site.sha256,"source_owner_admitted":true}
	# A physical legacy current product track can be retired at an exact
	# newer original BGM request. Do not mistake the legacy path for the
	# requested source number; this is an outgoing ownership transfer only.
	if site.native == "op116" and host._audio.has("bgm"):
		var player: AudioStreamPlayer = host._audio.get("bgm")
		if is_instance_valid(player) and not host._audio.has(rt.BG) and not host._sound_fades.has("bgm"):
			host._audio.erase("bgm")
			var path: String = host._audio_paths.get("bgm","")
			host._audio_paths.erase("bgm")
			player.set_meta("otr_audio_owner",scope.source_owner)
			player.set_meta("otr_audio_epoch",scope.epoch)
			host._audio[rt.BG] = player
			host._audio_paths[rt.BG] = path
		else:
			host._stop_sound("bgm")
		host._bgm_successor = ""
	var serial := _serial
	return await rt.run(host,loc,id,func() -> Dictionary:
		var value := MixedAudio._context(source,host,provider)
		# A modal settings overlay pauses the owning clock, not the game
		# pump. Source fade tasks already honor host._paused.
		if not value.is_empty():
			value["pump_alive"] = _fence(serial,host)
		return value)

func _result(scope: Dictionary, ok: bool, receipts: Array, reason := "") -> Dictionary:
	return {"aya06_scope":scope,"ok":ok,"status":"otr_aya06_committed" if ok else "otr_aya06_held",
		"source_receipts":receipts,"reason":reason}

func _donor_wait_cross(host, visual, provider: Variant, generation: int) -> bool:
	while host._generation == generation and visual.eye_transition_active():
		if not host._stage._paused and _skip(provider):
			visual.settle_eye_transition()
		await host.get_tree().process_frame
	return host._generation == generation

func _donor_trace(trace: Array[Dictionary], pc: int, status: String) -> void:
	trace.append({"source_pc":pc, "scene":Program.DONOR_TOB, "status":status,
		"elapsed_ms":Time.get_ticks_msec() - int(trace[0].get("started_ms", 0))})

func run_donor_tail(location: Dictionary, action: Dictionary, host, provider: Variant) -> Dictionary:
	if not _configure(host) or not _program.donor_tail_bound(location, action):
		return {"ok":false, "status":"aya06_donor_unbound"}
	var scope: Dictionary = action.aya06_donor_scope
	var card := {"asset_key":"OTR:pic.lpk:ec28.elg", "files":{"main": DONOR_CARD_URI}, "operation":"file",
		"geometry":{"native_origin":[0,0], "native_size":[800,600]}}
	var sound_path: String = host._catalog.physical_path(DONOR_SE_URI)
	if _original(card, host) == null or sound_path.is_empty() or FastSound.hash_file(sound_path) != DONOR_SE_URI.get_file().get_basename():
		return {"ok":false, "status":"aya06_donor_exact_assets_unavailable"}
	var audio_scope := {"schema":"otr-source-audio-context/1", "source":"OTR", "scene":Program.DONOR_TOB,
		"epoch":scope.epoch, "visit_id":scope.visit_id, "source_owner":scope.source_owner, "source_pc":8258,
		"source_owner_admitted":true}
	var audio_ctx := MixedAudio._context(audio_scope, host, provider)
	if not host._muted and audio_ctx.is_empty():
		return {"ok":false, "status":"aya06_donor_audio_settings_unavailable"}
	var stage = host._stage
	var visual = stage._chapter_visual()
	var generation: int = host._generation
	var trace: Array[Dictionary] = [{"started_ms":Time.get_ticks_msec()}]
	var prior_fade: Tween = stage._tweens.get(stage.FADE_SLOT)
	while host._generation == generation and prior_fade != null and prior_fade.is_valid():
		if not stage._paused and _skip(provider):
			break
		await host.get_tree().process_frame
	if host._generation != generation:
		return {"ok":false, "status":"aya06_donor_prior_page_interrupted"}
	_donor_trace(trace, 8131, "previous_black_waited")
	# The preceding black is the outgoing page for EC28.  Commit it before
	# clearing the legacy black film so the 300 ms dissolve remains visible.
	stage.settle_transition()
	if not visual.present_eyecatch_layers({}, 0.0, host._catalog):
		return {"ok":false, "status":"aya06_donor_previous_black_failed"}
	_donor_trace(trace, 8148, "previous_effect_retired")
	await stage.apply("stage.fade", {"direction":"in", "duration_ms":0}, {}, host._catalog, true)
	if host._generation != generation:
		return {"ok":false, "status":"aya06_donor_prior_page_interrupted"}
	if host._source_ui.attached():
		host._source_ui.dialogue.hide()
		host._source_ui.nameplate.hide()
		if is_instance_valid(host._source_ui.shortcuts):
			host._source_ui.shortcuts.hide()
	_donor_trace(trace, 8172, "source_window_hidden")
	visual._pending = {"background":{"asset":card, "args":BG_ARGS}, "layers":{}, "layouts":{}}
	if not visual._present({"native_alpha_steps":true}, 0.0 if _skip(provider) else 0.3, host._catalog):
		return {"ok":false, "status":"aya06_donor_card_dissolve_failed"}
	_donor_trace(trace, 8190, "ec28_trans86_submitted")
	if not await _donor_wait_cross(host, visual, provider, generation):
		return {"ok":false, "status":"aya06_donor_card_dissolve_interrupted"}
	_donor_trace(trace, 8241, "ec28_committed")
	var settings: Dictionary = audio_ctx.get("settings", {})
	var se_active: bool = not host._muted and settings.get("App_F63") == 1 and settings.get("manager_20A") == 1
	if se_active and host._start_sound(DONOR_SE_LANE, DONOR_SE_URI, false, 0.0,
			SourceAudioSettings.db(int(settings.manager_1FC))) == null:
		return {"ok":false, "status":"aya06_donor_exact_se_decode_failed"}
	_donor_trace(trace, 8258, "se809_playing" if se_active else "se809_disabled")
	var duration := 0 if _skip(provider) else 1200
	var audio: Dictionary = OtAudio._stop(host, {"fade_ms":duration}, 8290)
	if not audio.get("ok", false):
		return {"ok":false, "status":"aya06_donor_bgm_stop_failed"}
	_donor_trace(trace, 8290, audio.get("status", ""))
	if not visual.present_eyecatch_layers({}, float(duration) / 1000.0, host._catalog):
		return {"ok":false, "status":"aya06_donor_fall_to_black_failed"}
	_donor_trace(trace, 8320, "black_dissolve_submitted")
	if not await _donor_wait_cross(host, visual, provider, generation):
		return {"ok":false, "status":"aya06_donor_fall_to_black_interrupted"}
	_donor_trace(trace, 8338, "black_dissolve_waited")
	while host._generation == generation and OtAudio._transition_active(host):
		if not stage._paused and _skip(provider):
			OtAudio._stop(host, {"fade_ms":0}, 8290)
		await host.get_tree().process_frame
	if host._generation != generation:
		return {"ok":false, "status":"aya06_donor_audio_wait_interrupted"}
	_donor_trace(trace, 8355, "bgm_transition_waited")
	visual.release_eyecatch_back_frame()
	_donor_trace(trace, 8372, "spare_actors_cleared")
	for lane: String in host._audio.keys():
		if lane.begins_with("se:") or lane.begins_with("otr:se:"):
			host._stop_sound(lane)
	_donor_trace(trace, 8394, "current_sound_effect_lanes_retired")
	trace.pop_front()
	var front: Dictionary = stage.snapshot()
	var settled: bool = front.get("background", {}).get("asset", {}).get("solid_color") == 0 \
		and front.get("layers", {}).is_empty() and front.get("previous_background", {}).is_empty() \
		and front.get("pending_background", {}).is_empty() and is_zero_approx(float(front.get("black_alpha", 1.0)))
	return {"ok":settled, "status":"aya06_donor_committed" if settled else "aya06_donor_black_not_settled",
		"aya06_donor_scope":scope, "settled_black":settled, "donor_se_retired":not host._audio.has(DONOR_SE_LANE),
		"source_pcs":trace.map(func(row: Dictionary) -> int: return row.source_pc), "source_receipts":trace}

func run(location: Dictionary, action: Dictionary, host, provider: Variant) -> Dictionary:
	var scope: Dictionary = action.get("aya06_scope",{})
	if not _configure(host) or not _program.owns(location) or scope.get("id") != action.get("id") 			or not _running.is_empty() or not scope.get("source_owner") is String or scope.source_owner.is_empty():
		return _result(scope,false,[],"program_or_action_unbound")
	for k: String in ["scene","epoch","visit_id","step"]:
		if scope.get(k) != location.get(k):
			return _result(scope,false,[],"original_body_anchor_mismatch:"+k)
	var rows: Array = _program.scenes[scope.scene].groups.get(scope.step,[])
	if rows.is_empty():
		return _result(scope,false,[],"program_anchor_absent")
	if not _same(location):
		_new_owner(scope,host)
	_running = scope
	var serial := _serial
	var receipts: Array[Dictionary] = []
	var fx := _fx(provider)
	_effects_enabled = fx.get("effects_enabled",true) == true
	if scope.has("entry_06c"):
		var stage: Dictionary = host._stage.snapshot()
		var natural_black: bool = stage.get("background",{}).get("asset",{}).get("solid_color",-1) == 0
		if scope.entry_06c == "completed_06b_original_black" and (not natural_black or not stage.get("layers",{}).is_empty()):
			_running = {}
			return _result(scope,false,receipts,"06c_original_predecessor_not_black")
	if scope.has("eye_entry"):
		if not _eye_ready:
			_running = {}
			return _result(scope,false,receipts,"eye_sidecar_not_configured")
		var eye_result: Dictionary = await _eye.play(scope,host,fx)
		receipts.append({"pc":1591,"op":"eyecatch","result":eye_result,"elapsed_ms":_clock})
		if not _fence(serial,host) or eye_result.get("ok") != true:
			if serial == _serial:
				_running = {}
			return _result(scope,false,receipts,eye_result.get("status","eye_interrupted"))
	for row: Dictionary in rows:
		var site: Dictionary = row.origin_site
		var op: String = site.native
		var result: Dictionary = {"ok":true,"status":"source_prepared"}
		if row.has("present"):
			result = {"ok":_install(int(row.present),host),
				"status":"attested_stable_page" if row.get("checkpoint_only") == true else "current_page"}
		elif row.has("render"):
			result = {"ok":_submit(row.render,int(site.start),host,_skip(provider)),"status":"source_task_submitted"}
		elif op in ["op91","op85"]:
			result = {"ok":await _wait_page(serial,host,provider),
				"status":"source_actor_motion_waited" if op == "op85" else "source_task_waited"}
		elif op == "op20":
			result = {"ok":await _wait_delay(int(row.wait_ms),serial,host,provider),"status":"source_timer_waited"}
		elif op in ["op114","op115"]:
			result = await _window(row,scope,serial,host,provider)
		elif row.has("verified_audio_program_id"):
			result = await _audio(row,scope,host,provider)
		elif op == "op60":
			_haze_start = _clock
			_haze_rows = preload("res://formal/otr_06a_haze_rows.gd").new()
			result.status = "persistent_original_haze_started"
		elif op == "op64":
			result.status = "persistent_original_haze_retired"
		receipts.append({"pc":site.start,"op":op,"result":result,"elapsed_ms":_clock})
		if not _fence(serial,host) or result.get("ok") != true or not _fault.is_empty():
			if serial == _serial:
				_running = {}
			return _result(scope,false,receipts,"%s:%s %s"%[site.start,result.get("status"),_fault])
	_running = {}
	return _result(scope,true,receipts)

func has_body_checkpoint(ref: Dictionary, host) -> bool:
	return ref.get("source") == "OTR" and ref.get("scene") == Program.EARLY_06C 		and _configure(host) and not _program.line_checkpoint(ref).is_empty()

func restore_line(ref: Dictionary, host, snapshot: Dictionary = {}, source_owner: Variant = "", effects_enabled := true) -> bool:
	if ref.get("source") != "OTR" or (not Program.SCENES.has(ref.get("scene")) and ref.get("scene") != Program.EARLY_06C):
		return true
	if not _configure(host):
		return false
	var line := _program.line_checkpoint(ref)
	if line.is_empty():
		return true # older packs and chapter-entry (not-yet-line) tickets
	var scope := ref.duplicate(false)
	scope["source_owner"] = source_owner if source_owner is String and not source_owner.is_empty() else "otr-aya06/" + str(ref.get("epoch",""))
	_new_owner(scope,host)
	_effects_enabled = effects_enabled
	var installed := _install(int(line.frame),host)
	return installed and (not line.has("bgm") or _restore_track(scope,int(line.bgm),host,snapshot))
	
func _restore_track(scope: Dictionary, track: int, host, snapshot: Dictionary) -> bool:
	var rt = host._otr_audio_bridge.runtime
	if not rt.bind_owner(scope.epoch,scope.source_owner):
		return false
	rt.track = track
	var active_legacy: AudioStreamPlayer = host._audio.get("bgm")
	if track == 0:
		if is_instance_valid(active_legacy):
			host._stop_sound("bgm")
		host._bgm_successor = ""
		return true
	var pc := int(TRACK_ANCHOR[scope.scene].get(track,-1))
	var r: Dictionary = rt.program.lookup("otr-source:%s:%d"%[scope.scene,pc])
	if r.is_empty() or r.media.is_empty():
		return false
	# A separately authenticated 06C audio bookmark can already own this
	# decoded player and its remaining fade. Keep its timeline on readback.
	if scope.scene == Program.EARLY_06C and rt.bgm.get("source_row_id") == r.id:
		var already: AudioStreamPlayer = rt._owner_player(host,rt.BG)
		var bound_path: String = host._audio_paths.get(rt.BG,"")
		if is_instance_valid(already) and r.media.any(func(item: Dictionary) -> bool: return item.get("path") == bound_path):
			return true
	if host._muted:
		return true
	var native: Dictionary = snapshot.get("sounds",{}).get(rt.BG,{})
	var legacy: Dictionary = snapshot.get("sounds",{}).get("bgm",{})
	var saved := native if not native.is_empty() else legacy
	var had_background := not saved.is_empty()
	var media: Array = r.media
	var choice: Dictionary = media[0]
	var offset := 0.0
	var volume := 0.0
	for m: Dictionary in media:
		if saved.get("path") == m.path:
			var ss: AudioStream = rt._stream(host,m)
			if ss != null and not is_zero_approx(float(saved.get("position",0))):
				offset = clampf(float(saved.position),0.0,maxf(0.0,ss.get_length()-0.03))
			choice = m
			break
	if had_background:
		volume = clampf(float(saved.get("volume_db",0.0)),-100,0)
	if is_instance_valid(active_legacy):
		host._stop_sound("bgm")
	host._bgm_successor = ""
	# A genuine new save taken with audio disabled intentionally does not
	# regain BGM on readback. For older c69 snapshots an incorrect but
	# nonempty track is replaced with the correct original at start.
	var old_cache: Dictionary = snapshot.get("otr_source_audio_cache",{})
	if not had_background and old_cache.get("track") == track and old_cache.get("bgm",{}).get("phase") == "configuration_denied":
		return true
	var loop: bool = media.size() == 1 or choice == media[-1]
	var pt: AudioStreamPlayer = rt._start(host,rt.BG,choice,loop,volume,offset)
	if not is_instance_valid(pt):
		return false
	rt.serial += 1
	var stamp: int = rt.serial
	rt.bgm = {"track":track,"owner":scope.source_owner,"serial":stamp,"phase":"loop" if loop else "intro",
		"source_row_id":r.id,"volume_db":volume,"intro_media":media[0],"loop_media":media[-1]}
	if not loop:
		pt.finished.connect(func(): rt._bgm_finished(host,pt,stamp),CONNECT_ONE_SHOT)
	return true


# A native overlay samples each surface once. At the one replacement boundary
# schedule a single redraw of both affected surfaces without moving its clock.
var _pose_pairs := {}
var _poses_changed := false

# These source pages are plain, independently tinted TextureRects. Keep their
# own z order and material. A pair may share one live track during a dissolve.
var _pose_targets := {}


func _begin_poses(host, former: Dictionary, incoming: Dictionary, site: int, render: Dictionary) -> void:
	_pose_pairs.clear()
	_pose_targets.clear()
	_poses_changed = false
	if former.is_empty() or incoming.is_empty():
		return
	var context := PortraitHooks.Motion.stock_context(host._stage)
	if context.is_empty():
		context = PortraitHooks.Motion.aya06_context(host._stage,self,site,render)
	if context.is_empty():
		return
	for key: String in former:
		if not incoming.has(key):
			continue
		var left: Dictionary = former[key]
		var right: Dictionary = incoming[key]
		var previous := PortraitHooks.Pages.previous(left.node,left.asset)
		if PortraitHooks.Pages.mode(context,previous,right.node,right.asset) != "pose":
			continue
		var name := "0:"+key
		_pose_pairs[name] = [left.node,right.node]
		# Native mosaic samples one page at a time, changing at exactly half
		# its duration. Only account its elapsed time at physical publication.
		if int(render.effect.type) == 2:
			continue
		var old: TextureRect = left.node
		var incoming_node: TextureRect = right.node
		_pose_targets[name] = [incoming_node.texture,incoming_node.position,incoming_node.size]
		incoming_node.texture = old.texture
		incoming_node.position = old.position
		incoming_node.size = old.size
		HD.page_actor(incoming_node)


func _cut_poses(host) -> void:
	if _poses_changed or _pose_pairs.is_empty():
		return
	_poses_changed = true
	if _pose_targets.is_empty():
		return
	for key: String in _pose_targets:
		var target: Array = _pose_targets[key]
		for node: TextureRect in _pose_pairs[key]:
			node.texture = target[0]
			node.position = target[1]
			node.size = target[2]
			HD.page_actor(node)
	_live_pages.cut_to_target(host._stage)
	_pose_targets.clear()
	for surface: SubViewport in _surfaces:
		if is_instance_valid(surface) and surface.render_target_update_mode != SubViewport.UPDATE_ALWAYS:
			surface.render_target_update_mode = SubViewport.UPDATE_ONCE
