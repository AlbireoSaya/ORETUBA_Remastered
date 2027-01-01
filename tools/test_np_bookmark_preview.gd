extends SceneTree
## A chapter miniature restores the NP picture without acquiring any mixer lane.
## The same unavailable track must still fail a live restore.
const Paths := preload("res://formal/data_paths.gd")
const Chapters := preload("res://formal/cleared_chapter_select.gd")
const Rating := preload("res://formal/age_rating.gd")
const Host := preload("res://formal/presentation.gd")
const Preview := preload("res://formal/navigation_preview.gd")
const PreviewTitle := preload("res://flowchart/flow_preview_title.gd")
var owner := Host.new()
var preview := Preview.new()
var requests := 0
var commits := 0
var checks := 0
var errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		printerr("NP preview failed ", label)
		errors += 1


func _unavailable(_row: Dictionary) -> Dictionary:
	requests += 1
	return {}


func _run() -> void:
	var menu := Chapters.new()
	var age := Rating.new()
	root.add_child(owner)
	root.add_child(preview)
	preview.add_child(PreviewTitle.new())
	if not owner.configure(Paths.root()) or not age.configure(Paths.root()) \
			or not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")):
		preview.free()
		owner.free()
		quit(2)
		return
	owner._stage.set_all_ages(true)
	preview.configure(Paths.root(), owner)
	preview._prepare_stage()
	if not is_instance_valid(preview._stage):
		preview.free()
		owner.free()
		quit(2)
		return
	var miniature = preview._stage._np_r10
	miniature._audio._resolve_asset = _unavailable
	var total := 0
	var locked := 0
	var audio_cards := 0
	var sample := {}
	for id: String in menu._bookmarks._entries:
		if not id.begins_with("NP:"):
			continue
		total += 1
		if age.chapter_locked(id):
			locked += 1
			preview.start(true, [], "", func(): return true)
			_check(not preview._stage.visible and preview._locked.visible, "locked " + id)
			continue
		var directory := menu._directory
		var ticket := menu._bookmarks.resolve(id, directory.chapters[id], directory.picture_sources.get(id, ""))
		if not ticket.has("bookmark"):
			_check(false, "ticket " + id)
			continue
		var ref: Dictionary = ticket.bookmark.runtime.reference
		var shot: Dictionary = ticket.bookmark.presentation
		var visual: Dictionary = shot.np_r10_visual
		var before := var_to_bytes(shot)
		if not visual.audio.get("lanes", {}).is_empty():
			audio_cards += 1
			if sample.is_empty():
				sample = visual
		var frame := {"presentation": shot, "reference": ref, "speaker": "", "text": "Preview"}
		preview.start(false, [frame], "", func(): return true)
		var background: Dictionary = visual.background
		var drawn: bool = miniature._background_image.texture != null
		if background.get("row", {}).is_empty() and background.has("color"):
			drawn = not drawn and miniature._root_layer.color == miniature._rgb(int(background.color), 256)
		_check(preview._stage.visible and miniature.visible and drawn, id)
		_check(miniature._audio._lanes.is_empty() and miniature._audio._prepared.is_empty(), "live audio " + id)
		_check(var_to_bytes(shot) == before, "source " + id)
	_check(total == 26 and locked == 3 and audio_cards == 22, "chapter coverage")
	_check(requests == 0, "preview opened audio " + str(requests))
	if not sample.is_empty():
		_check_live(sample, miniature)
	else:
		_check(false, "missing saved audio")
	preview.stop()
	preview.free()
	owner.free()
	print("NP preview ", total, " entries, ", audio_cards, " with audio, ", checks, " checks, errors ", errors)
	quit(1 if errors else 0)


func _check_live(sample: Dictionary, miniature) -> void:
	var invalid := sample.duplicate(true)
	invalid.audio.lanes = []
	_check(not miniature.restore(invalid), "accepted invalid lane list")
	var live = owner._np_r10
	live._audio._resolve_asset = _unavailable
	var silent := sample.merged({"audio": {}}, true)
	_check(live.restore(silent), "prime the live stage")
	var generation: int = live._generation
	var current: Dictionary = live.snapshot()
	var prior := requests
	var restored: bool = live.restore(sample, func() -> void: commits += 1)
	_check(not restored and requests > prior and commits == 0, "live unavailable audio")
	_check(live._audio._lanes.is_empty(), "failed live restore left audio")
	_check(live._generation == generation and live.snapshot() == current, "live stage cleared before audio admission")
	var shot := owner.snapshot()
	shot["np_r10_visual"] = sample
	generation = live._generation
	current = live.snapshot()
	prior = requests
	_check(not owner.restore(shot, false, {}, {}, func() -> void: commits += 1)
		and requests > prior and commits == 0, "host accepted an unavailable track")
	_check(live._generation == generation and live.snapshot() == current, "host erased current picture")
	_check(live.restore(silent, func() -> void: commits += 1) and commits == 1, "silent live restore")
	var key: String = sample.audio.lanes.keys()[0]
	for change: Dictionary in [{"stage":{}}, {"waiting_repeat":2}, {"source_row_valid":[]},
			{"shared_loop":"yes"}, {"voice_wait_preference":1}, {"repeat_left_ms":1}]:
		invalid = sample.duplicate(true)
		invalid.audio.lanes[key].merge(change, true)
		_check(not miniature.validate_snapshot(invalid), "accepted lane " + str(change))
	for change: Dictionary in [{"use_id":[]}, {"site":false}, {"scene":42}, {"parts":[false]}, {"parts":[]},
			{"use_id":0.5}, {"parts":[{"byte_sha256":"bad"}]}, {"parts":[{"relative_path":17,"byte_sha256":"0".repeat(64)}]}]:
		invalid = sample.duplicate(true)
		invalid.audio.lanes[key].rows[0].merge(change, true)
		_check(not miniature.validate_snapshot(invalid), "accepted source " + str(change))
