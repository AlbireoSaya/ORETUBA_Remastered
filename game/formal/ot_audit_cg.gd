extends RefCounted
## Source +108632 replaces the visible actors with YY_15 in both branches.
## Until the +108908 swap there is only dialogue and the +112284 shake.
## The ordinary SAK01 layer is still needed on the opposite page.
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Transition := preload("res://formal/ot_approx_transition_adapter.gd")
const BRANCHES := {
	"s03_06e1.sob": {"first":91, "slot":1, "rect":[584,47,751,1033], "site":24616, "use":33204, "spare":24196},
	"s03_06e2.sob": {"first":96, "slot":2, "rect":[653,235,614,845], "site":26944, "use":33418, "spare":26524},
}
const POSES := ["sak01h","sak01f","sak01","sak01f"]
const CG := "OT:PIC.LPK/yy_15.elg"
const LEGACY_BG := "legacy_game:story_assets/bg__yy_15.jpg"
## +5916..+11100 has five +108632 KOB13(A) calls, no actor calls.
## The paired stage[14..16,26,28..29] already follow the source span.
const KOB_PAGES := [
	{"site":5916, "use":53106, "key":"OT:PIC.LPK/kob13a.elg", "first":8,
		"poses":["kob03","aki02l","aki02a","aki02h","aki02h","aki02j"]},
	{"site":8596, "use":53122, "key":"OT:PIC.LPK/kob13a.elg", "first":17,
		"poses":["kob03n","aki02e","kob03g","kob03","aki02i","kob03","kob03a","aki02","kob03"]},
	{"site":10420, "use":53130, "key":"OT:PIC.LPK/kob13.elg", "first":27, "poses":["aki02b"]},
	{"site":10772, "use":53133, "key":"OT:PIC.LPK/kob13a.elg", "first":31, "poses":["kob03c","aki02c"]},
]


static func retain(location: Dictionary, action: Dictionary, stage, catalog) -> bool:
	if catalog == null or action.get("command") != "stage.sprite_show" or action.get("fallback_domain") != "sprite":
		return false
	if location.get("scene") == "s04_12a.sob":
		return _retain_kobato(location, action, stage)
	var pin: Dictionary = BRANCHES.get(location.get("scene"), {})
	if pin.is_empty():
		return false
	var args := {"canvas":[1920,1080], "family":"sak", "operation":"chr_add", "rect":pin.rect, "slot":pin.slot, "z":17}
	if not Transition._same(action.get("args"), args):
		return false
	for i: int in POSES.size():
		if action.get("media") == {"product_asset":"legacy_game:story_assets/chr__%s.png" % POSES[i]} \
				and _owns(location, action, stage, pin, pin.first + i):
			return true
	return false


static func _retain_kobato(location: Dictionary, action: Dictionary, stage) -> bool:
	for page: Dictionary in KOB_PAGES:
		for i: int in page.poses.size():
			var pose: String = page.poses[i]
			if action.get("media") != {"product_asset":"legacy_game:story_assets/chr__%s.png" % pose}:
				continue
			var slot := 1 if pose.begins_with("aki") else 0
			var rect := [140,182,729,898] if slot == 1 else [1176,184,481,896]
			match pose:
				"kob03": rect = [1190,184,452,896]
				"kob03c": rect = [1192,184,448,896]
				"aki02b": rect = [0,0,1920,1080]
			var args := {"canvas":[1920,1080], "family":pose.left(3),
				"operation":"chr_expr" if page.first + i == 12 else "chr_add",
				"rect":rect, "slot":slot, "z":11 + slot}
			if Transition._same(action.get("args"), args) and _owns(location, action, stage, page, page.first + i):
				return true
	return false


static func retain_background(location: Dictionary, action: Dictionary, row: Dictionary, stage) -> bool:
	var pin: Dictionary = BRANCHES.get(location.get("scene"), {})
	if pin.is_empty() or action.get("command") != "stage.background" or action.get("fallback_domain") != "background" \
			or action.get("media") != {"product_asset":LEGACY_BG} or row.get("status") != "staged" \
			or row.get("reason") != "explicit_product_fallback" or row.get("reference") != {"source":"OT",
				"scene":location.scene, "step_id":action.get("id"), "priority":"production_fallback", "product_asset":LEGACY_BG}:
		return false
	var args := {"asset_size":[1920,1080],"canvas":[1920,1080],"fit":"contain",
		"if_background_blank":false,"keep_across_scenes":true}
	return Transition._same(action.get("args"), args) and _owns(location, action, stage, pin, pin.first + 4)


static func _owns(location: Dictionary, action: Dictionary, stage, pin: Dictionary, index: int) -> bool:
	var base: String = location.scene.trim_suffix(".sob")
	var site := "stage[%d]" % index
	var step := "g08:ot_%s:%s" % [base, site]
	if location.get("source") != "OT" or location.get("step") != step or not location.get("epoch") is String \
			or location.epoch.is_empty() or not location.get("visit_id") is String or location.visit_id.is_empty() \
			or action.get("epoch") != location.epoch or action.get("visit_id") != location.visit_id \
			or action.get("id") != step or action.get("kind") != "action" or action.get("wait") != "none" \
			or action.has("actions") or action.has("ot_recall_visit") or action.get("native_dispatched",false) \
			or action.get("priority") != "production_fallback" or action.get("origin") != {
				"locator":"story/scene_ot_%s.tjs" % base, "site":site, "system":"legacy_production"}:
		return false
	if stage == null or stage._paused or not stage._sprite_data.is_empty() or not stage._sprite_nodes.is_empty():
		return false
	var live = stage._ot_approx_host
	var scope := {"source":"OT","scene":location.scene,"visit_id":location.visit_id}
	if live == null or live.scope != scope or stage._ot_visual_scope != scope:
		return false
	var page: Dictionary = stage._background_data
	var kob: bool = location.scene == "s04_12a.sob"
	if live.transition.is_active():
		# KOB13 and KOB13A can cross without a wait. Inspect the registered
		# incoming frame only, never a prior inactive background.
		var pending: Dictionary = live.transition.active
		if not kob or pending.get("scope") != scope or pending.get("owner") != live.transition.port.clock.serial \
				or pending.get("new_frame", {}).get("layers") != {}:
			return false
		page = pending.new_frame.get("background", {})
	elif not stage._background.visible or stage._background.texture == null or live.model.publication_pending \
			or live.model.visible_index != live.model.logical_to_physical[0]:
		return false
	var asset: Dictionary = page.get("asset", {})
	var request := {"asset_key":pin.get("key",CG),"role":"named_cg_or_overlay","scene":location.scene,
		"site":pin.site,"source":"OT","use_id":pin.use}
	if asset.get(Pictures.MARKER) != true or asset.get("asset_key") != request.asset_key \
			or not Transition._same(asset.get("image_selection_request"), request):
		return false
	if kob:
		return true
	var next: Dictionary = live._layer_dict(live.model.logical_to_physical[1])
	var actor: Dictionary = next.get("1", {}).get("asset", {})
	var spare := {"asset_key":"OT:CHR.LPK/sak01.elg","role":"portrait_set","scene":location.scene,
		"site":pin.spare,"source":"OT","use_id":pin.use - 1}
	return next.size() == 1 and actor.get(Pictures.MARKER) == true and actor.get("asset_key") == spare.asset_key \
			and Transition._same(actor.get("image_selection_request"), spare)
