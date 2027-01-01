extends RefCounted
## Structural checks for the state consumed by the NP draw and motion workers.
## Material identity, retired portraits and audio belong to the live presenter.


static func valid(value: Dictionary) -> bool:
	if not value.get("visible") is bool:
		return false
	for field: String in ["background", "actors", "pending", "film", "wave", "eye", "scroll",
			"sprite_motion", "quake", "face_state", "meta", "font", "audio"]:
		if not value.get(field) is Dictionary:
			return false
	var bg: Dictionary = value.background
	if not _integer(bg.get("color", 0)) or not _point(bg.get("point", [0, 0])) or not bg.get("row", {}) is Dictionary:
		return false
	if not value.eye.is_empty() and (not _unit(value.eye.get("amount")) or not value.eye.get("row") is Dictionary):
		return false
	if not value.film.is_empty() and (not _integer(value.film.get("rgb")) or not _integer(value.film.get("strength"))):
		return false
	var scroll: Dictionary = value.scroll
	if not scroll.is_empty() and (bg.get("row", {}).is_empty() or not _elapsed(scroll) or not _duration(scroll)
			or not _point(scroll.get("from")) or not _point(scroll.get("to"))):
		return false
	if not value.quake.is_empty() and not _shake(value.quake):
		return false
	for layer: Dictionary in [value.actors, value.pending]:
		for key: Variant in layer:
			var actor: Variant = layer[key]
			if not key is String or not key.is_valid_int() or not actor is Dictionary \
					or not actor.get("row") is Dictionary or not _point(actor.get("point")) \
					or not _unit(actor.get("opacity", 1.0)) or not _integer(actor.get("z", 0)) \
					or not actor.get("face_alias", "") is String or not actor.get("deferred_draw", false) is bool:
				return false
	for key: Variant in value.sprite_motion:
		var motion: Variant = value.sprite_motion[key]
		# Only a displayed actor has a pose for the shake to update.
		if not value.actors.has(key) or not value.actors[key].has("opacity") or not motion is Dictionary \
				or not _point(motion.get("origin")) or not _shake(motion):
			return false
	return _face(value.face_state, value.meta)


static func _face(face: Dictionary, meta: Dictionary) -> bool:
	var bindings: Variant = meta.get("face_bindings", {})
	if not bindings is Dictionary or not meta.get("face_binding_order", []) is Array \
			or not meta.get("face_message_visible", true) is bool or meta.get("face_time_zone", 0) not in [0, 1, 2, 3]:
		return false
	for name: Variant in bindings:
		var item: Variant = bindings[name]
		if not name is String or (not item is String and (not item is Dictionary \
				or not item.get("alias") is String or not item.get("node", "") is String)):
			return false
	for field: String in ["status", "node", "alias", "speaker_sha", "asset_key", "source_canonical_id"]:
		if face.has(field) and not face[field] is String:
			return false
	for field: String in ["use_id", "material_use_id"]:
		if face.has(field) and not _integer(face[field]):
			return false
	if face.get("status") in ["displayed_highres", "displayed_original"]:
		return face.has("use_id") and face.get("original_branch") in ["ordinary_slot_fallback", "explicit_binding"] \
			and face.get("highres") is bool and face.highres == (face.status == "displayed_highres")
	return true


static func _shake(job: Dictionary) -> bool:
	if not _elapsed(job) or not job.get("sustained", false) is bool:
		return false
	if not job.get("sustained", false):
		return not job.has("release_tick") and not job.has("release_length") \
			and _duration(job) and _point(job.get("amplitude"))
	# The stop operation installs both fields together. A zero length would
	# divide by zero on the first sample, even if the game is still paused.
	if job.has("release_tick") or job.has("release_length"):
		return _integer(job.get("release_tick")) and job.release_tick >= 0 \
			and _integer(job.get("release_length")) and job.release_length > 0
	return true


static func _elapsed(job: Dictionary) -> bool:
	return _number(job.get("elapsed_ms")) and job.elapsed_ms >= 0.0


static func _duration(job: Dictionary) -> bool:
	return _number(job.get("duration_ms")) and job.duration_ms >= 0.0


static func _point(value: Variant) -> bool:
	return value is Array and value.size() == 2 and _number(value[0]) and _number(value[1]) \
		and Vector2(value[0], value[1]).is_finite()


static func _unit(value: Variant) -> bool:
	return _number(value) and value >= 0.0 and value <= 1.0


static func _integer(value: Variant) -> bool:
	return _number(value) and value == int(value)


static func _number(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value))
