extends RefCounted
## Validate the fields read by the restored stage and its first process ticks.
## The catalog still verifies the actual texture, pose and source binding.

const ACTOR_FIELDS := ["saved_origin", "base", "color", "priority", "fade_gain",
	"fade", "action", "move", "generation"]


static func valid(state: Dictionary, done: Dictionary) -> bool:
	var count := 0
	for id: Variant in done:
		if not id is String:
			return false
		if id.begins_with("otv-stage:"):
			count += 1
	if count != state.cursor or state.actor_cursor > count:
		return false
	# Chapter cards can carry a previous page. The first card starts empty.
	# Body dialogue needs a picture, an actor, a capture or an opaque cover.
	if count > 0 and state.front.is_empty() and state.actors.is_empty() \
			and state.cover.a < 1.0 and not state.effects.has("57"):
		return false
	if not _color(state.cover) or not is_finite(state.clock) or state.clock < 0.0:
		return false
	if not state.window.is_empty() and not state.window.get("visible") is bool:
		return false
	for sprites: Dictionary in [state.front, state.spare]:
		if not _sprites(sprites, state.scene, done):
			return false
	for people: Dictionary in [state.actors, state.staged_actors]:
		if not _actors(people, state.scene, done):
			return false
	for slot: Variant in state.jobs:
		if not slot is String or not _job(state.jobs[slot], state.front):
			return false
	var quake: Dictionary = state.quake
	if not quake.is_empty() and (not _clock(quake) or not _parameters(quake, 2)):
		return false
	return _effects(state, done)


static func _number(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))


static func _unit(value: Variant) -> bool:
	return _number(value) and value >= 0 and value <= 1


static func _vector(value: Variant) -> bool:
	return value is Vector2 and value.is_finite()


static func _color(value: Variant) -> bool:
	return value is Color and is_finite(value.r) and is_finite(value.g) and is_finite(value.b) and is_finite(value.a)


static func _clock(job: Dictionary) -> bool:
	return _number(job.get("duration")) and job.duration > 0 and _number(job.get("elapsed")) \
		and job.elapsed >= 0 and job.elapsed <= job.duration


static func _origin(value: Variant, scene: String, done: Dictionary, actor := false) -> bool:
	if not value is Dictionary or not value.get("scene") is String or not value.get("id") is String \
			or not value.get("fingerprint") is String or value.fingerprint.is_empty() \
			or not _number(value.get("use_id")) or value.use_id <= 0:
		return false
	var prefix := "otv-character:" if actor else "otv-stage:"
	if not value.id.begins_with(prefix + value.scene + ":"):
		return false
	if value.scene == scene and not done.has("otv-stage:" + value.id.trim_prefix(prefix)):
		return false
	return actor or (value.get("role") is String and value.get("key") is String and value.get("unified") is bool)


static func _sprites(rows: Dictionary, scene: String, done: Dictionary) -> bool:
	for slot: Variant in rows:
		var item: Variant = rows[slot]
		if not slot is String or not item is Dictionary or not item.get("instance") is int \
				or str(item.instance) != slot or not _origin(item.get("origin"), scene, done) \
				or item.origin.role not in ["stage-background", "staged-picture", "stage-sprite"] \
				or not item.get("priority") is int or not _unit(item.get("alpha")) or not _number(item.get("scale")) \
				or not _vector(item.get("position")) or not _color(item.get("color")) \
				or not item.get("z") is int or item.z < -4096 or item.z > 4096 \
				or not item.get("rule_enabled") is bool or not item.get("rule", {}) is Dictionary:
			return false
		if item.rule_enabled and (not _origin(item.get("rule"), scene, done) \
				or not item.get("rule_reverse") is bool or not _unit(item.get("rule_progress"))):
			return false
	return true


static func _actors(rows: Dictionary, scene: String, done: Dictionary) -> bool:
	for slot: Variant in rows:
		var actor: Variant = rows[slot]
		if not slot is String or not actor is Dictionary or not _origin(actor.get("saved_origin"), scene, done, true) \
				or not _vector(actor.get("base")) or not _color(actor.get("color")) \
				or not actor.get("priority") is int or actor.priority < -4096 or actor.priority > 4096 \
				or not _unit(actor.get("fade_gain")) or not actor.get("generation") is int or actor.generation < 1 \
				or not actor.get("fade") is Dictionary or not actor.get("action") is Dictionary or not actor.get("move") is Dictionary:
			return false
		var fade: Dictionary = actor.fade
		if not fade.is_empty() and (not _clock(fade) or not _unit(fade.get("from")) \
				or not _unit(fade.get("to")) or not fade.get("delete") is bool):
			return false
		var action: Dictionary = actor.action
		if not action.is_empty() and (not action.get("id") is int or not _number(action.get("frame")) or action.frame < 0):
			return false
		var move: Dictionary = actor.move
		if not move.is_empty() and (not _clock(move) or not _vector(move.get("from")) or not _vector(move.get("to")) \
				or not _vector(move.get("device_from", Vector2.ZERO)) \
				or not _color(move.get("from_color")) or not _color(move.get("to_color"))):
			return false
	return true


static func _job(job: Variant, front: Dictionary) -> bool:
	if not job is Dictionary or not job.get("kind") is String or not job.get("owner") is String \
			or not front.has(job.owner) or not _clock(job):
		return false
	if job.get("kind") == "move":
		return not job.has("source_updates") and _vector(job.get("from")) and _vector(job.get("to")) \
			and _number(job.get("from_scale")) and _number(job.get("to_scale"))
	if not job.get("rule") is bool:
		return false
	if job.get("kind") == "fade_out":
		return not job.has("source_updates")
	if job.get("kind") != "fade_in" or not job.get("old_keys") is Array:
		return false
	for key: Variant in job.old_keys:
		if not key is String or key == job.owner:
			return false
	# Older slots interpolate over duration without the native tick counter.
	return not job.has("source_updates") or (job.source_updates is int and job.source_updates >= 0 \
		and _number(job.get("source_alpha")) and job.source_alpha >= 0 and job.source_alpha <= 100 \
		and _number(job.get("source_alpha_step")) and job.source_alpha_step > 0)


static func _parameters(effect: Dictionary, count: int) -> bool:
	if not effect.get("raw") is Dictionary or not effect.raw.get("Param") is Array or effect.raw.Param.size() < count:
		return false
	for i in count:
		if not _number(effect.raw.Param[i]):
			return false
	return true


static func _effects(state: Dictionary, done: Dictionary) -> bool:
	for key: Variant in state.effects:
		var item: Variant = state.effects[key]
		if not key is String or not item is Dictionary or not item.get("id") is int or str(item.id) != key \
				or not _number(item.get("elapsed")) or item.elapsed < 0 or not _number(item.get("fade")) or item.fade < 0 \
				or not item.get("retiring") is bool or not _unit(item.get("gain")):
			return false
		match key:
			"42", "53":
				for field: String in ["current", "target", "step", "stable"]:
					if not _number(item.get(field)):
						return false
			"40":
				if not _parameters(item, 2) or item.raw.Param[1] == 0:
					return false
			"57":
				var page: Dictionary = state.capture_rows
				if not item.get("outgoing_capture_consumed", false) is bool or not _parameters(item, 3) \
						or not _number(item.get("duration")) or not _number(item.get("zoom_target_y", 0.0)) \
						or not page.get("sprites") is Dictionary or not page.get("actors") is Dictionary \
						or not _sprites(page.sprites, state.scene, done) or not _actors(page.actors, state.scene, done):
					return false
			"52":
				if not _origin(state.particle_source, state.scene, done) or state.particles.size() != 200:
					return false
			_:
				return false
	if not state.effects.has("52") and (not state.particle_source.is_empty() or not state.particles.is_empty()):
		return false
	for particle: Variant in state.particles:
		if not particle is Dictionary or not _vector(particle.get("position")) or not _color(particle.get("color")) \
				or not _number(particle.get("speed")) or not _unit(particle.get("alpha")):
			return false
	for eye: Variant in state.eye_nodes:
		if not eye is Dictionary or not _origin(eye.get("origin"), state.scene, done) or not eye.get("region") is Rect2 \
				or not eye.region.is_finite() or not eye.get("rect") is Array or eye.rect.size() != 4:
			return false
		for value: Variant in eye.rect:
			if not _number(value):
				return false
	return true
