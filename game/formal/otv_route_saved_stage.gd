extends RefCounted

const SCHEMA := "wingless-otv-route-stage/1"
const Layers := preload("res://formal/otv_saved_layers.gd")


static func capture(stage) -> Dictionary:
	return {
		"schema": SCHEMA, "scene": stage._entry.scene, "epoch": stage._entry.epoch,
		"visit_id": stage._entry.visit_id, "cursor": stage._cursor,
		"front": _sprites(stage._front_rows), "spare": _sprites(stage._spare_rows),
		"actors": _actors(stage.actors._actors), "staged_actors": _actors(stage.actors._staged),
		"actor_cursor": stage.actors._cursor, "jobs": _jobs(stage),
		"effects": stage._effects.duplicate(true), "quake": stage._quake.duplicate(true),
		"clock": stage._clock, "cover": stage._cover.color, "cover_state": stage._cover_state.duplicate(true),
		"window": stage._window_state.duplicate(true), "eye_state": stage._eye_state.duplicate(true),
		"eye_nodes": _eye(stage), "capture_rows": stage.saved_capture.duplicate(true),
		"particles": _particles(stage), "particle_source": stage.saved_particle_source.duplicate(true),
	}


static func _sprites(table: Dictionary) -> Dictionary:
	var result := {}
	for slot: String in table:
		var row: Dictionary = table[slot]
		var node: Sprite2D = row.node
		var shade: ShaderMaterial = node.material
		var rule_enabled: bool = shade.get_shader_parameter("use_rule") == true
		result[slot] = {
			"origin": row.saved_origin.duplicate(true), "rule": row.get("saved_rule", {}).duplicate(true),
			"instance": row.instance, "priority": row.priority, "alpha": row.alpha, "scale": row.scale,
			"position": node.position, "z": node.z_index, "color": node.modulate,
			"rule_enabled": rule_enabled,
			"rule_reverse": shade.get_shader_parameter("reverse_rule") == true,
			"rule_progress": float(shade.get_shader_parameter("rule_progress")) if rule_enabled else 0.0,
		}
	return result


static func _actors(table: Dictionary) -> Dictionary:
	var result := {}
	for slot: String in table:
		var actor: Dictionary = table[slot]
		var entry := {}
		for field: String in Layers.ACTOR_FIELDS:
			entry[field] = actor[field]
		result[slot] = entry.duplicate(true)
	return result


static func _jobs(stage) -> Dictionary:
	var result := {}
	for slot: String in stage._sprite_jobs:
		var job: Dictionary = stage._sprite_jobs[slot]
		var plain := job.duplicate(false)
		plain.erase("row")
		for owner: String in stage._front_rows:
			if stage._front_rows[owner].node == job.row.node:
				plain["owner"] = owner
				break
		if plain.has("owner"):
			result[slot] = plain.duplicate(true)
	return result


static func _eye(stage) -> Array:
	var result := []
	for item: Dictionary in stage._eye_nodes:
		var tex: AtlasTexture = item.node.texture
		result.append({"origin": item.source.duplicate(true), "region": tex.region, "rect": item.rect.duplicate()})
	return result


static func _particles(stage) -> Array:
	var result := []
	for item: Dictionary in stage._particles:
		result.append({"position": item.node.position, "speed": item.speed, "alpha": item.alpha,
			"color": item.node.modulate})
	return result


static func matches(state: Variant, runtime: Dictionary) -> bool:
	var prefix: Variant = runtime.get("otv_source_prefix")
	if not state is Dictionary or not prefix is Dictionary or not prefix.get("completed") is Array \
			or not runtime.get("reference") is Dictionary or not is_same(state.get("scene"), runtime.reference.get("scene")) \
			or not is_same(state.get("epoch"), runtime.get("epoch")) or not is_same(state.get("visit_id"), runtime.get("visit_id")):
		return false
	var done := {}
	for id: Variant in prefix.completed:
		if not id is String or done.has(id):
			return false
		done[id] = true
	return _valid(state, done)


static func _valid(state: Dictionary, done: Dictionary) -> bool:
	if not is_same(state.get("schema"), SCHEMA) or not state.get("scene") is String:
		return false
	for key: String in ["cursor", "actor_cursor"]:
		if not state.get(key) is int or state[key] < 0:
			return false
	for key: String in ["front", "spare", "actors", "staged_actors", "jobs", "effects",
			"quake", "cover_state", "window", "eye_state", "capture_rows", "particle_source"]:
		if not state.get(key) is Dictionary:
			return false
	for key: String in ["eye_nodes", "particles"]:
		if not state.get(key) is Array:
			return false
	return state.get("cover") is Color and state.get("clock") is float and Layers.valid(state, done)


static func restore(stage, data: Dictionary, admit: Dictionary, done: Dictionary) -> bool:
	var finished_stage := 0
	var finished_actors := 0
	var ids: Array = []
	var recent_moves := {}
	var scene: String = admit.scene
	if not stage._scenes.has(scene) or not is_same(data.get("scene"), scene) or not is_same(data.get("visit_id"), admit.get("visit_id")) \
			or not _valid(data, done):
		return false
	stage._entry = admit.duplicate(true)
	stage._scene_rows = stage._scenes[scene].rows
	if scene == "M09_01":
		stage._scene_rows = stage._scene_rows.filter(func(r): return int(r.site.offset) < 147019)
	for row: Dictionary in stage._scene_rows:
		if done.has(row.id):
			finished_stage += 1
			stage._scene_receipts.append({"id": row.id, "site": row.site.offset, "task": row.task})
		if row.kind.begins_with("Character"):
			var actor_id := "otv-character:%s:%d" % [scene, int(row.site.offset)]
			ids.append(actor_id)
			if done.has(row.id):
				finished_actors += 1
				if row.kind == "CharacterMove":
					var move_row: Dictionary = stage.actors._pins.get(actor_id, {}).get("row", {})
					for child: Dictionary in move_row.get("children", []):
						recent_moves[str(int(child.actor_instance))] = {
							"scene": scene, "offset": int(row.site.offset),
							"time": float(move_row.source_fields.Time), "position": child.fields.Position,
						}
	if finished_stage != data.cursor or finished_actors != data.actor_cursor:
		return false
	stage._cursor = finished_stage
	stage.actors._admission = admit.duplicate(true)
	stage.actors._allowed = ids
	stage.actors._cursor = finished_actors
	var actor_clearance := _last_actor_clearance(stage, scene, done)
	if not _put_sprites(stage, data.front, stage._front_rows, stage._front, false) \
			or not _put_sprites(stage, data.spare, stage._spare_rows, stage._spare, true) \
			or not _put_actors(stage, data.actors, stage.actors._actors, stage.actors._front_node, false, actor_clearance, recent_moves) \
			or not _put_actors(stage, data.staged_actors, stage.actors._staged, stage.actors._spare_node, true, actor_clearance):
		return false
	for slot: String in data.jobs:
		var job: Dictionary = data.jobs[slot].duplicate(true)
		job["row"] = stage._front_rows[job.owner]
		if job.has("source_updates"):
			# Large counters or a bad alpha increment could leave the next
			# SpriteMoveEnd waiting indefinitely. Recheck the source clock.
			var fields: Dictionary = job.row.raw_fields
			var ticks := maxi(int(float(fields.get("Time", 30)) / 2.0), 1)
			if fields.get("FadeIn", 0) != 1 or not is_equal_approx(job.source_alpha_step, stage._native_f32(255.0 / ticks)) \
					or job.source_updates != floori(job.elapsed * stage.SPRITE_BG_UPDATE_HZ):
				return false
		job.erase("owner")
		stage._sprite_jobs[slot] = job
	stage._cover.color = data.cover
	stage._cover_state = data.cover_state.duplicate(true)
	stage._window_state = data.window.duplicate(true)
	if data.window.get("visible") == false:
		stage._window.hide()
	stage._eye_state = data.eye_state.duplicate(true)
	for item: Dictionary in data.eye_nodes:
		var texture: Texture2D = _texture(stage, item.origin)
		if texture == null:
			return false
		var atlas := AtlasTexture.new()
		atlas.atlas = texture
		atlas.region = item.region
		stage._eye_part(atlas, item.rect, item.origin)
	if not _restore_effects(stage, data):
		return false
	stage._clock = data.clock
	stage._quake = data.quake.duplicate(true)
	stage._layout_overlay()
	stage._refresh()
	stage._process(0.0)
	stage.show()
	return true


static func _same_or_previous(stage, scene: String) -> bool:
	# An entry can carry the final page of the immediately preceding chapter.
	return scene == stage._entry.scene or stage._route.get(scene, {}).get("source_target") == stage._entry.scene


static func _row(stage, identity: Dictionary) -> Dictionary:
	var id: String = str(identity.get("id", ""))
	if not id.begins_with("otv-stage:" + str(identity.get("scene", "")) + ":") or not _same_or_previous(stage, identity.scene):
		return {}
	return stage.saved_row_index.get(id, {}).duplicate(true)


static func _texture(stage, identity: Dictionary) -> Texture2D:
	var row := _row(stage, identity)
	if row.is_empty():
		return null
	var binding: Dictionary = stage._binding(row, [identity.get("role")])
	if binding.is_empty() or binding.use_id != identity.get("use_id") or binding.asset_key != identity.get("key"):
		return null
	return stage.saved_texture(identity, binding, row)


static func _put_sprites(stage, saved: Dictionary, table: Dictionary, parent: SubViewport, staged: bool) -> bool:
	for slot: String in saved:
		var item: Dictionary = saved[slot]
		var row := _row(stage, item.origin)
		var texture := _texture(stage, item.origin)
		if row.is_empty() or texture == null:
			return false
		var fields: Dictionary = row.fields_first_occurrence
		var number := int(fields.Texture) + (10000000 if staged else 0)
		# During same-slot replacement the outgoing layer has a negative key.
		if item.instance != number and (staged or item.instance != -number - 1):
			return false
		var binding: Dictionary = stage._binding(row, [item.origin.role])
		var active: Dictionary = stage._new_sprite(row, binding, texture, parent, staged)
		for name: String in ["instance", "priority", "alpha", "scale"]:
			active[name] = item[name]
		active["saved_origin"] = item.origin.duplicate(true)
		var node: Sprite2D = active.node
		node.position = item.position
		active["device_position"] = [node.position.x, node.position.y]
		node.z_index = item.z
		node.scale = Vector2(active.native_size[0], active.native_size[1]) / texture.get_size() * active.scale
		node.modulate = item.color
		if item.rule_enabled:
			var mask := _texture(stage, item.rule)
			if mask == null:
				return false
			active["saved_rule"] = item.rule.duplicate(true)
			node.material.set_shader_parameter("rule_texture", mask)
			node.material.set_shader_parameter("use_rule", true)
			node.material.set_shader_parameter("reverse_rule", item.rule_reverse)
			node.material.set_shader_parameter("rule_progress", item.rule_progress)
		table[slot] = active
	return true


static func _last_actor_clearance(stage, scene: String, done: Dictionary) -> Dictionary:
	var current: Dictionary = stage._route.get(scene, {})
	if current.is_empty():
		return {}
	var cutoff := -1
	for row: Dictionary in stage._scene_rows:
		if done.has(row.id) and row.kind == "FadeOut" and row.fields_first_occurrence.get("SpriteDelete") == 1:
			cutoff = int(row.site.offset)
	if cutoff >= 0:
		return {"index":int(current.source_read_bank_index),"offset":cutoff}
	# Ordinary owned NextScene requires a completed predecessor stage.
	# The M09_01 movie and its separately owned jump are outside this rule.
	for prior: Dictionary in stage._route.values():
		if prior.source_target != scene or prior.scene == "M09_01" \
				or int(prior.source_read_bank_index) + 1 != int(current.source_read_bank_index):
			continue
		for row: Dictionary in stage._scenes[prior.scene].rows:
			if row.kind == "FadeOut" and row.fields_first_occurrence.get("SpriteDelete") == 1:
				cutoff = int(row.site.offset)
		if cutoff >= 0:
			return {"index":int(prior.source_read_bank_index),"offset":cutoff}
	return {}


static func _put_actors(stage, saved: Dictionary, table: Dictionary, parent: Node2D, staged: bool,
		clearance := {}, recent_moves := {}) -> bool:
	for slot: String in saved:
		var item: Dictionary = saved[slot]
		var identity: Dictionary = item.saved_origin
		var pin: Dictionary = stage.actors._pins.get(identity.get("id"), {})
		if pin.is_empty() or pin.scene != identity.get("scene"):
			return false
		var child: Dictionary = {}
		for candidate: Dictionary in pin.row.children:
			if str(int(candidate.actor_instance)) == slot and candidate.get("pose_binding", {}).get("use_id") == identity.get("use_id"):
				child = candidate
				break
		if child.is_empty():
			return false
		if not clearance.is_empty():
			var origin_index: int = stage._route[pin.scene].source_read_bank_index
			if origin_index < clearance.index or (origin_index == clearance.index and int(pin.row.source_site.offset) < clearance.offset):
				continue
		if not _same_or_previous(stage, pin.scene) or (not item.action.is_empty() \
				and not stage.actors._model.definitions.has(str(item.action.id))):
			return false
		var texture: Texture2D = stage.actors._texture(child.pose_binding, pin.row, pin.scene)
		if texture == null or stage.actors.saved_texture_fingerprint != identity.get("fingerprint") \
				or not stage.actors._open(table, parent, child, texture, staged, pin.row.source_fields):
			return false
		var actor: Dictionary = table[slot]
		for field: String in Layers.ACTOR_FIELDS:
			actor[field] = item[field].duplicate(true) if item[field] is Dictionary else item[field]
		_restore_move_clock(actor, pin, recent_moves.get(slot, {}))
		stage.actors._draw(actor)
	return true


static func _restore_move_clock(actor: Dictionary, pose_pin: Dictionary, command: Dictionary) -> void:
	var move: Dictionary = actor.move
	if move.is_empty() or move.has("device_from") or command.is_empty():
		return
	if pose_pin.scene == command.scene and int(pose_pin.row.source_site.offset) >= command.offset:
		return
	var target: Array = command.position
	if move.to != Vector2(target[0],target[1]):
		return
	var previous_duration: float = command.time / 60.0
	var original_duration := floorf(command.time / 2.0) / 60.0
	if original_duration <= 0.0 or not is_equal_approx(float(move.duration),previous_duration):
		return
	# Old saves used the authored count directly. Preserve the displayed
	# fraction when resuming at the native component-update rate.
	actor.move = move.duplicate(true)
	actor.move.elapsed = float(move.elapsed) * original_duration / previous_duration
	actor.move.duration = original_duration


static func _restore_effects(stage, state: Dictionary) -> bool:
	if not state.particle_source.is_empty():
		var row := _row(stage, state.particle_source)
		if row.get("kind") != "EffectStart" or row.fields_first_occurrence.EffectNumber[0] != 52 \
				or state.particle_source.role != "effect-particle-atlas-lightball" or _texture(stage, state.particle_source) == null \
				or not stage._effect_start(row) or stage._particles.size() != state.particles.size():
			return false
		for index: int in stage._particles.size():
			var particle: Dictionary = stage._particles[index]
			var saved: Dictionary = state.particles[index]
			particle.node.position = saved.position
			particle.node.modulate = saved.color
			particle.speed = saved.speed
			particle.alpha = saved.alpha
	stage._effects = state.effects.duplicate(true)
	if stage._effects.has("57"):
		var frame: Dictionary = state.capture_rows
		if not frame.has("sprites") or not frame.has("actors"):
			return false
		stage._capture = stage._page()
		var table := {}
		var people := {}
		if not _put_sprites(stage, frame.sprites, table, stage._capture, false) \
				or not _put_actors(stage, frame.actors, people, stage._capture.get_node("rows"), false):
			return false
		stage._mat.set_shader_parameter("capture_page", stage._capture.get_texture())
	stage.saved_capture = state.capture_rows.duplicate(true)
	return true
