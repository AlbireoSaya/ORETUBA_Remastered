extends RefCounted
## Only the old extra portrait writes listed by the frozen OT source audit.
## A current native layer or registered incoming page must retain its exact producer.
const Pictures := preload("res://formal/ot_picture_calls.gd")
const NativeTransition := preload("res://formal/ot_approx_transition_adapter.gd")
const LegacyPins := preload("res://formal/ot_legacy_portrait_pins.gd")
const ROWS := {
	"g08:ot_s01_06d:stage[21]": {
		"geometry": {
			"native_bindings": {
				"elg_bpp": 32,
				"elg_offset_x": 179,
				"elg_offset_y": 19,
				"elg_type": 1
			},
			"native_origin": [
				179,
				19
			],
			"native_size": [
				443,
				581
			],
			"raster_size": [
				443,
				581
			]
		},
		"old": {
			"args": {
				"canvas": [
					1920,
					1080
				],
				"family": "mas",
				"operation": "chr_add",
				"rect": [
					562,
					34,
					797,
					1046
				],
				"slot": 2,
				"z": 10
			},
			"command": "stage.sprite_show",
			"fallback_domain": "sprite",
			"id": "g08:ot_s01_06d:stage[21]",
			"kind": "action",
			"media": {
				"product_asset": "legacy_game:story_assets/chr__mas01h.png"
			},
			"origin": {
				"locator": "story/scene_ot_s01_06d.tjs",
				"site": "stage[21]",
				"system": "legacy_production"
			},
			"priority": "production_fallback",
			"wait": "none"
		},
		"request": {
			"asset_key": "OT:CHR.LPK/mas01b.elg",
			"role": "portrait_pose",
			"scene": "s01_06d.sob",
			"site": 8828,
			"source": "OT",
			"use_id": 8485
		},
		"slot": 0
	},
	"g08:ot_s01_06d:stage[32]": {
		"geometry": {
			"native_bindings": {
				"elg_bpp": 32,
				"elg_offset_x": 179,
				"elg_offset_y": 19,
				"elg_type": 1
			},
			"native_origin": [
				179,
				19
			],
			"native_size": [
				443,
				581
			],
			"raster_size": [
				443,
				581
			]
		},
		"old": {
			"args": {
				"canvas": [
					1920,
					1080
				],
				"family": "mas",
				"operation": "chr_add",
				"rect": [
					562,
					34,
					797,
					1046
				],
				"slot": 2,
				"z": 10
			},
			"command": "stage.sprite_show",
			"fallback_domain": "sprite",
			"id": "g08:ot_s01_06d:stage[32]",
			"kind": "action",
			"media": {
				"product_asset": "legacy_game:story_assets/chr__mas01h.png"
			},
			"origin": {
				"locator": "story/scene_ot_s01_06d.tjs",
				"site": "stage[32]",
				"system": "legacy_production"
			},
			"priority": "production_fallback",
			"wait": "none"
		},
		"request": {
			"asset_key": "OT:CHR.LPK/mas01.elg",
			"role": "portrait_pose",
			"scene": "s01_06d.sob",
			"site": 12156,
			"source": "OT",
			"use_id": 8506
		},
		"slot": 0
	},
	"g08:ot_s01_09b:stage[113]": {
		"geometry": {
			"native_bindings": {
				"elg_bpp": 32,
				"elg_offset_x": 179,
				"elg_offset_y": 19,
				"elg_type": 1
			},
			"native_origin": [
				179,
				19
			],
			"native_size": [
				443,
				581
			],
			"raster_size": [
				443,
				581
			]
		},
		"old": {
			"args": {
				"canvas": [
					1920,
					1080
				],
				"family": "mas",
				"operation": "chr_add",
				"rect": [
					728,
					472,
					464,
					608
				],
				"slot": 0,
				"z": 11
			},
			"command": "stage.sprite_show",
			"fallback_domain": "sprite",
			"id": "g08:ot_s01_09b:stage[113]",
			"kind": "action",
			"media": {
				"product_asset": "legacy_game:story_assets/chr__mas01h.png"
			},
			"origin": {
				"locator": "story/scene_ot_s01_09b.tjs",
				"site": "stage[113]",
				"system": "legacy_production"
			},
			"priority": "production_fallback",
			"wait": "none"
		},
		"request": {
			"asset_key": "OT:CHR.LPK/mas01b.elg",
			"role": "portrait_pose",
			"scene": "s01_09b.sob",
			"site": 30560,
			"source": "OT",
			"use_id": 11258
		},
		"slot": 0
	},
	"g08:ot_s01_09b:stage[147]": {
		"geometry": {
			"native_bindings": {
				"elg_bpp": 32,
				"elg_offset_x": 179,
				"elg_offset_y": 19,
				"elg_type": 1
			},
			"native_origin": [
				179,
				19
			],
			"native_size": [
				443,
				581
			],
			"raster_size": [
				443,
				581
			]
		},
		"old": {
			"args": {
				"canvas": [
					1920,
					1080
				],
				"family": "mas",
				"operation": "chr_add",
				"rect": [
					728,
					472,
					464,
					608
				],
				"slot": 0,
				"z": 11
			},
			"command": "stage.sprite_show",
			"fallback_domain": "sprite",
			"id": "g08:ot_s01_09b:stage[147]",
			"kind": "action",
			"media": {
				"product_asset": "legacy_game:story_assets/chr__mas01h.png"
			},
			"origin": {
				"locator": "story/scene_ot_s01_09b.tjs",
				"site": "stage[147]",
				"system": "legacy_production"
			},
			"priority": "production_fallback",
			"wait": "none"
		},
		"request": {
			"asset_key": "OT:CHR.LPK/mas01b.elg",
			"role": "portrait_set",
			"scene": "s01_09b.sob",
			"site": 42708,
			"source": "OT",
			"use_id": 11333
		},
		"slot": 2
	},
	"g08:ot_s01_09b:stage[153]": {
		"geometry": {
			"native_bindings": {
				"elg_bpp": 32,
				"elg_offset_x": 179,
				"elg_offset_y": 19,
				"elg_type": 1
			},
			"native_origin": [
				179,
				19
			],
			"native_size": [
				443,
				581
			],
			"raster_size": [
				443,
				581
			]
		},
		"old": {
			"args": {
				"canvas": [
					1920,
					1080
				],
				"family": "mas",
				"operation": "chr_add",
				"rect": [
					728,
					472,
					464,
					608
				],
				"slot": 0,
				"z": 11
			},
			"command": "stage.sprite_show",
			"fallback_domain": "sprite",
			"id": "g08:ot_s01_09b:stage[153]",
			"kind": "action",
			"media": {
				"product_asset": "legacy_game:story_assets/chr__mas01h.png"
			},
			"origin": {
				"locator": "story/scene_ot_s01_09b.tjs",
				"site": "stage[153]",
				"system": "legacy_production"
			},
			"priority": "production_fallback",
			"wait": "none"
		},
		"request": {
			"asset_key": "OT:CHR.LPK/mas01b.elg",
			"role": "portrait_pose",
			"scene": "s01_09b.sob",
			"site": 44340,
			"source": "OT",
			"use_id": 11340
		},
		"slot": 2
	},
	"g08:ot_s01_09b:stage[65]": {
		"geometry": {
			"native_bindings": {
				"elg_bpp": 32,
				"elg_offset_x": 179,
				"elg_offset_y": 19,
				"elg_type": 1
			},
			"native_origin": [
				179,
				19
			],
			"native_size": [
				443,
				581
			],
			"raster_size": [
				443,
				581
			]
		},
		"old": {
			"args": {
				"canvas": [
					1920,
					1080
				],
				"family": "mas",
				"operation": "chr_add",
				"rect": [
					728,
					472,
					464,
					608
				],
				"slot": 0,
				"z": 10
			},
			"command": "stage.sprite_show",
			"fallback_domain": "sprite",
			"id": "g08:ot_s01_09b:stage[65]",
			"kind": "action",
			"media": {
				"product_asset": "legacy_game:story_assets/chr__mas01h.png"
			},
			"origin": {
				"locator": "story/scene_ot_s01_09b.tjs",
				"site": "stage[65]",
				"system": "legacy_production"
			},
			"priority": "production_fallback",
			"wait": "none"
		},
		"request": {
			"asset_key": "OT:CHR.LPK/mas01b.elg",
			"role": "portrait_set",
			"scene": "s01_09b.sob",
			"site": 18900,
			"source": "OT",
			"use_id": 11185
		},
		"slot": 0
	},
	"g08:ot_s01_09b:stage[73]": {
		"geometry": {
			"native_bindings": {
				"elg_bpp": 32,
				"elg_offset_x": 179,
				"elg_offset_y": 19,
				"elg_type": 1
			},
			"native_origin": [
				179,
				19
			],
			"native_size": [
				443,
				581
			],
			"raster_size": [
				443,
				581
			]
		},
		"old": {
			"args": {
				"canvas": [
					1920,
					1080
				],
				"family": "mas",
				"operation": "chr_add",
				"rect": [
					728,
					472,
					464,
					608
				],
				"slot": 0,
				"z": 10
			},
			"command": "stage.sprite_show",
			"fallback_domain": "sprite",
			"id": "g08:ot_s01_09b:stage[73]",
			"kind": "action",
			"media": {
				"product_asset": "legacy_game:story_assets/chr__mas01h.png"
			},
			"origin": {
				"locator": "story/scene_ot_s01_09b.tjs",
				"site": "stage[73]",
				"system": "legacy_production"
			},
			"priority": "production_fallback",
			"wait": "none"
		},
		"request": {
			"asset_key": "OT:CHR.LPK/mas01b.elg",
			"role": "portrait_pose",
			"scene": "s01_09b.sob",
			"site": 20444,
			"source": "OT",
			"use_id": 11195
		},
		"slot": 0
	}
}


static func retained(location: Dictionary, action: Dictionary, stage, catalog) -> Dictionary:
	if preload("res://formal/ot_audit_cg.gd").retain(location, action, stage, catalog):
		return {"ok":true, "status":"ot_retained_original_cg"}
	var candidate: Dictionary = ROWS.get(location.get("step"),{})
	if candidate.is_empty() and location.get("step") is String and not action.has("ot_recall_visit"):
		candidate = LegacyPins.lookup(location.step)
	if candidate.is_empty() or location.get("source") != "OT" or not location.get("epoch") is String \
			or location.epoch.is_empty() or not location.get("visit_id") is String or location.visit_id.is_empty() \
			or action.get("epoch") != location.epoch or action.get("visit_id") != location.visit_id \
			or action.has("actions") or catalog == null or stage == null or stage._paused:
		return {}
	for field: String in candidate.old:
		if not NativeTransition._same(action.get(field),candidate.old[field]):
			return {}
	var request: Dictionary = candidate.request
	var scope := {"source":"OT","scene":location.get("scene"),"visit_id":location.visit_id}
	var live = stage._ot_approx_host
	if request.scene != location.get("scene") or (not stage._ot_visual_scope.is_empty() and stage._ot_visual_scope != scope):
		return {}
	var original_live: bool = live != null and live.active()
	if original_live and (live.scope != scope or stage._ot_visual_scope != scope):
		return {}
	var slot := str(candidate.slot)
	var side := "visible"
	var layer: Dictionary = {}
	var page: Dictionary = stage._sprite_data
	var opacity := 0.0
	if original_live and live.transition.is_active():
		var pending: Dictionary = live.transition.active
		if pending.get("scope") != scope or pending.get("owner") != live.transition.port.clock.serial:
			return {}
		page = pending.get("new_frame", {}).get("layers", {})
		layer = page.get(slot,{})
		opacity = float(layer.get("opacity",0.0))
		side = "incoming"
	else:
		var node: TextureRect = stage._sprite_nodes.get(slot)
		if not is_instance_valid(node) or not node.visible or node.texture == null:
			return {}
		layer = stage._sprite_data.get(slot, {})
		opacity = node.modulate.a
	# During the solo KUR02 shot no SAK layer has entered. Only the exact
	# original front (or incoming) page can displace the premature extra call.
	if request.scene == "s03_14d.sob" and request.site in [40288, 41536] \
			and (page.size() != 1 or not page.has(slot)):
		return {}
	var asset: Dictionary = layer.get("asset",{})
	if asset.get(Pictures.MARKER) != true or not NativeTransition._same(asset.get("image_selection_request"),request) \
			or asset.get("asset_key") != request.asset_key or not NativeTransition._same(asset.get("geometry"),candidate.geometry) \
			or not NativeTransition._same(layer.get("canvas"),[800,600]) or not layer.get("rect") is Array or layer.rect.size() != 4 \
			or opacity <= 0.0:
		return {}
	var rect := Rect2(float(layer.rect[0]),float(layer.rect[1]),float(layer.rect[2]),float(layer.rect[3]))
	if candidate.has("rects"):
		# Projection to the viewport and back can round an edge by a
		# fraction of a pixel. A moved, zoomed or mirrored pose is distinct.
		if not candidate.rects.any(func(expected: Array) -> bool:
			for i: int in 4:
				if not is_finite(float(layer.rect[i])) or absf(float(layer.rect[i]) - expected[i]) > 0.001:
					return false
			return true):
			return {}
	if not rect.has_area() or not rect.intersects(Rect2(0,0,800,600)) or catalog.texture(asset) == null:
		return {}
	return {"ok":true,"status":"ot_retained_original_portrait","source_site":request.site,
		"use_id":request.use_id,"kept_source_slot":candidate.slot,"original_page":side}

