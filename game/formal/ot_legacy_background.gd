extends RefCounted
## Each legacy fill is between two adjacent source lines with no intervening
## draw. Preserve only the original page that the same visit already owns.
## Each scene still performs its own next transition (including solid fills).
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Transition := preload("res://formal/ot_approx_transition_adapter.gd")
const Gallery := preload("res://formal/gallery_recall.gd")
const PAGES := {
	# +5608 clears the actors, leaving the +1012 background through line 122.
	"s01_04n.sob": {"site":1012, "role":"background", "calls":{7680:"bg73"}, "fills":{14:"white"}},
	# Both source pose changes at +6540 and +7256 keep BG58B.
	"s01_08d4.sob": {"site":3628, "role":"background", "calls":{10456:"bg58b"}, "fills":{18:"white"}},
	# The real white transition (+3796..3916) ends before BG36A and line 84.
	"s01_13c1.sob": {"site":3964, "role":"background", "calls":{14422:"bg36a"}, "fills":{9:"white"}},
	"s01_15b.sob": {"site":6064, "calls":{17014:"asu20"}, "fills":{18:"white", 19:"black"}},
	"s03_12a.sob": {"site":24664, "role":"background", "fills":{98:"pulse", 99:"black"},
		# +24664 selects one of eight pages. Keep exactly the selected use, never reroll.
		"calls":{38004:"bg07b_0", 38005:"bg07b_1", 38006:"bg07b_2", 38007:"bg07b_3",
			38008:"bg07b_4", 38009:"bg07b_5", 38010:"bg07b_6", 38011:"bg07b_7"}},
	# No drawing between +42404 and +42496. Match each of the four retired
	# writes separately so the first cannot discard the page used by the rest.
	"s03_21a.sob": {"site":26520, "role":"background", "calls":{43656:"bg25"},
		"fills":{101:"pulse2400", 102:"bg24", 103:"nar23a", 104:"white"}},
	"s03_21c.sob": {"site":9876, "calls":{44024:"nar25a"}, "fills":{5:"white", 6:"black"}},
	"s04_03d.sob": {"site":30540, "calls":{48159:"bg52"}, "role":"background", "fills":{60:"black"}},
	# Leave the genuine +5724 white prepare and +5804 swap after line 114.
	"s04_06l.sob": {"site":4324, "role":"background", "calls":{50883:"bg02"}, "fills":{25:"white"}},
	"s04_25b.sob": {"site":15604, "calls":{58250:"kob25b"}, "protected":true, "fills":{37:"black"}},
	"s04_27a.sob": {"site":18716, "calls":{59345:"kob27b"}, "fills":{36:"white", 37:"black"}},
}
const BACKGROUND := {"asset_size":[2560,1440], "canvas":[1920,1080], "fit":"contain",
	"if_background_blank":false, "keep_across_scenes":true}
const PULSE := {"declared_duration_ms":1200, "direction":"out", "duration_ms":1200,
	"mode":"black_pulse", "phase_ms":[600,600], "suppress_on_skip":true}
const LONG_PULSE := {"declared_duration_ms":2400, "direction":"out", "duration_ms":2400,
	"mode":"black_pulse", "phase_ms":[1200,1200], "suppress_on_skip":true}
const OTHER_IMAGES := {"bg24":[1600,1200], "nar23a":[1920,1080]}


static func keep_source_page(location: Dictionary, action: Dictionary, row: Dictionary, stage) -> bool:
	if preload("res://formal/ot_audit_cg.gd").retain_background(location, action, row, stage):
		return true
	var scene: String = location.get("scene", "")
	if location.get("source") != "OT" or not PAGES.has(scene) \
			or not location.get("epoch") is String or location.epoch.is_empty() \
			or not location.get("visit_id") is String or location.visit_id.is_empty() \
			or action.get("epoch") != location.epoch or action.get("visit_id") != location.visit_id:
		return false
	var target: Dictionary = PAGES[scene]
	if stage.all_ages and target.get("protected", false):
		return false
	if action.has("ot_recall_visit") and not _same_replay(location, action):
		return false
	var base := scene.trim_suffix(".sob")
	for index: int in target.fills:
		var site := "stage[%d]" % index
		var step := "g08:ot_%s:%s" % [base, site]
		if location.get("step") != step:
			continue
		if action.get("kind") != "action" or action.get("native_dispatched", false) \
				or action.get("id") != step or action.get("priority") != "production_fallback" or action.get("wait") != "none" \
				or action.get("origin") != {"locator":"story/scene_ot_%s.tjs" % base, "site":site, "system":"legacy_production"}:
			return false
		var fill: String = target.fills[index]
		if fill in ["pulse", "pulse2400"]:
			# An unmatched pulse would retire the OT host before the next fill.
			var pulse := LONG_PULSE if fill == "pulse2400" else PULSE
			if action.get("command") != "stage.fade" or action.get("fallback_domain") != "fade" \
					or action.has("media") or not Transition._same(action.get("args"), pulse):
				return false
		else:
			var image := "legacy_game:story_assets/bg__bg_%s.jpg" % fill
			var args := BACKGROUND
			if OTHER_IMAGES.has(fill):
				image = "legacy_game:story_assets/bg__%s.jpg" % fill
				args = BACKGROUND.merged({"asset_size":OTHER_IMAGES[fill]}, true)
			if action.get("command") != "stage.background" or action.get("fallback_domain") != "background" \
					or not Transition._same(action.get("args"), args) or action.get("media") != {"product_asset":image} \
					or row.get("status") != "staged" or row.get("reason") != "explicit_product_fallback" \
					or row.get("reference") != {"source":"OT", "scene":scene, "step_id":step,
						"priority":"production_fallback", "product_asset":image}:
				return false
		return _owns_page(stage, scene, location.visit_id, target)
	return false


static func _same_replay(location: Dictionary, action: Dictionary) -> bool:
	# Only this admitted, non-prefix replay shares the +15604 page across
	# +18416..+18508. The session owns all unlock and age checks.
	if location.get("scene") != "s04_25b.sob" or location.get("step") != "g08:ot_s04_25b:stage[37]":
		return false
	var slot := Gallery._live_slot(location, action)
	return not slot.is_empty() and not action.ot_recall_visit.has("prefix") \
		and slot.page == 0 and slot.index == 11 and slot.H699_action == 30 \
		and slot.entry.mode == "unconditional_G892_nonzero_branch" \
		and slot.entry.entry_pc == 612 and slot.return.gate_pc == 48596


static func _owns_page(stage, scene: String, visit: String, target: Dictionary) -> bool:
	var live = stage._ot_approx_host
	var scope := {"source":"OT", "scene":scene, "visit_id":visit}
	if live == null or live.scope != scope or stage._ot_visual_scope != scope:
		return false
	var page: Dictionary = stage._background_data
	if live.transition.is_active():
		var pending: Dictionary = live.transition.active
		if pending.get("scope") != scope or pending.get("owner") != live.transition.port.clock.serial:
			return false
		page = pending.get("new_frame", {}).get("background", {})
	elif stage._background.texture == null or not stage._background.visible:
		return false
	var asset: Dictionary = page.get("asset", {})
	if asset.get(Pictures.MARKER) != true:
		return false
	for use_id: int in target.calls:
		var key := "OT:PIC.LPK/%s.elg" % target.calls[use_id]
		if asset.get("asset_key") != key:
			continue
		var request := {"source":"OT", "scene":scene, "site":target.site, "use_id":use_id,
			"asset_key":key, "role":target.get("role", "named_cg_or_overlay")}
		return Transition._same(asset.get("image_selection_request"), request)
	return false
