extends SceneTree
## Use the complete beta1 data. Resolve movie requests without starting a decoder
## or supplying a completion receipt to either story controller.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Presentation := preload("res://formal/presentation.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Endings := preload("res://formal/ui/ending/library.gd")
const Opening := preload("res://formal/ota_service_control.gd")

var session := Session.new()
var show := Presentation.new()


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	quit(1)
	root.add_child(show)
	var ok := _check()
	show.free()
	Catalog.FastArt.release()
	if ok:
		print("Story film requests, source positions and return gates passed")
		quit(0)


func _check() -> bool:
	if not session._prepare() or not show.configure(Paths.root()):
		printerr("Cannot load the complete beta1 story and media indexes")
		return false
	var misaki := _misaki()
	var opening := _opening()
	if not misaki:
		printerr("OTV M09_01 ending request or return gate failed")
	if not opening:
		printerr("OTA 50_1 opening request or return gate failed")
	return misaki and opening


func _at(media: Dictionary, ref: Dictionary, coordinate: String, site: int) -> bool:
	var trigger: Dictionary = media.get("original_site", {})
	return trigger.get("source") == ref.source and trigger.get("scene") == ref.scene \
			and trigger.get("coordinate") == coordinate and trigger.get("site") == site


func _bound(id: String, ref: Dictionary, media: Dictionary, coordinate: String, site: int) -> bool:
	if show._catalog.movie(ref, media, true).get("files", {}).get("main", "").is_empty():
		printerr("Movie file unavailable for ", id)
		return false
	if not _at(media, ref, coordinate, site):
		printerr("Missing or incorrect original trigger for ", id, " ", media.get("original_site"))
		return false
	var host: Object = session._side_host
	var key: String = media.asset_key
	var use: int = media.use_id
	for other: Dictionary in [ref.merged({"scene": "other"}, true), ref.merged({"source": "other"}, true)]:
		if host.film_media(id, other, key, use).has("original_site"):
			return false
	return not host.film_media(id, ref, key, use + 1).has("original_site") \
			and not host.film_media(id, ref, "", use).has("original_site")


func _misaki() -> bool:
	var host: Object = session._side_host
	var ref: Dictionary = host.story_ref("OTV", "M09_01", "host-otv.misaki_next")
	if ref.is_empty():
		return false
	var step: Dictionary = host.store.step_at(host.store.load_scene(ref.source, ref.scene), ref.step)
	var plan: Dictionary = host.resolve(ref, step, {}, "test", "1")
	if plan.get("kind") != "video" or plan.action.command != "movie.start":
		return false
	var media: Dictionary = plan.action.media
	if not _bound("otv.misaki.ed", ref, media, "PSV_BYTE", 147019) or Endings.match_cue(ref, media) != "misaki":
		return false
	var entry: Dictionary = host.films["otv.misaki.ed"]
	var target: Dictionary = host.candidate(ref, step, "OTV", "M09_02")
	if entry.resume.site != "Task6400" or target.is_empty() or target.scene != entry.after_resume.scene \
			or plan.action.args.completion_site != entry.playback.wait_fence.site \
			or plan.action.args.completion_site != 147530 or not plan.action.args.skip_inputs.is_empty():
		return false
	if host.finish(ref, step, plan.state, "test", "1", {}).get("kind") != "blocked":
		return false
	var seen := {"profile": {"otv_misaki_movie_viewed": true}}
	var repeat: Dictionary = host.resolve(ref, step, seen, "test", "2")
	if repeat.get("kind") != "video" or repeat.action.args.skip_inputs != ["start_edge"]:
		return false
	var white := show._exact_picture(ref, "native-147178", "Task6380:L6980", "CG.cpk::BG_WHITE.png", 85370)
	var black := show._exact_picture(ref, "native-147592", "Task6400:L6999", "CG.cpk::BG_BLACK.png", 85371)
	return show._catalog.texture(white) != null and show._catalog.texture(black) != null


func _opening() -> bool:
	var ref := {"source": "OTA", "scene": "50_1", "step": "ota:50_1:31482"}
	var doc: Dictionary = session._load_target_scene(ref)
	var step: Dictionary = session._store.step_at(doc, ref.step)
	var context := {"root": ref.scene, "mode": "ordinary", "epoch": "test", "visit_id": "1",
		"flags": {"249": 1, "267": 0}, "app_playback_enabled": true, "config_movie_enabled": true}
	var plan := Opening.plan(ref, step, context)
	if plan.get("kind") != "wait" or plan.action.command != "movie.start":
		return false
	var media: Dictionary = plan.action.media
	var host: Object = session._side_host
	var legacy: Dictionary = host.film_media("ota.op", ref, media.asset_key, media.use_id)
	if not _bound("ota.op", ref, legacy, "TOB_FILE", 31482) or not _at(media, ref, "TOB_FILE", 31482):
		return false
	if plan.action.args.completion_site != 31611 or host.films["ota.op"].resume.site != 31611 \
			or session._store.step_at(doc, "ota:50_1:31611").is_empty():
		return false
	if Opening.finish(ref, step, context, {}).get("kind") != "blocked":
		return false
	context.config_movie_enabled = false
	var disabled := Opening.plan(ref, step, context)
	if disabled.get("outcome") != "setting_off" or disabled.next_site != 31611:
		return false
	context.flags["267"] = 1
	return Opening.plan(ref, step, context).get("kind") == "blocked"
