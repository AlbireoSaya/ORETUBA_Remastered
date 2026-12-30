extends RefCounted
## Only called on freshly decoded, SHA-pinned chapter-bank entries. Never
## substitute a background in user saves, playback or other sources.
## G864=0 skips the destination's conditional redraw. Bind the visible image
## to its actual producer, not the next image or the saved spare page.
const Numbered := preload("res://formal/ot_numbered_background.gd")
# Bank line, numbered background, variant. The remaining long images
# already carry explicit placements, including deliberate top/left views.
const CROPS := {
	"s01_05b.sob": ["line-13", 19, 1], # +712
	"s01_07b.sob": ["line-10", 19, 0], # +764
	"s01_07f.sob": ["line-9", 19, 2], # +764
	"s02_03i.sob": ["line-13", 45, 3], # +736
	"s02_05a.sob": ["line-13", 44, 1], # +1148
	"s02_12a.sob": ["line-15", 44, 1], # +1188
	"s02_13a.sob": ["line-15", 2, 1], # +1080
	"s04_06l.sob": ["line-14", 63, 0], # +1056
	"s04_08c.sob": ["line-12", 19, 2], # +700
	"s04_21b.sob": ["line-9", 19, 1], # +816
	"s04_22a.sob": ["line-13", 19, 0], # +1296
	"s04_22b.sob": ["line-9", 3, 2], # +1016
}
const SKY := {"source": "OT", "scene": "s01_01a.sob", "site": 628, "use_id": 4966,
	"asset_key": "OT:PIC.LPK/ef05a.elg", "role": "overlay_effect"}
const SKY_FILE := "res://media/63/6398c6e1d0b40620b95b4550dc729056bbe2f52008e5b397e9b3311a4a4551ae.png"
const CROSS_SKY := {"source": "OT", "scene": "s02_10a.sob", "site": 748, "use_id": 23477,
	"asset_key": "OT:PIC.LPK/ef05b.elg", "role": "overlay_effect"}
const CROSS_FILE := "res://media/5d/5dd36a65c0e5551864f11f1b4736298cb49dd3e0842bb3f9cf992f4e70a17b81.png"
const HIY01 := {"source": "OT", "scene": "s02_09c.sob", "site": 13600, "use_id": 22902,
	"asset_key": "OT:PIC.LPK/hiy01.elg", "role": "named_cg_or_overlay"}
const NARU_STREET := {
	"request": {"source": "OT", "scene": "s03_03i.sob", "site": 39048, "use_id": 31345,
		"asset_key": "OT:PIC.LPK/bg16b.elg", "role": "background"},
	"file": "res://media/3a/3a2dd38a9362a1f670c5e857b91298f35379bf98168bd3411bbc60e19cdae3f5.png",
}
const NARU_BG25 := {
	"request": {"source": "OT", "scene": "s03_21a.sob", "site": 26520, "use_id": 43656,
		"asset_key": "OT:PIC.LPK/bg25.elg", "role": "background"},
	"file": "res://media/d3/d3ca46f7bc79f34d72df5673d9f449935f425384b4b5aedc421017d246624b2b.png",
}
const LEGACY_WHITE := "res://media/af/af742b6dbfc84892d425da28782b795ef72b789a745a8ea58296373196f94bdd.jpg"
const CARRIED := {
	"res://media/91/918a96333331ae5ad4783b090b49f4bdb449a660d388ac2b991e638854a7fdc5.jpg": {
		"previous_step": "native-choice-34108",
		"request": {"source": "OT", "scene": "s01_08d0.sob", "site": 31048, "use_id": 10301,
			"asset_key": "OT:PIC.LPK/miy03.elg", "role": "named_cg_or_overlay"},
		"file": "res://media/c3/c32c1fb0b4af720768bfd4bb529cbc72bbc9ddadd52e71a48c5a1a0160140fdb.png"},
	"res://media/e5/e554f27cacd459b7d27c4a9717cd262628a43b8311b0a1995dffecd2271fc574.jpg": {
		"previous_step": "OT:s01_14g.sob@SOB_CODE:5368:dispatch",
		"request": {"source": "OT", "scene": "s01_14g.sob", "site": 3900, "use_id": 15745,
			"asset_key": "OT:PIC.LPK/bg36a.elg", "role": "background"},
		"file": "res://media/90/9008491920da9303ef218aade5f551facb56e7f3086843bebf325f9d1de4b9ec.png"},
	"res://media/61/61f119c54e61b073b0982b5dd1dbb25be0a1f4df2ed2ad8b9651125d2088438e.jpg": {
		"previous_step": "native-choice-14132",
		"request": {"source": "OT", "scene": "s02_05a.sob", "site": 12520, "use_id": 19970,
			"asset_key": "OT:PIC.LPK/hiy05.elg", "role": "named_cg_or_overlay"},
		"file": "res://media/a8/a817dbce6cadd77490a7ca045b1dacdb3f0262218a2cdc9fd268383691a5491c.png"},
	"res://media/fe/fe16f208e3226726937ff3089dd05fe83b545d8d9e5de576da3385a24e6636cb.jpg": {
		"previous_step": "native-choice-14216", "request": HIY01,
		"file": "res://media/16/16bf210f5d83a1aa3761dde0ca31bc0900922659d78636f1162274b52c5fc08a.png"},
	# +17228 swaps back from monochrome BG70 (+16780). +18272 swaps back
	# from BG71. +19548 copies the color front (+15744) and clears actors.
	"res://media/d3/d327a9999097ace063dbbb49eb824081936b884a16add696437d638534cf8b29.jpg": {
		"previous_step": "native-choice-21940",
		"request": {"source": "OT", "scene": "s04_05i.sob", "site": 15744, "use_id": 50585,
			"asset_key": "OT:PIC.LPK/bg70.elg", "role": "background"},
		"file": "res://media/61/614987ff7c08842d009b3e9ac5efccb6b1b31871a362e5b304ec5f5667ec089d.png"},
}


static func prepare(bookmark: Dictionary) -> void:
	var runtime: Dictionary = bookmark.runtime
	if runtime.reference.source != "OT" or runtime.entry_pending or runtime.event.kind != "line":
		return
	var stage: Dictionary = bookmark.presentation.stage
	var flags: Dictionary = runtime.state.ot.flags
	if flags.get("905") != 0:
		return
	if stage.has("ot_stage_scope") or stage.has("ot_approx_stage"):
		if CROPS.has(runtime.reference.scene):
			_restore_view(runtime, stage)
			return
		# +748 prepares the sky and +844 applies haze. At +892 the
		# two-second cross still owns the black front and both clocks.
		var active: Dictionary = stage.get("ot_approx_stage", {}).get("transition", {}).get("active", {})
		if runtime.reference.scene == CROSS_SKY.scene and active.get("scope") == stage.get("ot_stage_scope") \
				and active.get("spec", {}).get("site", {}).get("offset") == 892:
			_bind_sky(active.get("new_frame", {}), CROSS_SKY, CROSS_FILE)
		return
	var previous: Dictionary = runtime.get("stage_entry_context", {}).get("previous", {})
	if runtime.reference.scene == SKY.scene:
		_bind_sky(stage, SKY, SKY_FILE)
		return
	if previous.get("scene") == SKY.scene:
		_bind_sky(stage.get("chapter01", {}).get("pending", {}), SKY, SKY_FILE)
		return
	var asset: Dictionary = stage.get("background", {}).get("asset", {})
	if flags.get("864") != 0 or asset.has("asset_key") or asset.has("image_selection_request"):
		return
	# The old stage[104] white still survives in the frozen chapter bank.
	# +42236 copies the +26520 street, then +42684 jumps without a redraw.
	# The destination's +988 is disabled and +1384 copies the same page.
	if runtime.reference == {"source":"OT", "scene":"s03_21b.sob", "step":"line-19"} \
			and previous == {"source":"OT", "scene":"s03_21a.sob", "step":"OT:s03_21a.sob@SOB_CODE:42684:jump:OT:s03_21b.sob"} \
			and runtime.stage_entry_context.get("flags") == {"864":0, "905":0} \
			and asset.get("files") == {"main":LEGACY_WHITE} and asset.get("operation") == "file" \
			and stage.background.args.get("canvas") == [1920.0,1080.0]:
		var spare: Dictionary = stage.get("chapter01", {}).get("pending", {}).get("background", {}).get("asset", {})
		if spare.get("asset_key") == NARU_BG25.request.asset_key and spare.get("files") == {"main":NARU_BG25.file}:
			stage.background = _source_frame(NARU_BG25)
		return
	# +39128 publishes BG16B and +39168 waits for it. The following pose
	# copies through +40816 keep it on screen. At choice 1, G864=0 skips
	# the destination's +688 redraw. Only this bank row lost the front.
	if runtime.reference == {"source": "OT", "scene": "s03_03j2.sob", "step": "line-13"} \
			and previous == {"source": "OT", "scene": "s03_03i.sob", "step": "native-choice-40988"} \
			and runtime.stage_entry_context.get("edge_id") == "OT:s03_03i.sob@SOB_CODE:40988:choice_1:OT:s03_03j2.sob" \
			and stage.get("background") == {"asset": {"solid_color": 0}, "args": {"canvas": [800, 600], "rect": [0, 0, 800, 600]}}:
		stage.background = _source_frame(NARU_STREET)
		return
	var producer: Dictionary = CARRIED.get(asset.get("files", {}).get("main", ""), {})
	if producer.is_empty() or previous != {"source": "OT", "scene": producer.request.scene, "step": producer.previous_step}:
		return
	stage.background = _source_frame(producer)


static func _restore_view(runtime: Dictionary, stage: Dictionary) -> void:
	var scene: String = runtime.reference.scene
	var pin: Array = CROPS[scene]
	var owner: Dictionary = stage.get("ot_approx_stage", {})
	var scope := {"source":"OT", "scene":scene, "visit_id":runtime.get("visit_id")}
	var pages: Array = owner.get("source_lighting", {}).get("pages", [])
	if runtime.reference.step != pin[0] or stage.get("ot_stage_scope") != scope or owner.get("scope") != scope \
			or pages.size() != 2 or pages[0] != {"number":pin[1], "variant":pin[2]}:
		return
	var page: Dictionary = stage.get("background", {})
	var pos := Numbered.origin(page, pin[1], pin[2])
	if pos.is_empty():
		return
	var active: Dictionary = owner.get("transition", {}).get("active", {})
	var fx: Dictionary = page.args.get(Numbered.EFFECTS, {})
	if scene == "s02_03i.sob":
		# +896 copies the same street to both sides of ERI02H's cross.
		# Repair all four snapshots or none. The actor and clocks are live.
		var pending: Dictionary = stage.get("chapter01", {}).get("pending", {})
		var old: Dictionary = active.get("old_frame", {})
		var next: Dictionary = active.get("new_frame", {})
		if page.args.has(Numbered.EFFECTS) or active.get("scope") != scope or pages[1] != pages[0] \
				or active.get("spec", {}).get("site", {}).get("offset") != 896 \
				or old.get("background") != page or next.get("background") != page or pending.get("background") != page:
			return
		for snapshot: Dictionary in [stage, pending, old, next]:
			snapshot.background.args[Numbered.EFFECTS] = {"pan_origin":pos.duplicate()}
		return
	if not active.is_empty():
		return
	if scene == "s02_12a.sob":
		# +1300 moves upward for 3600 ms. Preserve the captured clock.
		if fx == {"task":{"kind":"pan", "elapsed_ms":0.0, "duration_ms":3600, "from":[0, 0], "to":[0.0, 0.0]}}:
			fx.task["from"] = pos.duplicate()
			fx["pan_origin"] = pos
	elif scene == "s04_08c.sob":
		# The existing motion parser applies +740 "-16" to the newly
		# prepared origin before publication, not to an empty (0, 0) page.
		if fx == {"pan_origin":[0.0, 0.0]}:
			fx["pan_origin"] = [0, pos[1] - 16 * 25]
	elif not page.args.has(Numbered.EFFECTS):
		page.args[Numbered.EFFECTS] = {"pan_origin":pos}


static func _bind_sky(page: Dictionary, request: Dictionary, path: String) -> void:
	var asset: Dictionary = page.get("background", {}).get("asset", {})
	if asset.get("asset_key") == request.asset_key and asset.get("files") == {"main": path} \
			and not asset.has("image_selection_request"):
		# Retain the captured haze clock and the native geometry.
		asset["image_selection_request"] = request.duplicate()
		asset["ot_unified_picture"] = true


static func _source_frame(producer: Dictionary) -> Dictionary:
	var request: Dictionary = producer.request
	# Keep the original operation's descriptor. The image library chooses
	# the approved rendition independently of this native media path.
	var geometry := {"native_origin": [0, 0], "native_size": [800, 600], "raster_size": [800, 600],
		"native_bindings": {"elg_bpp": 24, "elg_offset_x": 0, "elg_offset_y": 0, "elg_type": 0}}
	if request.role == "background":
		geometry.raster_size = [1920, 1440]
		geometry["texture_scale"] = [2.4, 2.4]
	var frame := {"asset": {"asset_key": request.asset_key, "files": {"main": producer.file}, "operation": "file",
		"geometry": geometry, "ot_unified_picture": true, "image_selection_request": request.duplicate()},
		"args": {"canvas": [800, 600], "rect": [0, 0, 800, 600]}}
	if request == HIY01:
		# +13652 sets monochrome. The +13900 motion has settled at +13940.
		frame.args["ot_approx_bg_effects"] = {"processing_word": 1,
			"transform": {"angle_degrees": 0.0, "center": [255.0, 65.0], "offset": [0.0, 0.0], "scale": 1.0}}
	return frame


static func carried_monochrome(frame: Dictionary, reference: Dictionary) -> bool:
	var asset: Dictionary = frame.get("asset", {})
	return reference.get("source") == "OT" and reference.get("scene") == "s02_09d1.sob" \
		and reference.get("step") == "line-10" and asset.get("asset_key") == HIY01.asset_key \
		and asset.get("ot_unified_picture") == true and asset.get("image_selection_request") == HIY01 \
		and frame.get("args", {}).get("ot_approx_bg_effects", {}).get("processing_word") == 1
