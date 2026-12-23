extends RefCounted
## Reconstruct the precise request of an archived OT or OTA KOB02 page.

const Pictures := preload("res://formal/ot_picture_calls.gd")
const ASSET := "OT:PIC.LPK/kob02.elg"
const ORIGINAL := "res://media/90/9016d55a48886db7c7eafe571c49ea68659ff82b90ed486e48f975f29440b90f.png"
const OTA_ASSET := "ota:pic.lpk:e_kob02.elg"
const OTA_ORIGINAL := "res://media/r05/objects/90/9016d55a48886db7c7eafe571c49ea68659ff82b90ed486e48f975f29440b90f.png"
const OTA_REQUEST := {"source": "OTA", "scene": "14_3a", "site": "tob:3347", "use_id": 70161,
	"asset_key": OTA_ASSET, "role": "background_image"}
const DONOR_SHA := "a99b16eeb1a447e4d47851431a76e48a9f95442b02f997f5582e51b35abe5376"
const DONOR_SIZE := [1934, 1450]
const CANVAS := [800, 600]
const RECT := [0, 0, 800, 600]
# True historical stages establish these page owners. G262 can already be set
# at a later scene's predecessor and does not identify its current picture.
const SAVED_FRONT := {
	"s01_04a.sob": {"site": 6660, "use_id": 6322, "lines": ["line-144", "line-146", "line-148", "line-150"]},
	"s04_08a.sob": {"site": 7632, "use_id": 51522, "lines": ["line-161"]},
	"s04_09a.sob": {"site": 8636, "use_id": 51932, "lines": ["line-183", "line-185"]},
}


const OTA_PEER := "ota:pic.lpk:e_kob02a.elg"
const OTA_PEER_OLD := "res://media/r05/objects/8b/8be51d05059b5464cc6496ec47072046fefbe2e60888410cde7bd69fd3981c96.png"
const OTA_PEER_SHA := "19f7fbb64a6e5edcf907e4a0ab63c3a554e3116037d3e5666c22dff930faccb4"
const OTA_PEER_REQUEST := {"source":"OTA","scene":"14_3a","site":"tob:3704","use_id":70164,
	"asset_key":OTA_PEER,"role":"background_image"}

# An old OT bookmark can keep the previous expression on an in-flight page.
# These are the two real live actors at the audited 09A return boundaries.
const OT_09A_ACTORS := {
	"KOB02G": {"key":"OT:CHR.LPK/kob02g.elg","site":7764,"use":51928,
		"origin":[257,100],"native":[273,500],"old_raster":[491,900],"old_patch":[163,154,350,312],
		"base":"434771ab2def78e34db59d66a216ae904b6244aea1aa93b3c9d7d33d693b89d6",
		"patch":"ff97220a6ab4f334f3c932d932003011cc32685c089f64d42d9e6d9761eb22bd",
		"target":"rendition:cf2d46726a1bf57f7cd879a8d05f27ca1a4fe7d89251a0c9871984db12c82600"},
	"KOB02A": {"key":"OT:CHR.LPK/kob02a.elg","site":8112,"use":51930,
		"origin":[276,100],"native":[255,500],"old_raster":[459,900],"old_patch":[122,170,319,303],
		"base":"1f8cafc9eb45ef799dc1c7da206dade984d51a173bfe147d4299d605efa35a12",
		"patch":"fb85cc60571d9dff9e20b80f392b2423080c92cdbd00a33a11e20e98e16ba7f7",
		"target":"rendition:7d02d3e00bf2e801ce137edec8b372f4ebfb5e58be53142083e06bdec645add6"},
}
const OT_09A_LINES := {"line-178":8520,"line-183":8728,"line-185":8820}


static func prepare_bookmark(catalog, runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var unchanged := {"presentation": presentation}
	if catalog == null:
		return unchanged
	var source: Variant = runtime.get("reference")
	if not source is Dictionary:
		return unchanged
	var ota: bool = source.get("source") == "OTA"
	if source.get("source") == "OT":
		var cast := _restore_ot_09a_cast(catalog,runtime,presentation)
		if cast.has("failure"):
			return cast
		presentation = cast.presentation
		unchanged = cast
	var needs_pair := ota and _ota_pair_has_legacy_page(runtime, presentation)
	var request := archived_ota_request(runtime, presentation) if ota else archived_front_request(runtime, presentation)
	if request.is_empty():
		return _ota_pair_failure(source) if needs_pair else unchanged
	var selection: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
	var rendition: Dictionary = selection.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	if selection.get("status") != "admitted_rendition" or rendition.get("operation") != "file" \
			or selection.get("gate_policy") != {"kind": "exact_original_dispatch", "requires_original_gate": true} \
			or selection.get("source_crop") != null or parts.size() != 1 or parts[0].get("role") != "main" \
			or parts[0].get("sha256") != DONOR_SHA or not _numbers(parts[0].get("raster_size"), DONOR_SIZE):
		return _ota_pair_failure(source) if needs_pair else unchanged
	if catalog.picture_selection_texture(selection) == null:
		return {"failure": Pictures.load_failure("saved_kob02_donor_unavailable", request)}
	if ota:
		var ota_visual: Dictionary = presentation["ota_visual"]
		var pages: Array = ota_visual["pages"].duplicate()
		var page: Dictionary = pages[0]
		var page_asset: Dictionary = page["background"].merged({"image_selection_request": request}, true)
		pages[0] = page.merged({"background": page_asset}, true)
		if source.get("step") in ["line-22","line-23"]:
			var peer: Dictionary = _ota_peer_for_archive(catalog,pages[1])
			if peer.is_empty():
				return _ota_pair_failure(source)
			pages[1] = pages[1].merged({"background":peer},true)
		return {"presentation": presentation.merged({"ota_visual": ota_visual.merged({"pages": pages}, true)}, true)}
	var stage: Dictionary = presentation["stage"]
	var frame: Dictionary = stage["background"]
	var asset: Dictionary = frame["asset"].merged({"image_selection_request": request, Pictures.MARKER: true}, true)
	return {"presentation": presentation.merged({
		"stage": stage.merged({"background": frame.merged({"asset": asset}, true)}, true)}, true)}


static func archived_front_request(runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var reference: Variant = runtime.get("reference")
	var stage: Variant = presentation.get("stage")
	if not reference is Dictionary or reference.get("source") != "OT" or not stage is Dictionary:
		return {}
	var scene: Variant = reference.get("scene")
	var owner: Dictionary = SAVED_FRONT.get(scene, {})
	var visit: Variant = runtime.get("visit_id")
	var epoch: Variant = runtime.get("epoch")
	if owner.is_empty() or reference.get("step") not in owner["lines"] \
			or not visit is String or visit.is_empty() or not epoch is String or epoch.is_empty():
		return {}
	var scope: Variant = stage.get("ot_stage_scope")
	if not scope is Dictionary or scope.get("source") != "OT" or scope.get("scene") != scene \
			or scope.get("visit_id") != visit:
		return {}
	var state: Variant = runtime.get("state")
	var ot: Variant = state.get("ot") if state is Dictionary else null
	var flags: Variant = ot.get("flags") if ot is Dictionary else null
	var unlocked: Variant = flags.get("262") if flags is Dictionary else null
	if not (unlocked is float or unlocked is int) or unlocked != 1:
		return {}
	var frame: Variant = stage.get("background")
	if not frame is Dictionary or not frame.get("asset") is Dictionary or not frame.get("args") is Dictionary:
		return {}
	var asset: Dictionary = frame["asset"]
	var args: Dictionary = frame["args"]
	var geometry: Variant = asset.get("geometry")
	if asset.get("asset_key") != ASSET or asset.get("operation") != "file" \
			or asset.has("image_selection_request") or asset.has(Pictures.MARKER) \
			or asset.get("files") != {"main": ORIGINAL} or not geometry is Dictionary:
		return {}
	if not _numbers(geometry.get("native_origin"), [0, 0]) or not _numbers(geometry.get("native_size"), CANVAS) \
			or not _numbers(geometry.get("raster_size"), CANVAS) or not _numbers(args.get("canvas"), CANVAS) \
			or not _numbers(args.get("rect"), RECT):
		return {}
	if scene == "s04_08a.sob":
		var effects: Variant = args.get("ot_approx_bg_effects")
		if not effects is Dictionary or effects.get("processing_word") != 2:
			return {}
	return {"source": "OT", "scene": scene, "site": owner["site"], "use_id": owner["use_id"],
		"asset_key": ASSET, "role": "named_cg_or_overlay"}


static func archived_ota_request(runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var reference: Variant = runtime.get("reference")
	var visual: Variant = presentation.get("ota_visual")
	var visit: Variant = runtime.get("visit_id")
	var epoch: Variant = runtime.get("epoch")
	if not reference is Dictionary or reference.get("source") != "OTA" or reference.get("scene") != "14_3a" \
			or not visit is String or visit.is_empty() or not epoch is String or epoch.is_empty() \
			or not visual is Dictionary or visual.get("schema") != 2:
		return {}
	var pages: Variant = visual.get("pages")
	var display: Variant = visual.get("display")
	if not pages is Array or pages.size() != 2 or not pages[0] is Dictionary or not pages[1] is Dictionary \
			or not display is Dictionary or pages[0].get("camera") != Vector2.ZERO:
		return {}
	var asset: Variant = pages[0].get("background")
	var peer: Variant = pages[1].get("background")
	if not asset is Dictionary or not peer is Dictionary or asset.get("asset_key") != OTA_ASSET \
			or asset.get("operation") != "file" or not _matching_saved_request(asset, OTA_REQUEST) \
			or asset.get("files") != {"main": OTA_ORIGINAL} or asset.get("runtime_binding") != null:
		return {}
	var geometry: Variant = asset.get("geometry")
	if not geometry is Dictionary or geometry.get("native_origin") != null \
			or not _numbers(geometry.get("native_size"), CANVAS) or not _numbers(geometry.get("raster_size"), CANVAS):
		return {}
	# The old engine bookmark can hold the picture on the outgoing page
	# while the selected page already contains the independent eye variant.
	match reference.get("step"):
		"line-20", "line-21":
			if visual.get("front") != 0 or peer.get("asset_key") != "ota:pic.lpk:ec002.elg" or not display.is_empty():
				return {}
		"line-22":
			if visual.get("front") != 1 or peer.get("asset_key") != OTA_PEER:
				return {}
			if display.is_empty():
				# The same line can be saved after its display job retires. Require
				# both of the original requests carried by the settled pages.
				if not asset.has("image_selection_request") or not peer.has("image_selection_request") \
						or not _matching_saved_request(peer, OTA_PEER_REQUEST):
					return {}
			elif not _ota_cross_in_progress(display):
				return {}
		"line-23":
			if visual.get("front") != 1 or peer.get("asset_key") != "ota:pic.lpk:e_kob02a.elg" or not display.is_empty():
				return {}
		_:
			return {}
	return OTA_REQUEST


static func _ota_cross_in_progress(display: Dictionary) -> bool:
	var elapsed: Variant = display.get("elapsed")
	return (display.get("kind") == 0 and display.get("outgoing") == 0 and display.get("duration") == 0.5
		and (elapsed is int or elapsed is float) and is_finite(elapsed) and elapsed >= 0 and elapsed <= 0.5)


static func _numbers(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for i: int in expected.size():
		if not (actual[i] is int or actual[i] is float) or actual[i] != expected[i]:
			return false
	return true


static func _ota_peer_for_archive(catalog, page: Dictionary) -> Dictionary:
	var peer: Dictionary = page["background"]
	var geom: Variant = peer.get("geometry")
	if (peer.get("asset_key") != OTA_PEER or peer.get("files") != {"main":OTA_PEER_OLD}
			or peer.get("operation") != "file" or peer.get("runtime_binding") != null
			or not _matching_saved_request(peer, OTA_PEER_REQUEST) or page.get("camera") != Vector2.ZERO
			or not geom is Dictionary or geom.get("native_origin") != null
			or not _numbers(geom.get("native_size"),CANVAS) or not _numbers(geom.get("raster_size"),CANVAS)):
		return {}
	var selection: Dictionary = catalog.picture_selection(OTA_PEER_REQUEST,{"original_site_admitted":true})
	var rendition: Dictionary = selection.get("rendition",{})
	var parts: Array = rendition.get("parts",[])
	if (selection.get("status") != "admitted_rendition"
			or selection.get("gate_policy") != {"kind":"exact_original_dispatch","requires_original_gate":true}
			or selection.get("source_crop") != null or rendition.get("operation") != "file"
			or parts.size() != 1 or parts[0].get("role") != "main" or parts[0].get("sha256") != OTA_PEER_SHA
			or not _numbers(parts[0].get("raster_size"),[1600,1200]) or catalog.picture_selection_texture(selection) == null):
		return {}
	return peer.merged({"image_selection_request":OTA_PEER_REQUEST},true)


static func _restore_ot_09a_cast(catalog, runtime: Dictionary, presentation: Dictionary) -> Dictionary:
	var reference: Dictionary = runtime.get("reference",{})
	var event: Dictionary = runtime.get("event",{})
	var previous := {"source":"OT","scene":"s04_09a.sob","visit_id":runtime.get("visit_id")}
	var stage: Variant = presentation.get("stage")
	if (reference.get("source") != "OT" or reference.get("scene") != previous.scene
			or not OT_09A_LINES.has(reference.get("step")) or not stage is Dictionary
			or event.get("reference") != reference or event.get("kind") != "line"
			or event.get("epoch") != runtime.get("epoch") or event.get("visit_id") != runtime.get("visit_id")
			or stage.get("ot_stage_scope") != previous):
		return {"presentation":presentation}
	var resume: Variant = runtime.get("resume",{}).get("step",{}).get("origin",{}).get("site",{}).get("source_address")
	if not _numbers([resume],[OT_09A_LINES[reference.step]]):
		return {"presentation":presentation}
	var host: Variant = stage.get("ot_approx_stage")
	var context: Dictionary = runtime.get("approx_visit_v1",{})
	if (not host is Dictionary or host.get("schema") != "wingless-ot-approx-stage-state/1" or host.get("scope") != previous
			or context.get("scene") != previous.scene or context.get("visit_id") != previous.visit_id
			or context.get("epoch") != runtime.get("epoch") or context.get("normal_G892_zero") != true):
		return {"presentation":presentation}

	var assets: Dictionary = host.get("assets",{})
	var replacements := {}
	var physical: Array = host.get("model",{}).get("physical",[])
	for page: Dictionary in physical:
		for slot: Dictionary in page.get("slots",[]):
			var alias: Variant = slot.get("asset_key")
			if slot.get("occupied") != true or replacements.has(alias) or not OT_09A_ACTORS.has(alias):
				continue
			var rule: Dictionary = OT_09A_ACTORS[alias]
			var asset: Variant = assets.get(alias)
			if (not asset is Dictionary or not _old_ot_cast(asset,rule)
					or not _numbers(slot.get("native_origin"),rule.origin) or not _numbers(slot.get("native_size"),rule.native)):
				continue
			var request := {"source":"OT","scene":"s04_09a.sob","site":rule.site,"use_id":rule.use,
				"asset_key":rule.key,"role":"portrait_pose"}
			var resolved: Dictionary = catalog.picture_selection(request,{"original_site_admitted":true})
			if (resolved.get("status") != "admitted_rendition" or resolved.get("rendition",{}).get("target_id") != rule.target
					or not catalog.picture_selection_available(resolved)):
				continue
			replacements[alias] = asset.merged({"asset_key":rule.key,Pictures.MARKER:true,"image_selection_request":request},true)
	if replacements.is_empty():
		return {"presentation":presentation}

	var edited: Variant = _restore_saved_actor_page(stage,replacements)
	if edited == null:
		return _ot_09a_canvas_failure(reference)
	var old_chapter: Dictionary = stage.get("chapter01",{})
	var chapter := old_chapter.duplicate(false)
	for name: String in ["pending","prior"]:
		if chapter.get(name) is Dictionary:
			chapter[name] = _restore_saved_actor_page(chapter[name],replacements)
			if chapter[name] == null:
				return _ot_09a_canvas_failure(reference)
	var transition: Dictionary = host.get("transition",{}).duplicate(false)
	var active: Variant = transition.get("active")
	if active is Dictionary and not active.is_empty():
		var frames: Dictionary = active.duplicate(false)
		for field: String in ["old_frame","new_frame"]:
			if frames.get(field) is Dictionary:
				frames[field] = _restore_saved_actor_page(frames[field],replacements)
				if frames[field] == null:
					return _ot_09a_canvas_failure(reference)
		transition["active"] = frames
	var prepared_host := host.merged({"assets":assets.merged(replacements,true),"transition":transition},true) as Dictionary
	edited["ot_approx_stage"] = prepared_host
	if stage.has("chapter01"):
		edited["chapter01"] = chapter
	return {"presentation":presentation.merged({"stage":edited},true)}


static func _old_ot_cast(asset: Dictionary, rule: Dictionary) -> bool:
	var geom: Variant = asset.get("geometry")
	return (not asset.has("asset_key") and not asset.has("image_selection_request")
		and asset.get("operation") == "replace_rgba" and asset.get("runtime_binding") == null
		and asset.get("files") == {"base":"res://media/" + rule.base.substr(0,2) + "/" + rule.base + ".png",
			"patch":"res://media/" + rule.patch.substr(0,2) + "/" + rule.patch + ".png"}
		and geom is Dictionary and _numbers(geom.get("native_origin"),rule.origin) and _numbers(geom.get("native_size"),rule.native)
		and _numbers(geom.get("raster_size"),rule.old_raster) and _numbers(geom.get("base_size"),rule.old_raster)
		and _numbers(geom.get("patch_rect"),rule.old_patch)
		and geom.get("native_bindings",{}).get("elg_type") == 1
		and geom.get("native_bindings",{}).get("elg_bpp") == 32)


static func _restore_saved_actor_page(page: Dictionary, replacements: Dictionary) -> Variant:
	var layers: Variant = page.get("layers")
	if not layers is Dictionary:
		return page.duplicate(false)
	var changed: Dictionary = layers.duplicate(false)
	for slot: Variant in layers:
		var layer: Variant = layers[slot]
		var asset: Variant = layer.get("asset") if layer is Dictionary else null
		if not asset is Dictionary:
			continue
		for key: String in replacements:
			var shape: Dictionary = OT_09A_ACTORS[key]
			if not _old_ot_cast(asset,shape):
				continue
			if slot != "0" or not _old_ot_layer_rect(layer,shape.native):
				return null
			changed[slot] = layer.merged({"asset":replacements[key]},true)
			break
	return page.merged({"layers":changed},true)


static func _old_ot_layer_rect(layer: Dictionary, extent: Array) -> bool:
	var rect: Variant = layer.get("rect")
	if not _numbers(layer.get("canvas"),CANVAS) or not rect is Array or rect.size() != 4:
		return false
	for value: Variant in [rect[0],rect[1]]:
		if not (value is int or value is float) or not is_finite(value):
			return false
	return _numbers([rect[2],rect[3]],extent)


static func _matching_saved_request(asset: Dictionary, expected: Dictionary) -> bool:
	if not asset.has("image_selection_request"):
		return true
	var stored: Variant = asset.get("image_selection_request")
	if not stored is Dictionary or stored.size() != expected.size():
		return false
	for name: String in ["source","scene","site","role","asset_key"]:
		if stored.get(name) != expected.get(name):
			return false
	return _numbers([stored.get("use_id")],[expected.use_id])


static func _ota_pair_has_legacy_page(runtime: Dictionary, presentation: Dictionary) -> bool:
	var reference: Dictionary = runtime.get("reference",{})
	if reference.get("scene") != "14_3a" or reference.get("step") not in ["line-22","line-23"]:
		return false
	var pages: Variant = presentation.get("ota_visual",{}).get("pages")
	if not pages is Array:
		return false
	for page: Variant in pages:
		if not page is Dictionary or not page.get("background") is Dictionary:
			continue
		var asset: Dictionary = page.background
		var uri: Variant = asset.get("files",{}).get("main")
		if uri in [OTA_ORIGINAL,OTA_PEER_OLD]:
			return true
	return false


static func _ota_pair_failure(reference: Dictionary) -> Dictionary:
	return {"failure":Pictures.load_failure("saved_ota_kob02_pair_unavailable",reference)}


static func _ot_09a_canvas_failure(reference: Dictionary) -> Dictionary:
	return {"failure":Pictures.load_failure("saved_ot_kob_09a_layer_geometry_unproved",reference)}
