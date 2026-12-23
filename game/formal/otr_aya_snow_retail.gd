extends RefCounted

const Visuals = preload("res://formal/otr_aya_snow_retail_data.gd")
const STAGE_SIZE := Vector2(800, 600)
const PARTICLES := 30
const BYTES_PER_FRAME := PARTICLES * 6

var stage
var selected_page := -1
var start_ms := -1
var current_frame := -1
var positions := PackedByteArray()
var restored_positions := PackedByteArray()
var restored_seed := false
var stage_clip: Control
var textures: Array[Texture2D] = []
var visible_particles: Node2D
var transition_particles: Array[CanvasItem] = []


func _init(host) -> void:
	stage = host


func running() -> bool:
	return selected_page >= 0


func start(page: int, now_ms: int, from_bookmark := false) -> bool:
	if page not in [0, 1] or now_ms < 0:
		return false
	if textures.is_empty():
		for png: String in Visuals.TEXTURES:
			var image := Image.new()
			if image.load_png_from_buffer(Marshalls.base64_to_raw(png)) != OK:
				textures.clear()
				return false
			textures.append(ImageTexture.create_from_image(image))
		positions = Marshalls.base64_to_raw(Visuals.FRAMES).decompress(Visuals.BYTES, FileAccess.COMPRESSION_DEFLATE)
	if positions.size() != Visuals.BYTES or textures.size() != 5:
		textures.clear()
		return false
	if from_bookmark and restored_positions.is_empty():
		restored_positions = Marshalls.base64_to_raw(Visuals.RESTORE_FRAMES).decompress(Visuals.RESTORE_BYTES, FileAccess.COMPRESSION_DEFLATE)
		if restored_positions.size() != Visuals.RESTORE_BYTES:
			restored_positions.clear()
			return false
	retire()
	restored_seed = from_bookmark
	selected_page = page
	start_ms = now_ms
	stage_clip = Control.new()
	stage_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stage_clip.clip_contents = true
	stage.add_child(stage_clip)
	stage.move_child(stage_clip, stage._layers.get_index())
	visible_particles = _particle_nodes(stage_clip, 0)
	return true


func _particle_nodes(parent: Node, index: int) -> Node2D:
	var layer := Node2D.new()
	layer.name = "OtrAyaSourceSnow"
	parent.add_child(layer)
	parent.move_child(layer, index)
	for i: int in PARTICLES:
		var sprite := Sprite2D.new()
		sprite.centered = false
		sprite.hide()
		layer.add_child(sprite)
	return layer


func bind_transition(targets: Array[SubViewport], physical: Array[int]) -> void:
	transition_particles.clear()
	if not running():
		return
	for i: int in targets.size():
		if physical[i] == selected_page:
			# The first node is the black canvas and the second is the background.
			transition_particles.append(_particle_nodes(targets[i], 2))
	current_frame = -1


func _pose(layer: CanvasItem, samples: PackedByteArray, offset: int) -> void:
	for i: int in PARTICLES:
		var sprite := layer.get_child(i) as Sprite2D
		var at := offset + i * 6
		var alpha := samples[at + 5]
		var xy := Vector2(samples.decode_s16(at), samples.decode_s16(at + 2))
		var texture := textures[samples[at + 4]]
		sprite.visible = alpha > 0 and Rect2(xy,texture.get_size()).intersects(Rect2(Vector2.ZERO,STAGE_SIZE))
		if sprite.visible:
			sprite.texture = texture
			sprite.position = xy
			sprite.modulate.a = float(alpha) / 255.0


func update(now_ms: int, shown_page: int, transition: bool) -> void:
	if not running():
		return
	var bounds: Rect2 = stage._scaled_rect(Rect2(Vector2.ZERO, STAGE_SIZE), STAGE_SIZE)
	stage_clip.position = bounds.position
	stage_clip.size = bounds.size
	visible_particles.scale = bounds.size / STAGE_SIZE
	visible_particles.visible = shown_page == selected_page and not transition
	var samples := restored_positions if restored_seed else positions
	var frame_count := samples.size() / BYTES_PER_FRAME
	var frame := maxi(0, now_ms - start_ms) / 80
	if frame >= frame_count:
		# For extended idle, reuse the settled section of the original seeded state.
		frame = 250 + (frame - 250) % (frame_count - 250)
	if frame == current_frame:
		return
	current_frame = frame
	var offset := frame * BYTES_PER_FRAME
	_pose(visible_particles, samples, offset)
	for layer: CanvasItem in transition_particles:
		if is_instance_valid(layer) and not layer.is_queued_for_deletion():
			_pose(layer, samples, offset)
			(layer.get_parent() as SubViewport).render_target_update_mode = SubViewport.UPDATE_ONCE


func stop(page: int) -> bool:
	if selected_page != page:
		return false
	retire()
	return true


func revert_transition() -> void:
	transition_particles.clear()
	current_frame = -1


func retire() -> void:
	selected_page = -1
	start_ms = -1
	current_frame = -1
	if is_instance_valid(stage_clip):
		stage_clip.hide()
		stage_clip.queue_free()
	stage_clip = null
	visible_particles = null
	for layer: CanvasItem in transition_particles:
		if is_instance_valid(layer):
			layer.hide()
			layer.queue_free()
	transition_particles.clear()
