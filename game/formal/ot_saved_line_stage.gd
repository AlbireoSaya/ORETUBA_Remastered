extends RefCounted
const FastArt := preload("res://fast/art.gd")

const Pictures := preload("res://formal/ot_picture_calls.gd")
const Transition := preload("res://formal/ot_approx_transition_adapter.gd")


# A slot can be saved later than its dialogue row. The same source owner
# may advance its clock or finish publishing, without changing either image.
static func row_matches(bookmark: Dictionary, row: Dictionary) -> bool:
	var runtime: Dictionary = bookmark.runtime
	var original: Dictionary = row.runtime
	if (original.get("whole_upgrade_live") != true or runtime.reference != original.reference
			or runtime.visit_id != original.visit_id or runtime.cue_revision != original.get("cue_revision")
			or runtime.whole_upgrade_visit_v1.merged({"epoch":original.epoch}, true) != original.get("whole_upgrade_visit_v1")):
		return false
	var saved: Dictionary = bookmark.presentation.stage
	var recorded: Dictionary = row.presentation.stage
	for key: String in ["black_alpha", "fade_motion", "eye_asset", "eye_amount", "eye_motion",
			"pending_background", "previous_background", "previous_alpha", "previous_motion"]:
		if saved.get(key) != recorded.get(key):
			return false
	var owner: Dictionary = saved.ot_approx_stage
	var witness: Dictionary = recorded.ot_approx_stage
	for key: String in ["physical", "logical_to_physical", "next_image_id", "next_renderer_id"]:
		if not Transition._same(owner.model.get(key), witness.model.get(key)):
			return false
	var clock: Dictionary = owner.transition.port_clock
	var prior: Dictionary = witness.transition.port_clock
	if clock.get("serial") != prior.get("serial") or clock.get("logical_swaps") != prior.get("logical_swaps"):
		return false
	var active: Dictionary = owner.transition.active
	var earlier: Dictionary = witness.transition.active
	if not clock.get("active") is Dictionary or not prior.get("active") is Dictionary:
		return false
	if not active.is_empty() and (not active.get("new_frame") is Dictionary or not active.get("old_frame") is Dictionary
			or not earlier.get("new_frame") is Dictionary or not earlier.get("old_frame") is Dictionary or active.get("spec") != earlier.get("spec") or active.get("owner") != earlier.get("owner")
			or clock.active.get("elapsed_ms", -1) < prior.active.get("elapsed_ms", 0)):
		return false
	var pages := _logical_slot_pages(saved)
	var reference_pages := _logical_slot_pages(recorded)
	if pages.size() != 2 or reference_pages.size() != 2:
		return false
	for group in 2:
		var page: Dictionary = pages[group]
		var reference: Dictionary = reference_pages[group]
		if not _same_page_background(page, reference, owner, witness) or not Transition._same(page.get("layouts"), reference.get("layouts")):
			return false
		var layers: Dictionary = page.get("layers", {})
		var expected: Dictionary = reference.get("layers", {})
		if layers.size() != expected.size():
			return false
		for slot: String in expected:
			if not layers.get(slot) is Dictionary or not expected[slot] is Dictionary:
				return false
			var layer: Dictionary = layers[slot]
			# Renderer-sized rectangles can differ by a subpixel after resizing.
			if not _same_rect(layer.get("rect"), expected[slot].get("rect")) \
					or not Transition._same(layer.merged({"rect":expected[slot].rect}, true), expected[slot]):
				return false
	return true


# A looping grain animation advances between the read receipt and the
# save. Accept only a monotonic timer delta equal to the actual stage clock.
static func _same_page_background(page: Dictionary, row: Dictionary, owner: Dictionary, witness: Dictionary) -> bool:
	var saved: Dictionary = page.background
	var previous: Dictionary = row.background
	if Transition._same(saved, previous):
		return true
	var copy := saved.duplicate(true)
	var task: Dictionary = copy.get("args", {}).get("ot_approx_bg_effects", {}).get("task", {})
	var original: Dictionary = previous.get("args", {}).get("ot_approx_bg_effects", {}).get("task", {})
	if task.get("kind") != "noise" or task.get("duration_ms") != -1:
		return false
	for n: Variant in [task.get("elapsed_ms"), original.get("elapsed_ms"), owner.get("clock_ms"), witness.get("clock_ms")]:
		if not (n is int or n is float) or not is_finite(float(n)) or n < 0:
			return false
	var delta := float(owner.clock_ms) - float(witness.clock_ms)
	if delta < 0 or absf(float(task.elapsed_ms) - float(original.elapsed_ms) - delta) > 0.01:
		return false
	task.elapsed_ms = original.elapsed_ms
	return Transition._same(copy, previous)


static func _logical_slot_pages(stage: Dictionary) -> Array:
	var active: Dictionary = stage.ot_approx_stage.transition.active
	var chapter: Dictionary = stage.chapter01
	var pages := [active.get("new_frame"), active.get("old_frame")] if not active.is_empty() else [
		{"background":stage.get("background"), "layers":stage.get("layers"), "layouts":chapter.get("layouts")}, chapter.get("pending")]
	for frame: Variant in pages:
		if not frame is Dictionary or not frame.get("background") is Dictionary \
				or not frame.get("layers") is Dictionary or not frame.get("layouts") is Dictionary:
			return []
	return pages


static func _same_rect(a: Variant, b: Variant) -> bool:
	if not a is Array or not b is Array or a.size() != 4 or b.size() != 4:
		return false
	for axis in 4:
		if not (a[axis] is int or a[axis] is float) or not (b[axis] is int or b[axis] is float) \
				or not is_finite(float(a[axis])) or not is_finite(float(b[axis])) or not is_equal_approx(float(a[axis]), float(b[axis])):
			return false
	return true


# Prove both logical pages for the ordinary copy-from-front, clear actors
# handoff. The slot and its matching log row cannot establish the source
# backdrop or actor by agreeing with each other.
static func restored_pages_match(host, scene: String, source_pc: int, rows: Dictionary) -> bool:
	var projection := SourcePages.new()
	var prefix: Array = rows.values().filter(func(row: Dictionary) -> bool:
		return row.origin_site.offset < source_pc)
	prefix.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.origin_site.offset < b.origin_site.offset)
	var boundary := {}
	for row: Dictionary in prefix:
		for op: Dictionary in row.operations:
			if SourcePages.non_page_operation(op):
				continue
			# Only the normal G905 branch is pinned here. Other source guards
			# may have produced either page until a later exact overwrite.
			if not SourcePages.normal_page_operation(row):
				projection = SourcePages.new()
				boundary = {}
				continue
			boundary = {}
			if op.method == "transition":
				var spec: Dictionary = op.args.spec
				var recipe := Transition.Recipe.resolve(int(spec.helper), spec.raw_stack)
				if recipe.get("prepare", {}).get("kind") == "copy_clear_portraits":
					boundary = {"spec":spec, "front":projection.front()}
			if not projection.apply(row, op):
				projection = SourcePages.new()
				boundary = {}
	if boundary.is_empty() or boundary.front.is_empty() or not _unobstructed(host):
		return false
	if host.transition.is_active() and not Transition._same(host.transition.active.get("spec"), boundary.spec):
		return false

	var front: Dictionary = boundary.front
	var producer: Dictionary = front.background
	var number_words: Array = producer.row.get("raw_stack", [])
	var source_args: Dictionary = producer.op.args
	if (producer.op.method != "stage_visual" or producer.row.origin_site.get("callee") != 42448
			or number_words.size() != 3 or number_words[0] != source_args.get("group") or number_words[2] < 1):
		return false
	# The copy-clear helper copies this numbered background and its lighting
	# register together. Both logical groups must carry the exact same words.
	var light := {"number":int(number_words[2]), "variant":int(number_words[1])}
	if not Transition._same(host.lighting.pages, [light, light]):
		return false
	var backdrop_binding := Pictures.bind_operation(host.catalog, scene, producer.row.origin_site, producer.op)
	var backdrop: Dictionary = host._chapter()._background(source_args, host.catalog, backdrop_binding.get("bindings", {}), true)
	if backdrop.is_empty() or not _pinned_picture(backdrop.asset, Pictures.DISPLAY_BACKGROUND):
		return false

	var layers := {}
	var layouts := {}
	for slot: String in front.actors:
		var source: Dictionary = front.actors[slot]
		var binding := Pictures.bind_operation(host.catalog, scene, source.row.origin_site, source.op)
		var asset: Dictionary = binding.get("bindings", {}).get(source.op.args.key, {})
		if not _pinned_picture(asset, Pictures.DISPLAY_ACTOR) or Pictures.texture(host.catalog, asset) == null:
			return false
		var actor: Dictionary = source.actor
		var pos: Vector2i = actor.position
		var extent: Vector2i = actor.native_size
		var origin: Vector2i = actor.layout
		layers[slot] = {"asset":asset, "rect":[pos.x,pos.y,extent.x,extent.y], "canvas":[800,600],
			"z":20-actor.rank, "opacity":float(actor.alpha)/255.0, "clip_to_canvas":true}
		layouts[slot] = [origin.x, origin.y]
	var new := {"background":backdrop, "layers":{}, "layouts":{}}
	var old := {"background":backdrop, "layers":layers, "layouts":layouts}
	if not _matching_page(host._chapter()._pending, old):
		return false
	if host.transition.is_active():
		var active: Dictionary = host.transition.active
		if not _matching_page(active.new_frame, new) or not _matching_page(active.old_frame, old):
			return false
	if not _matching_page(host._chapter()._capture(), old if host.model.publication_pending else new):
		return false
	for group in 2:
		var physical: int = host.model.logical_to_physical[group]
		var expected: Dictionary = new if group == 0 else old
		if (not _matching_layers(host._layer_dict(physical), expected.layers)
				or not Transition._same(host._layouts(physical), expected.layouts)):
			return false
	return true


# The first original portrait page in 08E2 is a two-publication
# prefix. A saved slot must contain both the numbered front with MIY04K
# and the previous named CG, before any subsequent replacement.
static func restored_08e2_first_actor(host, source_pc: int, rows: Dictionary, flags: Dictionary) -> bool:
	if (source_pc not in [2400, 2492] or flags.get("864") != 0 or flags.get("905") != 0
			or flags.get("892") != 0 or not _unobstructed(host) or host.transition.is_active()
			or host.model.publication_pending or host.model.visible_index != host.model.logical_to_physical[0]):
		return false
	const SCENE := "s01_08e2.sob"
	var prefix := {}
	var helpers := {1476:108632, 1528:105816, 2140:42448, 2188:82052, 2272:95508, 2320:108908, 2360:105816}
	for pc: int in helpers:
		var row: Dictionary = rows.get("ot-approx:%s:%d" % [SCENE, pc], {})
		if row.get("origin_site", {}).get("callee") != helpers[pc] or not SourcePages.normal_page_operation(row) or row.operations.size() != 1:
			return false
		prefix[pc] = row
	var chapter = host._chapter()
	var cg: Dictionary = prefix[1476].operations[0]
	var numbered: Dictionary = prefix[2140].operations[0]
	var portrait: Dictionary = prefix[2188].operations[0]
	var placement: Array = prefix[2272].raw_stack
	var light: Array = prefix[2140].raw_stack
	if (cg.method != "transition" or numbered.method != "stage_visual" or portrait.method != "actor"
			or not Transition._same(light, [1,2,53]) or not Transition._same(placement, [1,0,0,0])
			or not Transition._same(host.lighting.pages, [{"number":53,"variant":2},{"number":-1,"variant":2}])):
		return false
	var cg_picture := Pictures.bind_operation(host.catalog, SCENE, prefix[1476].origin_site, cg)
	var backdrop := Pictures.bind_operation(host.catalog, SCENE, prefix[2140].origin_site, numbered)
	var portrait_picture := Pictures.bind_operation(host.catalog, SCENE, prefix[2188].origin_site, portrait)
	if not cg_picture.get("ok") or not backdrop.get("ok") or not portrait_picture.get("ok"):
		return false
	var previous: Dictionary = chapter._background({"asset_key":cg.args.spec.prepare_asset_key}, host.catalog, cg_picture.bindings, true)
	var current: Dictionary = chapter._background(numbered.args, host.catalog, backdrop.bindings, true)
	var asset: Dictionary = portrait_picture.bindings.get(portrait.args.key, {}).duplicate(true)
	if previous.is_empty() or current.is_empty() or not _pinned_picture(asset, Pictures.DISPLAY_ACTOR) or Pictures.texture(host.catalog, asset) == null:
		return false
	var effect: Dictionary = host.lighting.default_effect_for_new_actor(0, flags)
	if not effect.get("ok", false):
		return false
	if effect.effect_word != 0:
		asset["ot_portrait_effect_word"] = effect.effect_word
	var origin: Array = asset.geometry.native_origin
	var extent: Array = asset.geometry.native_size
	var layers := {"0":{"asset":asset, "rect":[origin[0],origin[1],extent[0],extent[1]], "canvas":[800,600],
		"z":20, "opacity":1.0, "clip_to_canvas":true}}
	var front := {"background":current, "layers":layers, "layouts":{"0":[400,0]}}
	var spare := {"background":previous, "layers":{}, "layouts":{}}
	var front_index: int = host.model.logical_to_physical[0]
	var spare_index: int = host.model.logical_to_physical[1]
	return (_matching_page(chapter._capture(), front) and _matching_page(chapter._pending, spare)
		and _matching_layers(host._layer_dict(front_index), layers) and host._layer_dict(spare_index).is_empty())


static func residual_candidate(runtime: Dictionary, stage: Dictionary) -> bool:
	return (runtime.get("product_id") == "main" and runtime.get("whole_upgrade_live") == true
		and runtime.get("event",{}).get("kind") == "line" and runtime.has("whole_upgrade_visit_v1")
		and not stage.has("ot_stage_scope") and not stage.has("ot_approx_stage")
		and not stage.get("background",{}).is_empty() and not stage.get("chapter01",{}).get("pending",{}).get("background",{}).is_empty())


static func residual_matches(saved: Dictionary, recorded: Dictionary, actual: Dictionary, durations: Array) -> bool:
	for stage: Dictionary in [saved, recorded, actual]:
		if stage.has("ot_stage_scope") or stage.has("ot_approx_stage"):
			return false
		for key: String in ["pending_background","previous_background","previous_motion","eye_asset","eye_motion"]:
			if stage.get(key) != {}:
				return false
		var chapter: Dictionary = stage.get("chapter01",{})
		if stage.get("eye_amount") != 0 or chapter.get("transition") != {} or chapter.get("prior") != {} or chapter.get("quake") != {}:
			return false
		for key: String in ["background","chapter01"]:
			if not Transition._same(stage.get(key), saved.get(key)):
				return false
		if not _matching_layers(stage.get("layers",{}), saved.get("layers",{})):
			return false
		var motion: Dictionary = stage.get("fade_motion",{})
		var phases: Array = motion.get("phases",[])
		var alpha: Variant = stage.get("black_alpha")
		if not (alpha is int or alpha is float) or not is_finite(alpha) or alpha < 0 or alpha > 1:
			return false
		if motion.is_empty():
			if not is_zero_approx(float(alpha)):
				return false
			continue
		if durations.size() != 2 or phases.size() not in [1,2]:
			return false
		for i in phases.size():
			var phase: Dictionary = phases[i]
			var duration: Variant = phase.get("duration")
			var pos: int = 2 - phases.size() + i
			if phase.get("alpha") != 1 - pos or not (duration is int or duration is float) or not is_finite(duration) or duration < 0 or duration > durations[pos] * 0.001 + 0.001:
				return false
	return true


# Prove a settled two-page scene without assuming a fixed line number.
# A pose may replace just one of several actors. Resolve every occupied
# slot from its own pinned operation, including position, rank and lighting.
static func restored_settled_pages(host, scene: String, pc: int, rows: Dictionary, flags: Dictionary, route := {}, released_stage = null, catalog = null) -> bool:
	if flags.get("864") != 0 or flags.get("905") != 0 or flags.get("892") != 0:
		return false
	if host != null and (not _unobstructed(host) or host.transition.is_active() or host.model.publication_pending
			or host.model.visible_index != host.model.logical_to_physical[0]):
		return false
	var projection := SourcePages.new()
	# Seed only certified empty predecessor layers. An image without
	# immutable previous-scene provenance remains unknown until overwritten.
	var sealed: Dictionary = route.get("pin",{}).get("saved_inherited_entry",{}).get("edge",{}).get("expected_source_end_state",{})
	for group in 2:
		var prior: Dictionary = sealed.get("front" if group == 0 else "spare",{})
		if prior.get("actors") == []:
			projection._clear(group)
			if prior.has("descriptor") and prior.get("asset_key") == prior.descriptor.get("asset_key"):
				projection.background[group] = {"inherited":prior.descriptor}
	var prefix: Array = rows.values().filter(func(row: Dictionary) -> bool:
		return row.origin_site.offset < pc)
	prefix.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.origin_site.offset < b.origin_site.offset)
	for index in prefix.size():
		var row: Dictionary = prefix[index]
		if Transition._same(row.args.get("source_gates"), [{"flag":905,"equals":0},{"flag":864,"not_equals":0}]):
			continue
		for op: Dictionary in row.operations:
			if SourcePages.non_page_operation(op):
				continue
			if not SourcePages.normal_page_operation(row):
				projection = SourcePages.new()
				continue
			# The source clear resets actors only; it leaves the page and
			# its lighting intact. An unmodeled portrait operation invalidates
			# actor provenance until an actual clear or a known copy.
			var group: int = int(op.args.get("group", -1))
			if op.method == "clear_group" and group in [0,1] and row.origin_site.callee == 105064:
				projection._clear(group)
			elif op.method == "motion" and index+1 < prefix.size() and _motion_waited(op, prefix[index+1]):
				var slot := int(op.args.slot)
				var plan := SourcePages.Motion.compile_motion(op.args.source_text, int(op.args.default_ms))
				if (not plan.get("ok", false) or not projection.model.start_motion(group,slot,plan,PackedInt32Array(),0,true).get("ok",false)
						or not projection.model.force_motion_end(group,slot).get("ok",false)):
					return false
			elif not projection.apply(row, op, true):
				if group in [0,1] and op.method in ["actor","motion","place","layer","portrait_effect","portrait_zoom","force_motion_end"]:
					projection.known_actors[group] = false
				else:
					projection = SourcePages.new()
	var chapter = host._chapter() if host != null else released_stage._chapter01
	if host != null:
		catalog = host.catalog
	var lighting = host.lighting if host != null else preload("res://formal/ot_source_portrait_lighting.gd").new()
	for group in 2:
		var source := projection.front(group)
		if source.is_empty():
			return false
		var producer: Dictionary = source.background
		var prepared := _projected_background(producer, scene, chapter, catalog)
		if prepared.is_empty():
			return false
		var backdrop: Dictionary = prepared.background
		var light: Dictionary = prepared.light
		if host == null:
			if light.number < 0:
				if not lighting.bind_named_or_solid(group).get("ok", false):
					return false
			elif not lighting.bind_numbered(group, light.number, light.variant).get("ok",false):
				return false
		elif light.number < 0:
			if lighting.pages[group].get("number") != -1:
				return false
		elif not Transition._same(lighting.pages[group], light):
			return false
		var layers := {}
		var layouts := {}
		var effect: Dictionary = lighting.default_effect_for_new_actor(group, flags)
		if not effect.get("ok"):
			return false
		for slot: String in source.actors:
			var record: Dictionary = source.actors[slot]
			var selected := Pictures.bind_operation(catalog, scene, record.row.origin_site, record.op)
			var asset: Dictionary = selected.get("bindings", {}).get(record.op.args.key, {}).duplicate(true)
			if not _pinned_picture(asset, Pictures.DISPLAY_ACTOR) or Pictures.texture(catalog, asset) == null:
				return false
			if effect.effect_word != 0:
				asset["ot_portrait_effect_word"] = effect.effect_word
			var actor: Dictionary = record.actor
			var pos: Vector2i = actor.position
			var size: Vector2i = actor.native_size
			var origin: Vector2i = actor.layout
			layers[slot] = {"asset":asset,"rect":[pos.x,pos.y,size.x,size.y],"canvas":[800,600],
				"z":20-actor.rank,"opacity":float(actor.alpha)/255.0,"clip_to_canvas":true}
			layouts[slot] = [origin.x,origin.y]
		if group == 0 and route.has("residual"):
			var action: Dictionary = route.residual
			if action.command == "stage.sprite_remove":
				# Mirror Stage.apply, including the original slot key's spelling.
				# This command never clears the spare or rewrites source layouts.
				if action.args.all:
					layers = {}
				else:
					layers.erase(str(action.args.slot))
			elif action.command == "stage.sprite_show":
				var args: Dictionary = action.args
				if not route.has("asset") or not args.get("rect") is Array or args.rect.size() != 4 or args.get("canvas") != [1920.0,1080.0]:
					return false
				layers[str(args.slot)] = {"asset":route.asset,"rect":args.rect,"canvas":args.canvas,
					"opacity":float(args.get("opacity",1.0)), "z":int(args.get("z",10))}
		var actual: Dictionary = chapter._capture() if group == 0 else chapter._pending
		if not _matching_page(actual, {"background":backdrop,"layers":layers,"layouts":layouts}):
			return false
		if host == null:
			continue
		var physical: int = host.model.logical_to_physical[group]
		if (not _matching_layers(host._layer_dict(physical), layers)
				or not Transition._same(host._layouts(physical), layouts)):
			return false
	return true


static func _motion_waited(op: Dictionary, follow: Dictionary) -> bool:
	if not SourcePages.normal_page_operation(follow) or follow.operations.size() != 1:
		return false
	var waiter: Dictionary = follow.operations[0]
	return (waiter.method == "wait_motion" and waiter.args.get("group") == op.args.get("group")
		and waiter.args.get("slot") == op.args.get("slot"))


static func _projected_background(producer: Dictionary, scene: String, chapter, catalog) -> Dictionary:
	if producer.has("inherited"):
		var asset: Dictionary = producer.inherited
		var file: String = asset.get("files",{}).get("main","")
		if (file.is_empty() or asset.files.size()!=1 or FastArt.source_sha(catalog.physical_path(file)) != file.get_file().get_basename()
				or catalog.texture(asset) == null):
			return {}
		return {"background":{"asset":asset,"args":{"rect":[0,0,800,600],"canvas":[800,600]}},"light":{"number":-1}}
	var row: Dictionary = producer.row
	var op: Dictionary = producer.op
	var binding := Pictures.bind_operation(catalog, scene, row.origin_site, op)
	if not binding.get("ok", false):
		return {}
	var light := {}
	var background := {}
	if producer.has("prepare"):
		var recipe: Dictionary = producer.prepare
		if recipe.get("appearance_word",0) != 0:
			return {}
		var key: String = op.args.spec.get("prepare_asset_key","")
		var asset: Dictionary = binding.bindings.get(key,{})
		if not _pinned_picture(asset, Pictures.DISPLAY_BACKGROUND):
			return {}
		var origin: Array = asset.geometry.native_origin
		var size: Array = asset.geometry.native_size
		background = {"asset":asset,"args":{"canvas":[800,600],"rect":[origin[0],origin[1],size[0],size[1]]}}
		light = {"number":-1} if recipe.kind == "named" else {"number":int(recipe.number),"variant":int(recipe.variant)}
	else:
		var words: Array = row.get("raw_stack",[])
		if (row.origin_site.get("callee") == 39816 and op.method == "stage_visual"
				and op.args.get("op") == "prepare" and int(op.args.get("color",-1)) in [0,0xffffff]
				and Transition._same(words,[op.args.get("group"),op.args.get("color")])):
			return {"background":chapter._background({"color":int(words[1])},catalog),"light":{"number":-1}}
		if (row.origin_site.get("callee") != 42448 or op.method != "stage_visual"
				or words.size() != 3 or words[0] != op.args.get("group") or words[2] < 1):
			return {}
		light = {"number":int(words[2]),"variant":int(words[1])}
		background = chapter._background(op.args, catalog, binding.bindings, true)
	if background.is_empty() or not _pinned_picture(background.asset, Pictures.DISPLAY_BACKGROUND):
		return {}
	return {"background":background,"light":light}


# Reconstruct the classroom grain from the pinned prepare, noise and
# publication calls. Never turn a white foreground into an admitted stage.
static func restored_grain_pages(host, scene: String, pc: int, rows: Dictionary, flags: Dictionary) -> bool:
	if (scene != "s01_02a.sob" or pc <= 3440 or pc >= 5500 or flags.get("864") != 0
			or flags.get("905") != 0 or flags.get("892") != 0 or not _unobstructed(host)
			or host.transition.is_active() or host.model.publication_pending
			or host.model.visible_index != host.model.logical_to_physical[0]):
		return false
	var prepare := _numbered_pose_row(rows, scene, 3296)
	if prepare.is_empty() or not Transition._same(prepare.raw_stack, [1,5,41]):
		return false
	var op: Dictionary = prepare.operations[0]
	var binding := Pictures.bind_operation(host.catalog, scene, prepare.origin_site, op)
	if op.get("method") != "stage_visual" or not binding.get("ok"):
		return false
	var chapter = host._chapter()
	var background: Dictionary = chapter._background(op.args, host.catalog, binding.bindings, true)
	if background.is_empty() or not _pinned_picture(background.asset, Pictures.DISPLAY_BACKGROUND):
		return false
	var noise := 3352
	for offset: int in [3900,4352,4804,5256]:
		if offset < pc:
			noise = offset
	var seed := _numbered_pose_row(rows, scene, noise)
	if seed.is_empty() or seed.origin_site.callee != 72460 or seed.operations[0].args.op != "noise_begin":
		return false
	var actual: Dictionary = chapter._capture()
	var task: Dictionary = actual.get("background", {}).get("args", {}).get("ot_approx_bg_effects", {}).get("task", {})
	if not task.is_empty():
		var elapsed: Variant = task.get("elapsed_ms")
		if not (elapsed is int or elapsed is float) or not is_finite(float(elapsed)) or elapsed < 0:
			return false
		background.args["ot_approx_bg_effects"] = {"task":{"kind":"noise","duration_ms":-1,
			"amount":seed.operations[0].args.amount,"elapsed_ms":elapsed}}
	var spare := background.duplicate(true)
	spare.args.erase("ot_approx_bg_effects")
	var light := {"number":41,"variant":5}
	if noise == 3352:
		spare = {"asset":{"solid_color":0xffffff}, "args":{"canvas":[800,600],"rect":[0,0,800,600]}}
	for group in 2:
		var page: int = host.model.logical_to_physical[group]
		if not host._layer_dict(page).is_empty() or not host._layouts(page).is_empty():
			return false
	return (Transition._same(host.lighting.pages, [light, {"number":-1} if noise == 3352 else light])
		and _matching_page(actual, {"background":background,"layouts":{},"layers":{}})
		and _matching_page(chapter._pending, {"background":spare,"layouts":{},"layers":{}}))


# Each window ends before the first operation that changes this two-page
# model. All in-window producers must be literal copy + pose + publication.
const NUMBERED_POSE_WINDOWS := {
	"s01_02a.sob": {"start":38688, "end":39660, "background":38192, "initial_actor":38240},
	"s01_08e2.sob": {"start":2616, "end":5692, "background":2140, "initial_actor":2188},
	"s01_10d.sob": {"start":2324, "end":2988, "background":1600, "initial_actor":0},
}


static func numbered_pose_slot(scene: String, source_pc: int) -> bool:
	var window: Dictionary = NUMBERED_POSE_WINDOWS.get(scene, {})
	return not window.is_empty() and source_pc > window.start and source_pc < window.end


static func restored_numbered_pose_window(host, scene: String, source_pc: int, rows: Dictionary, flags: Dictionary) -> bool:
	if (not numbered_pose_slot(scene, source_pc) or flags.get("864") != 0 or flags.get("905") != 0
			or flags.get("892") != 0 or not _unobstructed(host) or host.transition.is_active()
			or host.model.publication_pending or host.model.visible_index != host.model.logical_to_physical[0]):
		return false
	var window: Dictionary = NUMBERED_POSE_WINDOWS[scene]
	var prepare := _numbered_pose_row(rows, scene, window.background)
	if prepare.is_empty() or prepare.origin_site.get("callee") != 42448 or prepare.operations.size() != 1:
		return false
	var op: Dictionary = prepare.operations[0]
	var raw: Array = prepare.raw_stack
	if op.method != "stage_visual" or op.args.get("op") != "prepare" or raw.size() != 3 or raw[0] != 1:
		return false
	var light := {"number":int(raw[2]), "variant":int(raw[1])}
	if not Transition._same(host.lighting.pages, [light, light]):
		return false
	var binding := Pictures.bind_operation(host.catalog, scene, prepare.origin_site, op)
	if not binding.get("ok"):
		return false
	var chapter = host._chapter()
	var background: Dictionary = chapter._background(op.args, host.catalog, binding.bindings, true)
	var effect: Dictionary = host.lighting.default_effect_for_new_actor(0, flags)
	if background.is_empty() or not effect.get("ok"):
		return false

	var recent: Array[Dictionary] = []
	if window.initial_actor != 0:
		var seed := _numbered_pose_row(rows, scene, window.initial_actor)
		if seed.is_empty() or seed.origin_site.get("callee") != 82052 or seed.operations.size() != 1:
			return false
		recent.append({"row":seed, "op":seed.operations[0]})
	else:
		recent.append({})
	var copies: Array = rows.values().filter(func(row: Dictionary) -> bool:
		return row.origin_site.offset >= window.start and row.origin_site.offset < source_pc)
	copies.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.origin_site.offset < b.origin_site.offset)
	if copies.is_empty() or copies[0].origin_site.offset != window.start:
		return false
	for row: Dictionary in copies:
		var operations: Array = row.operations
		if (row.origin_site.get("callee") != 115772 or not SourcePages.normal_page_operation(row)
				or operations.size() not in [3,4] or operations[0].method != "copy_front_to_back"
				or operations[1].method != "actor" or operations.back().method != "transition"):
			return false
		if operations.size() == 4 and (operations[2].method != "place"
				or not Transition._same(operations[2].args, {"group":1,"slot":0,"offstage":0,"placement":0})):
			return false
		var transition: Dictionary = operations.back().args.spec
		var recipe := Transition.Recipe.resolve(int(transition.helper), transition.raw_stack)
		if recipe.get("kind") != "cross" or recipe.get("swap_at") != "end" or recipe.get("prepare", {}).get("slot") != 0:
			return false
		recent.append({"row":row, "op":operations[1]})
	var front := _numbered_pose_page(host, scene, background, recent[-1], int(effect.effect_word))
	var spare := _numbered_pose_page(host, scene, background, recent[-2], int(effect.effect_word))
	if front.is_empty() or spare.is_empty() or (not spare.layers.is_empty()
			and front.layers["0"].asset.asset_key == spare.layers["0"].asset.asset_key):
		return false
	return (_matching_page(chapter._capture(), front) and _matching_page(chapter._pending, spare)
		and _matching_layers(host._layer_dict(host.model.logical_to_physical[0]), front.layers)
		and _matching_layers(host._layer_dict(host.model.logical_to_physical[1]), spare.layers))


static func _numbered_pose_row(rows: Dictionary, scene: String, pc: int) -> Dictionary:
	var row: Dictionary = rows.get("ot-approx:%s:%d" % [scene,pc], {})
	return row if not row.is_empty() and SourcePages.normal_page_operation(row) else {}


static func _numbered_pose_page(host, scene: String, background: Dictionary, witness: Dictionary, effect: int) -> Dictionary:
	if witness.is_empty():
		return {"background":background, "layers":{}, "layouts":{}}
	var op: Dictionary = witness.op
	if op.get("method") != "actor" or op.args.get("slot") != 0 or op.args.get("group") != 1:
		return {}
	var binding := Pictures.bind_operation(host.catalog, scene, witness.row.origin_site, op)
	var asset: Dictionary = binding.get("bindings", {}).get(op.args.key, {}).duplicate(true)
	if not _pinned_picture(asset, Pictures.DISPLAY_ACTOR) or Pictures.texture(host.catalog, asset) == null:
		return {}
	if effect != 0:
		asset["ot_portrait_effect_word"] = effect
	var origin: Array = asset.geometry.native_origin
	var size: Array = asset.geometry.native_size
	var layer := {"asset":asset, "rect":[origin[0],origin[1],size[0],size[1]], "canvas":[800,600],
		"z":20, "opacity":1.0, "clip_to_canvas":true}
	return {"background":background, "layers":{"0":layer}, "layouts":{"0":[400,0]}}


static func _pinned_picture(asset: Dictionary, roles: Array) -> bool:
	return asset.get(Pictures.MARKER) == true and asset.get("image_selection_request", {}).get("role") in roles


static func _unobstructed(host) -> bool:
	var stage = host.stage
	var chapter = host._chapter()
	return (is_zero_approx(stage._fade.color.a) and is_zero_approx(stage._eye_amount) and stage._eye_asset.is_empty()
		and stage._remaining_motion(stage.FADE_SLOT).is_empty() and stage._remaining_motion(stage.EYE_SLOT).is_empty()
		and stage._previous_data.is_empty() and stage._pending_background.is_empty()
		and chapter._transition.is_empty() and chapter._prior.is_empty() and chapter._quake_state.is_empty()
		and is_zero_approx(chapter._flash.color.a) and host.effects.camera.is_empty()
		and host.portrait_zoom_tasks.is_empty()
		and host.model.physical.all(func(page: Dictionary) -> bool:
			return page.tasks.is_empty() and page.retiring_tasks.is_empty()))


static func _matching_page(actual: Dictionary, expected: Dictionary) -> bool:
	var background: Dictionary = actual.get("background", {})
	var args: Dictionary = background.get("args", {}).duplicate(false)
	if Transition._same(args.get("ot_approx_bg_effects"), {}):
		args.erase("ot_approx_bg_effects")
	return (Transition._same(background.get("asset"), expected.background.asset)
		and Transition._same(args, expected.background.args)
		and Transition._same(actual.get("layouts"), expected.layouts)
		and _matching_layers(actual.get("layers", {}), expected.layers))


static func _matching_layers(actual: Dictionary, expected: Dictionary) -> bool:
	if actual.size() != expected.size():
		return false
	for slot: String in expected:
		var layer: Dictionary = actual.get(slot, {})
		if (not _same_rect(layer.get("rect"), expected[slot].rect)
				or not Transition._same(layer.merged({"rect":expected[slot].rect}, true), expected[slot])):
			return false
	return true


# Project only literal page and portrait changes from the pinned program.
# The real chapter helper resolves the selected final picture afterwards.
class SourcePages:
	const Groups := preload("res://ot_portrait_groups.gd")
	const Motion := preload("res://ot_motion_model.gd")
	var model := Groups.new()
	var background: Array[Dictionary] = [{}, {}]
	var known_actors := [false, false]
	var background_noise := [false, false]
	var actors := {}

	static func normal_page_operation(row: Dictionary) -> bool:
		var args: Dictionary = row.args
		var gates: Array = args.get("source_gates", [args.source_gate] if args.has("source_gate") else [])
		return gates.size() == 1 and Transition._same(gates[0], {"flag":905, "equals":0})

	static func non_page_operation(op: Dictionary) -> bool:
		if op.method in ["short_pause", "noop", "ui_textbox", "transition_wait", "wait_motion"]:
			return true
		if op.method == "stage_visual":
			return op.args.get("op") in ["flash", "wait", "wait_actor"]
		return op.method == "background_effect" and op.args.get("op") in [
			"camera_shake_begin", "camera_shake_wait", "background_wait", "quake"]

	func front(group := 0) -> Dictionary:
		if background[group].is_empty() or not known_actors[group] or background_noise[group]:
			return {}
		var result := {}
		for slot in Groups.SLOT_COUNT:
			var actor := model.slot_state(group, slot)
			if not actor.occupied:
				continue
			var origin: Dictionary = actors[actor.asset_key]
			result[str(slot)] = {"row":origin.row, "op":origin.op, "actor":actor}
		return {"background":background[group], "actors":result}

	func _clear(group: int) -> void:
		for slot in Groups.SLOT_COUNT:
			model.clear_actor(group, slot)
		known_actors[group] = true

	func _copy() -> bool:
		background[1] = background[0]
		background_noise[1] = background_noise[0]
		known_actors[1] = known_actors[0]
		return model.copy_front_to_back().get("ok", false)

	func _publish() -> void:
		model.start_publication()
		model.finish_publication()
		background.reverse()
		background_noise.reverse()
		known_actors.reverse()

	func _actor(row: Dictionary, op: Dictionary, group: int, slot: int) -> bool:
		var token: String = op.args.get("key", "")
		if token in ["", "0"]:
			return model.clear_actor(group, slot).get("ok", false)
		var callee: int = row.origin_site.callee
		if callee not in [82052, 115772]:
			return false
		var previous := model.slot_state(group, slot)
		if previous.occupied and actors[previous.asset_key].op.args.key == token:
			return true
		var geometry: Dictionary = op.get("bindings", {}).get(token, {}).get("geometry", {})
		var origin: Array = geometry.get("native_origin", [])
		var extent: Array = geometry.get("native_size", [])
		if origin.size() != 2 or extent.size() != 2:
			return false
		var proof := "%d/%d/%s" % [int(row.origin_site.offset), slot, token]
		actors[proof] = {"row":row, "op":op}
		return model.set_actor(group, slot, proof, Vector2i(int(origin[0]), int(origin[1])),
			Vector2i(int(extent[0]), int(extent[1])), "front").get("ok", false)

	func apply(row: Dictionary, op: Dictionary, settled := false) -> bool:
		var args: Dictionary = op.args
		var group := int(args.get("group", -1))
		var slot := int(args.get("slot", -1))
		match op.method:
			"transition":
				var spec: Dictionary = args.spec
				var recipe := Transition.Recipe.resolve(int(spec.helper), spec.raw_stack)
				if not recipe.get("ok",false) or (recipe.get("kind") not in ["cross","rule"]
						and not (settled and recipe.get("kind") == "strips86" and int(spec.helper) in [109848,109552])):
					return false
				var prepare: Dictionary = recipe.get("prepare", {})
				if prepare.get("kind") == "copy_clear_portraits":
					if not _copy():
						return false
					_clear(1)
				elif recipe.has("solid_color") or prepare.get("kind") in ["named", "numbered"]:
					_clear(1)
					# The older copy/clear proof still requires a separate H42448.
					background[1] = {"row":row,"op":op,"prepare":prepare} if settled and prepare.get("kind") in ["named","numbered"] else {}
					background_noise[1] = false
				elif not prepare.is_empty() and prepare.get("kind") != "externally_prepared_portrait":
					return false
				_publish()
				return true
			"copy_front_to_back":
				return _copy()
			"stage_visual":
				if args.get("op") != "prepare" or group not in [0, 1]:
					return false
				background[group] = {"row":row, "op":op}
				background_noise[group] = false
				if args.get("clear", false):
					_clear(group)
				return true
			"background_effect":
				if group not in [0, 1]:
					return false
				match args.get("op"):
					"noise_begin":
						background_noise[group] = true
					"background_cancel", "background_release":
						background_noise[group] = false
					"background_process_word", "background_camera_path":
						# These can leave lasting state after a wait or cancel.
						# A later verified prepare must replace this backdrop.
						background[group] = {}
					_:
						return false
				return true
			"actor", "place", "motion":
				if not model._valid(group, slot):
					return false
				if not known_actors[group]:
					return true
				if op.method == "actor":
					return _actor(row, op, group, slot)
				if op.method == "place":
					return model.place(group, slot, int(args.get("placement", -1)),
						int(args.get("offstage", -1))).get("ok", false)
				var motion := Motion.compile_motion(args.get("source_text", ""), int(args.get("default_ms", 0)))
				# Only transient swings with no endpoint displacement,
				# opacity, or layer effect belong to this static proof.
				return (motion.get("ok", false) and motion.last_fade == null and motion.last_layer == null
					and motion.records.all(func(record: Dictionary) -> bool:
						return record.get("moves", []).is_empty()))
		return false


# Older inherited visits predate per-layer selection requests. At the first
# completed publication, the spare is the sealed entry front. The only new
# backdrop must be the one prepared by the pinned prefix, with its real bytes.
static func first_inherited_publication(host, route: Dictionary, flags: Dictionary, program, tail) -> bool:
	var entry: Dictionary = route.pin.get("saved_inherited_entry", {})
	var chapter = host._chapter()
	var stage = host.stage
	var front: Dictionary = chapter._capture()
	var spare: Dictionary = chapter._pending
	var background: Dictionary = front.get("background", {})
	var asset: Dictionary = background.get("asset", {})
	if (entry.is_empty() or host.transition.is_active() or host.model.publication_pending
			or not host.effects.camera.is_empty() or not host.effects._pause_task.is_empty()
			or not chapter._transition.is_empty() or not chapter._prior.is_empty() or not chapter._quake_state.is_empty()
			or not stage._pending_background.is_empty() or not stage._previous_data.is_empty()
			or not stage._eye_asset.is_empty() or stage._eye_amount != 0.0 or stage._fade.color.a != 0.0
			or not stage._remaining_motion(stage.FADE_SLOT).is_empty() or not stage._remaining_motion(stage.EYE_SLOT).is_empty()
			or not stage._remaining_motion(stage.TRANSITION_SLOT).is_empty()
			or asset.has("image_selection_request") or asset.get("operation") != "file"
			or not asset.get("files") is Dictionary or asset.files.size() != 1 or not asset.files.get("main") is String
			or not front.get("layers", {}).is_empty() or not front.get("layouts", {}).is_empty()
			or not host._layer_dict(host.model.visible_index).is_empty()
			or not host._layer_dict(host.model.logical_to_physical[1]).is_empty()
			or not spare.get("layers", {}).is_empty() or not spare.get("layouts", {}).is_empty()):
		return false
	var prior: Dictionary = entry.edge.expected_source_end_state.front
	# A solid page clears the number while retaining its old variant. The
	# lighting model ignores that variant until a numbered bind replaces it.
	var spare_lighting: Dictionary = host.lighting.pages[1].duplicate()
	spare_lighting.erase("variant")
	if (not prior.has("solid_color") or not tail.frame_matches(spare, prior)
			or not Transition._same(spare_lighting, {"number":-1})
			or not Transition._same(spare.get("background"), chapter._background({"color":prior.solid_color}, host.catalog))):
		return false
	var prefix: Array = route.pin.initial_source_route.first_original_source_operations
	if prefix.is_empty() or route.source_pc > prefix.back().origin_site.offset:
		return false
	var prepared := {}
	var front_lighting := {}
	var source_rows: Dictionary = program._scene(route.pin.scene)
	var pan := []
	var published := false
	var waited := false
	for row: Dictionary in prefix:
		if row.origin_site.offset >= route.source_pc:
			break
		if not program.enabled(row.args, flags):
			return false
		for op: Dictionary in row.operations:
			match op.method:
				"stage_visual":
					if not prepared.is_empty() or op.args.get("op") != "prepare" or op.args.get("group") != 1:
						return false
					var source: Dictionary = source_rows.get(row.id, {})
					var raw: Array = source.get("raw_stack", [])
					# H42448 binds the numbered spare; the cross makes it the front.
					if (row.origin_site.get("callee") != 42448 or not Transition._same(row.origin_site, source.get("origin_site"))
							or raw.size() != 3 or raw[0] != 1 or raw[2] <= 0):
						return false
					front_lighting = {"number":raw[2], "variant":raw[1]}
					var bindings: Dictionary = op.get("bindings", {})
					if not bindings.has(op.args.get("asset_key")):
						return false
					prepared = chapter._background(op.args, host.catalog, bindings, true)
					if prepared.is_empty():
						return false
				"transition":
					var spec: Dictionary = op.args.spec
					var recipe := Transition.Recipe.resolve(int(spec.helper), spec.raw_stack)
					if prepared.is_empty() or published or recipe.get("kind") != "cross" or recipe.has("prepare"):
						return false
					published = true
				"transition_wait":
					if not published:
						return false
					waited = true
				"background_effect":
					# Follow the source pan on the spare before publication and
					# on the front afterward. A moving legacy page has no proven clock.
					if prepared.is_empty():
						return false
					var args: Dictionary = op.args
					if (args.get("op") == "background_pan_symbol" and args.get("group") == 1
							and args.get("symbol") == "u" and not published and pan.is_empty()):
						pan = [0, 0]
					elif (args.get("op") == "background_pan_motion" and args.get("group") == 0
							and args.get("symbol") == "d" and waited and pan == [0, 0]):
						var native: Array = prepared.asset.geometry.native_size
						var canvas: Array = prepared.args.canvas
						pan = [0, maxf(float(native[1]) - float(canvas[1]), 0.0)]
					else:
						return false
				_:
					return false
	if not pan.is_empty():
		prepared.args["ot_approx_bg_effects"] = {"pan_origin":pan}
	if (not published or not Transition._same(background, prepared) or stage._background.texture == null
			or not Transition._same(host.lighting.pages[0], front_lighting)):
		return false
	var uri: String = asset.files.main
	var path: String = host.catalog.physical_path(uri)
	return not path.is_empty() and FastArt.source_sha(path) == uri.get_file().get_basename()
