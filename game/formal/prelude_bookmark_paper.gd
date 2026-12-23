extends RefCounted
## 02_03g holds the same eight source atlases until the release at 2444.

const Domain := preload("res://formal/progress_domain.gd")
const SCENE := "02_03g.sob"
const SOURCE_SHA := "b6f36a50769cad5cf653e63b61d620fc73a07af0988ae29eea8db860fb5596b1"
const PAPER_PC := 412
const PAPER_SHA := "bb1f3736422062ea3cf178c547619e882c912117fadbf27202110e434c388d51"
const QUAKE_PC := 328
const QUAKE_SHA := "3375d76d1c6827ea77631b6b3d76bc13e6b2b9b9b45560f31083bec12c8fd8a7"
const BOOKMARK_SHA := "2eff3755a94655741883122f30eab6358f1a053dd60348fc62ef4ef8d5f8853a"
const FIRST_DISPLAY_PC := 456
const LAST_PAPER_DISPLAY_PC := 2192
# Original stage waits after the two flashes split the displayed paper phase.
const PAPER_PHASES := [PAPER_PC, 892, 1200]


static func has_payload(stage: Variant) -> bool:
	return stage is Dictionary and (stage.has("paper_quake") or (stage.get("effects") is Dictionary
		and stage.effects.values().any(func(effect: Variant) -> bool: return effect is Dictionary and effect.has("paper_pc"))))


static func source_row(stage) -> Dictionary:
	if stage.get_script().resource_path != "res://candidate_stage_02.gd" or stage.SourceSha != SOURCE_SHA:
		return {}
	var row: Dictionary = stage.rows.get(PAPER_PC, {})
	return row if row.get("scene") == SCENE and row.get("method") == "background_paper" and row.get("raw_sha256") == PAPER_SHA else {}


static func valid_saved_page(wire: Dictionary) -> bool:
	var shown: Variant = wire.identity.get("display_pc")
	if (not shown is int or shown < FIRST_DISPLAY_PC or shown > LAST_PAPER_DISPLAY_PC
			or wire.reference.get("step") != "pc:%d" % shown or wire.identity.get("source_sha256") != SOURCE_SHA
			or wire.flags.get("177") != 0 or wire.flags.get("185") != 0 or wire.flags.get("186") != 0):
		return false
	var stage: Dictionary = wire.stage
	var phase := PAPER_PC
	for stage_pc: int in PAPER_PHASES:
		if stage_pc < shown:
			phase = stage_pc
	return stage.get("last_pc") == phase


static func capture(stage, task: Dictionary, slot: int) -> Dictionary:
	if Domain.active_mode() != Domain.CLEARED:
		return {}
	var row := source_row(stage)
	var start: Variant = task.get("start")
	if (row.is_empty() or slot != stage.front or stage.last_pc not in PAPER_PHASES or not stage.quake.is_empty()
			or not stage.transition.is_empty() or stage.effect_tasks.size() != 1
			or task.size() != row.args.size() + 3 or task.has("release")
			or not start is float or not is_finite(start) or start < 0.0 or start > stage.clock_ms
			or not task.get("frames") is Array or task.frames.size() != 8):
		return {}
	for key: String in row.args:
		if task.get(key) != row.args[key]:
			return {}
	var atlases := []
	for i in 8:
		var frame: Variant = task.frames[i]
		if not frame is Dictionary or not frame.get("texture") is Texture2D:
			return {}
		var pin: Variant = frame.get("source_bookmark_picture")
		if not _atlas_matches(pin, row.args.asset_keys[i]):
			return {}
		atlases.append(pin.duplicate(true))
	return {"paper_pc": PAPER_PC, "start": start, "atlases": atlases}


static func valid(stage, saved: Dictionary, slot: int, wire: Dictionary) -> bool:
	var row := source_row(stage)
	if (row.is_empty() or wire.get("paper_pc") != PAPER_PC or wire.size() != 3 or saved.last_pc not in PAPER_PHASES
			or saved.front != slot or saved.effects.size() != 1 or not wire.get("atlases") is Array or wire.atlases.size() != 8):
		return false
	for i in 8:
		if not _atlas_matches(wire.atlases[i], row.args.asset_keys[i]):
			return false
	if not saved.has("paper_quake"):
		return true
	var quake: Variant = saved.get("paper_quake")
	var quake_row: Dictionary = stage.rows.get(QUAKE_PC, {})
	if (saved.last_pc != PAPER_PC or not quake is Dictionary or quake.size() != 7 or quake_row.get("method") != "quake"
			or quake_row.get("raw_sha256") != QUAKE_SHA or quake.get("owner_page") != slot):
		return false
	for key: String in ["x", "y", "duration_ms", "background_only", "remaining_ratio"]:
		if not quake.has(key) or quake[key] != quake_row.args.get(key):
			return false
	var start: Variant = quake.get("start")
	return start is float and is_finite(start) and start >= 0.0 and start <= saved.clock_ms \
		and saved.clock_ms < start + quake.duration_ms


static func _atlas_matches(pin: Variant, key: String) -> bool:
	if (not pin is Dictionary or pin.get("source_sha256") != SOURCE_SHA or pin.get("raw_sha256") != PAPER_SHA
			or not pin.get("request") is Dictionary):
		return false
	var request: Dictionary = pin.request
	var site: Variant = request.get("site")
	return (request.get("source") == "Prelude" and request.get("scene") == SCENE
		and request.get("role") == "particle_atlas" and request.get("asset_key") == key and site is Dictionary
		and site.get("coordinate") == "CODE" and site.get("pc") == PAPER_PC)


static func prepare(wire: Dictionary, pictures, context: Dictionary) -> Array:
	var frames := []
	for pin: Dictionary in wire.atlases:
		var frame: Dictionary = pictures.restore_owned_picture(pin, context)
		if frame.is_empty() or int(frame.size.x) % 24 != 0:
			return []
		frames.append(frame)
	return frames
