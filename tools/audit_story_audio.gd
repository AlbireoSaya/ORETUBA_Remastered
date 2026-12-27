extends SceneTree
## Headless, read-only scan using the installed data roots and production resolvers.
## Inspect calls and bookmark descriptors, never play media or infer a visit.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Host := preload("res://formal/presentation.gd")
const Repair := preload("res://formal/chapter_av_restore.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const OTR := preload("res://formal/otr_audio_runtime.gd")
const OTV := preload("res://formal/otv_route_owner.gd")
const View := preload("res://formal/otv_audio_scene_view.gd")
const NP := preload("res://formal/np_r10_media_access.gd")
const NPPlayer := preload("res://formal/np_r10_audio.gd")
const Prelude := preload("res://formal/prelude_opening.gd")
const PreludeSave := preload("res://formal/prelude_chapter_bookmark.gd")
const FastSound := preload("res://fast/sound.gd")
const CHAPTERS := {"OT": 388, "OTA": 171, "OTR": 32, "OTV": 27, "NP": 26, "Prelude": 55}
const EXPECTED := {
	"OT": {"bgm_play": 1241, "bgm_stop": 832, "bgm_wait": 354, "body_se": 2321, "single": 6,
		"se_loop_start": 344, "se_loop_fade_in": 31, "se_loop_fade_out": 204, "se_loop_stop": 174,
		"se_one_shot": 1148, "se_one_shot_stop": 831, "se_one_shot_wait": 7, "source_missing_se23": 1,
		"bookmark": 387, "legacy_bgm_play": 367, "legacy_se_play": 3652,
		"alternate_whole": 21, "alternate_opening": 1, "alternate_inherited": 12},
	"OTA": {"bgm_115": 958, "bgm_116": 76, "bgm_parts": 1111, "se_parts": 2092, "bookmark": 161,
		"se_118": 2089, "se_119": 3, "se_120": 69, "se_121": 979, "se_124": 4, "retired_miss": 2},
	"OTR": {"otr_bgm_request": 212, "otr_bgm_fade_wait": 31, "otr_se_request": 295, "otr_se_wait": 4,
		"otr_se_clear_active": 115, "otr_se_fade_stop": 23, "parts": 505, "bookmark": 32, "projected": 126},
	"OTV": {"bgm": 175, "bgm_tracks": 28, "se": 270, "se_tracks": 45, "replaced": 445, "bookmark": 27},
	"NP": {"bgm_primary": 52, "bgm_secondary": 52, "ending_music": 1, "se_queue_item": 6, "se_single": 120,
		"stream_se_primary": 5, "stream_se_secondary": 5, "bookmark": 26, "saved_lanes": 29},
	"Prelude": {"bgm_request": 230, "bgm_wait": 63, "se_body_request": 702, "se_fade_wait": 5, "se_loop_fade_in": 3,
		"se_loop_fade_out": 51, "se_loop_start": 98, "se_loop_stop": 50, "se_one_shot": 199, "se_one_shot_stop": 153,
		"parts": 1241, "checkpoint": 44, "saved_lanes": 120},
}
var session := Session.new()
var catalog
var host := Host.new()
var menu := Menu.new()
var av := Repair.new()
var otr := OTR.new()
var otv := View.new()
var np := NP.new()
var np_player := NPPlayer.new()
var stats := {}
var chapters := {}
var counts := {}
var decoded := {}
var failed := 0
var verbose := false
var alternate_mode := false


func _initialize() -> void:
	call_deferred("_run")


func _finalize() -> void:
	host.free()
	Catalog.FastArt.release()


func _run() -> void:
	quit(1)
	verbose = "--details" in OS.get_cmdline_user_args()
	var data := Paths.root()
	catalog = Catalog.open(data)
	host._catalog = catalog
	var manifest: Dictionary = Catalog.FastData.document(Paths.manifest_path())
	var directory: Dictionary = Catalog.FastData.document(Paths.flow_dir().path_join("chapter-directory-r01.json"))
	chapters = directory.chapters
	if not catalog.error.is_empty() or not session._prepare() or not session._prepare_np_r10() \
			or not menu.configure(Paths.flow_dir(), data.path_join("prelude-chapters")) \
			or not otr.configure(data, manifest) or not _otv(data, manifest):
		printerr("Cannot open the installed story or sound programs.")
		return
	av.configure(data, true, false)
	_prelude(data)
	_np()
	_otr()
	_services(data)
	for pin: Dictionary in manifest.scenes:
		var id: String = pin.source + ":" + pin.scene
		if not chapters.has(id):
			continue
		var doc := session._load_target_scene(pin, false, false, Session.NP_R10_SHA if pin.source == "NP" else null)
		if doc.is_empty():
			_fail(id, "empty_scene")
			continue
		counts[pin.source] = counts.get(pin.source, 0) + 1
		_scan(id, doc)
		_bookmark(id)
		if pin.source == "OT":
			_alternates(id, pin)
	for key: String in CHAPTERS:
		for field: String in EXPECTED[key]:
			if stats.get(key, {}).get(field) != EXPECTED[key][field]:
				_fail(key, "coverage", field)
		print(key, " ", JSON.stringify(stats.get(key, {})))
	if stats.get("service", {}).get("audio_fields") != 38:
		_fail("service", "coverage", "audio_fields")
	print("Alternate OT calls ", JSON.stringify(stats.get("alternate", {})), " service fields ", JSON.stringify(stats.get("service", {})))
	print("Scanned chapters ", JSON.stringify(counts), " decoded ", decoded.size(), " failures ", failed)
	if counts == CHAPTERS and not failed:
		quit(0)


func _count(source: String, key: String, n := 1) -> void:
	var group: Dictionary = stats.get_or_add("alternate" if alternate_mode else source, {})
	group[key] = group.get(key, 0) + n


func _fail(id: String, reason: String, step := "") -> void:
	failed += 1
	if verbose or failed < 20:
		printerr("FAIL ", id, " ", step, " ", reason)


func _decode(path: String, sha := "") -> bool:
	if path.is_empty() or not sha.is_empty() and path.get_file().get_basename() != sha:
		return false
	if not decoded.has(path):
		var local: String = catalog.physical_path(path)
		var valid := not local.is_empty()
		if valid and path.ends_with(".ogg"):
			valid = FastSound.hash_file(local) == path.get_file().get_basename()
		var stream: AudioStream = catalog.audio(path) if valid else null
		decoded[path] = stream != null and stream.get_length() > 0.0 and is_finite(stream.get_length())
	return decoded[path]


func _alternates(id: String, pin: Dictionary) -> void:
	for pair: Array in [["whole", session._cues.whole_plan], ["opening", session._cues.opening_plan],
			["inherited", session._cues.inherited_plan]]:
		if pair[1].scene_pin(pin.scene).is_empty():
			continue
		var view: Variant = pair[0]
		if view == "whole":
			view = true
		var doc := session._load_target_scene(pin, view)
		if doc.is_empty():
			_fail(id, "alternate_scene", pair[0])
			continue
		_count("OT", "alternate_" + pair[0])
		alternate_mode = true
		_scan(id, doc)
		alternate_mode = false


func _scan(id: String, doc: Dictionary) -> void:
	var source: String = doc.source
	if source == "OTV":
		# Exercise the planner's fresh-entry path separately from old bookmarks.
		doc = otv.apply(doc, {"normal_source_entry": true, "source": source, "scene": doc.scene,
			"entry": doc.entry, "epoch": "audit", "visit_id": "audit"}, true, true)
		if doc.is_empty():
			_fail(id, "otv_plan")
			return
	for step: Dictionary in doc.steps:
		for a: Dictionary in step.get("actions", [step]):
			var loc := {"source": source, "scene": doc.scene, "step": a.id}
			var args: Dictionary = a.get("args", {})
			match a.get("command"):
				"audio.ot_source_bgm":
					_ot_bgm(id, loc, a)
				"audio.ot_source_se":
					_ot_se(id, loc, a)
				"audio.ot_reference_g850_reserve":
					_count(source, "body_se")
					if not _decode(args.row.pin.path, args.row.pin.sha256):
						_fail(id, "body_se", a.id)
				"audio.ota_chapter":
					_ota(id, loc, a)
				"otr.source_audio":
					_count(source, "projected")
					if otr.program.lookup(args.program_id).get("scene") != doc.scene:
						_fail(id, "source_id", a.id)
				"audio.otv_source_bgm", "audio.otv_source_se":
					var plan = otv.bgm if a.has("verified_otv_bgm_cue") else otv.se
					_count(source, "bgm" if plan == otv.bgm else "se")
					if plan.resolve(loc, a).is_empty():
						_fail(id, "source_id", a.id)
				"audio.bgm_play", "audio.se_play", "audio.bgm_stop", "audio.se_stop":
					if a.get("omit_legacy_if_otv_bgm", false) or a.get("omit_legacy_if_otv_se", false):
						_count(source, "replaced")
					elif a.command.ends_with("_play"):
						_legacy(id, loc, a)


func _legacy(id: String, loc: Dictionary, a: Dictionary) -> void:
	var source: String = loc.source
	var native: bool = a.get("native_dispatched", a.get("args", {}).get("native_dispatched", false))
	var row: Dictionary = catalog.find(loc, a.get("media", {}), "audio", native)
	var path: String = row.get("files", {}).get("main", "")
	_count(source, "legacy_" + a.command.get_slice(".", 1))
	if a.get("omit_legacy_cue", false):
		_count(source, "retired")
	elif a.has("omit_legacy_if_reference_audio"):
		_count(source, "conditional")
	if not _decode(path):
		if id == "OTA:11_1a" and a.get("omit_legacy_cue") == true \
				and a.id in ["g08:ota_11_1a:bgm[0]", "g08:ota_11_1a:stage[3]"]:
			_count(source, "retired_miss")
		else:
			_fail(id, "legacy_unresolved", a.id)
		if verbose:
			print("LEGACY ", id, " ", a.id, " ", row.get("reason", "decode"), " retired=", a.get("omit_legacy_cue"))


func _ot_bgm(id: String, loc: Dictionary, a: Dictionary) -> void:
	var args: Dictionary = a.args
	var op: String = args.operation
	_count("OT", "bgm_" + op)
	if op != "play":
		return
	var single := Host.AudioOT._bound_single_use(host, loc, a, int(a.origin.site.offset)) >= 0
	if single:
		_count("OT", "single")
	# Some numbered cues loop the first file directly (82), others
	# carry a verified stand-alone loop in place of an intro (88).
	var loop: String = args.get("loop", "")
	if (not single and not _decode(args.get("intro", ""))) or (not loop.is_empty() and not _decode(loop)):
		_fail(id, "bgm_media", a.id)


func _ot_se(id: String, loc: Dictionary, a: Dictionary) -> void:
	var args: Dictionary = a.args
	var op: String = args.operation
	var site := Host.AudioSE._source_site(loc, a, op)
	_count("OT", "se_" + op)
	if site < 0:
		_fail(id, "se_site", a.id)
	if op not in Host.AudioSE.PLAY:
		return
	if not Host.AudioSE._valid_request(loc, args, site, op):
		_fail(id, "se_request", a.id)
	elif args.get("original_missing", false):
		_count("OT", "source_missing_se23")
	elif not _decode(args.path, args.get("reference_media_sha256", "")):
		_fail(id, "se_media", a.id)


func _ota(id: String, loc: Dictionary, a: Dictionary) -> void:
	var code := int(a.origin.site.opcode)
	if code not in [115, 116, 118, 119, 120, 121, 124]:
		return
	var role := "bgm" if code in [115, 116] else "se"
	_count("OTA", role + "_" + str(code))
	for resource: Dictionary in a.args.get("resources", []):
		_count("OTA", role + "_parts")
		var path := Host.OTAChapterAudio._path(host, loc, resource, role)
		if not _decode(path):
			_fail(id, role + "_media", a.id)


func _otr() -> void:
	for r: Dictionary in otr.program.rows.values():
		var id: String = "OTR:" + r.scene
		if not chapters.has(id):
			_count("OTR", "non_chapter")
			continue
		_count("OTR", r.method)
		for part: Dictionary in r.media:
			_count("OTR", "parts")
			if not _decode(part.path, part.sha256):
				_fail(id, "source_media", r.id)


func _otv(data: String, manifest: Dictionary) -> bool:
	otv.bgm = OTV.Bgm.new()
	otv.se = OTV.Se.new()
	if not otv.bgm.configure(data, manifest, OTV.BGM_SHA) or not otv.se.configure(data, manifest, OTV.SE_SHA):
		return false
	for plan in [otv.bgm, otv.se]:
		for track: Dictionary in plan.tracks.values():
			var music: bool = plan == otv.bgm
			var wave := Host.AudioOTV._validated_wave(host, track) if music else Host.SeOTV._wave(host, track)
			_count("OTV", "bgm_tracks" if music else "se_tracks")
			if wave == null or wave.get_length() <= 0.0 or (track.loop_enabled and (wave.loop_mode != AudioStreamWAV.LOOP_FORWARD \
					or wave.loop_begin != track.source_loop_start or wave.loop_end != track.source_loop_end_inclusive + 1)):
				_fail("OTV", "wave", str(track.cue))
	return true


func _np() -> void:
	np.configure(catalog)
	for row: Dictionary in np._rows.values():
		if row.kind != "audio" or row.role in ["story_voice", "ending_voice"]:
			continue
		var id: String = "NP:" + row.scene
		if not chapters.has(id):
			_count("NP", "non_chapter")
		_count("NP", row.role)
		var node := session._np_node(row.node)
		if row.use_id not in node.get("semantics", {}).get("asset_uses", []) or not np_player._valid_row(row, {"node": row.node}, true):
			_fail(id, "node_binding", str(row.use_id))
		var audio := np.audio(row)
		if audio.is_empty() or not audio.stream is AudioStreamOggVorbis or audio.stream.get_length() <= 0.0:
			_fail(id, "media", str(row.use_id))


func _prelude(data: String) -> void:
	var owner := Prelude.new()
	owner._catalog = catalog
	owner._opening_root = data
	owner._data_root = data
	owner._chapter_root = data.path_join("prelude-chapters")
	owner._finish_root = data.path_join("prelude-chapter-finish")
	owner._product_chapters_enabled = true
	if not owner._prepare_audio():
		_fail("Prelude", "binding")
		owner.free()
		return
	var audio = owner._audio
	var checked := {}
	for id: String in chapters:
		if id.begins_with("Prelude:"):
			var mark: Dictionary = menu.selection(id, session._store, {}).get("prelude_checkpoint", {})
			if not mark.is_empty():
				_count("Prelude", "checkpoint")
				var saved: Dictionary = mark.audio.duplicate(true)
				saved.tracks.erase("5")
				_count("Prelude", "saved_lanes", saved.tracks.size())
				if PreludeSave.prepare_audio(saved, audio).is_empty():
					_fail(id, "checkpoint_media")
			counts["Prelude"] = counts.get("Prelude", 0) + 1
	for row: Dictionary in audio.rows.values():
		if row.operation not in audio.DIRECT:
			continue
		var id: String = "Prelude:" + row.scene
		if not chapters.has(id):
			_count("Prelude", "service")
		_count("Prelude", row.operation)
		for part: Dictionary in row.get("media", []):
			_count("Prelude", "parts")
			if not checked.has(part.sha256):
				checked[part.sha256] = audio.decode(part) != null
			if not checked[part.sha256]:
				_fail(id, "source_media", row.id)
	owner.free()


func _bookmark(id: String) -> void:
	var source := id.get_slice(":", 0)
	var selection := menu.selection(id, session._store, {})
	var b: Dictionary = selection.get("bookmark", {})
	if b.is_empty():
		_count(source, "non_bookmark")
		return
	_count(source, "bookmark")
	var runtime: Dictionary = b.runtime
	var p := av.repair(b.presentation, runtime.reference, runtime.state.get("ot", {}).get("flags", {}))
	if source == "NP":
		var state: Dictionary = p.get("np_r10_visual", {}).get("audio", {})
		if not np_player.validate_snapshot(state):
			_fail(id, "np_snapshot")
			return
		for lane: String in state.lanes:
			if lane == str(NPPlayer.VOICE_LANE):
				continue
			_count(source, "saved_lanes")
			for row: Dictionary in state.lanes[lane].rows:
				if np.audio(row).is_empty():
					_fail(id, "np_saved_media", lane)
	for channel: String in p.get("sounds", {}):
		if channel == "voice":
			continue
		var sound: Dictionary = p.sounds[channel]
		_count(source, "bookmark_lanes")
		if not _decode(sound.path):
			_fail(id, "saved_media", channel)
		if channel == "bgm:out" and not sound.get("ot_fade", {}).get("stop", false):
			_fail(id, "outgoing_without_fade", channel)
		var successor: String = sound.get("ot_successor", "")
		if not successor.is_empty() and not _decode(successor):
			_fail(id, "saved_outgoing_loop", channel)
	var loop: String = p.get("bgm_successor", "")
	if not loop.is_empty():
		_count(source, "bookmark_successor")
		if not p.sounds.has("bgm") or p.sounds.bgm.loop or not _decode(loop):
			_fail(id, "saved_loop")


func _services(data: String) -> void:
	for file: String in ["presentation-services.json", "presentation-ota-finale-services.json",
			"presentation-services.ot-04b-reconciliation-v1.json", "presentation-services.otr-04b1-public-reconciliation-v1.json",
			"presentation-services.ot-animated-opening-v1.json", "presentation-services.ot-layered-credits-v1.json",
			"presentation-services.ot-simple-credits-v1.json", "presentation-services.otr-sr05-v1.json"]:
		var doc: Dictionary = Catalog.FastData.document(data.path_join(file))
		if doc.is_empty():
			_fail(file, "service_program")
		_service_files(file, doc)


func _service_files(file: String, value: Variant) -> void:
	if value is Dictionary:
		for key: String in value:
			if not "voice" in key:
				_service_files(file, value[key])
	elif value is Array:
		for entry: Variant in value:
			_service_files(file, entry)
	elif value is String and value.begins_with("res://media/") and value.get_extension() in ["ogg", "wav"]:
		_count("service", "audio_fields")
		if not _decode(value):
			_fail(file, "service_media")
