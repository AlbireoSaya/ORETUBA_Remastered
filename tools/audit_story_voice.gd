extends SceneTree
## godot --headless --single-threaded-scene --audio-driver Dummy --path game --script ../tools/audit_story_voice.gd -- --formal-data-root=/path/to/formal_data
## Reads installed chapters, manuscript pins, voice operands and decoded stream durations.
## Counts line sites, not route visits. No profile access, transcript or audio export.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Book := preload("res://formal/manuscript.gd")
const Text := preload("res://formal/script_text_format.gd")
const Speaker := preload("res://formal/speaker_display.gd")
const NP := preload("res://formal/np_r10_media_access.gd")
const OTA := preload("res://formal/side_ota_chapter_audio.gd")
const Choice := preload("res://formal/ota_voiced_choice.gd")
const Payload := preload("res://formal/audio_payload_store.gd")
const Shell := preload("res://prelude_full_flow_shell.gd")
const Gate := preload("res://formal/prelude_six_chapter_gate.gd")
const History := preload("res://formal/ui/log_voice.gd")
const EXPECTED := {"OT": 388, "OTA": 171, "OTR": 32, "OTV": 27, "NP": 26, "Prelude": 55}
const LINE_COUNTS := {"OT": 57865, "OTA": 18007, "OTR": 3919, "OTV": 4323, "NP": 1877, "Prelude": 9002}
const VOICE_COUNTS := {"OT": 21727, "OTA": 11204, "OTR": 1371, "OTV": 1386, "NP": 68, "Prelude": 4426}

var session := Session.new()
var np := NP.new()
var _catalog
var stats := {}
var failures := {}
var checked := {}
var decoded := {}


func _initialize() -> void:
	call_deferred("_run")


func _finalize() -> void:
	Catalog.FastArt.release()


func _count(source: String, key: String, amount := 1) -> void:
	var counters: Dictionary = stats.get_or_add(source, {})
	counters[key] = counters.get(key, 0) + amount


func _fail(id: String, step: String, reason: String) -> void:
	var key := id.get_slice(":", 0) + "." + reason
	failures[key] = failures.get(key, 0) + 1
	if failures[key] <= 5:
		printerr("FAIL ", id, " ", step, " ", reason)


func _run() -> void:
	quit(1)
	_catalog = Catalog.open(Paths.root())
	if not _catalog.error.is_empty() or not session._prepare() or not session._prepare_np_r10():
		printerr("Cannot open installed story data.")
		return
	np.configure(_catalog)
	var manifest: Dictionary = Catalog.FastData.document(Paths.manifest_path())
	var chapters: Dictionary = Catalog.FastData.document(Paths.flow_dir().path_join("chapter-directory-r01.json")).chapters
	_prelude(chapters)
	for pin: Dictionary in manifest.scenes:
		var id: String = pin.source + ":" + pin.scene
		if not chapters.has(id):
			continue
		var doc := session._load_target_scene(pin, false, false, Session.NP_R10_SHA if pin.source == "NP" else null)
		if doc.is_empty() or checked.has(id):
			_fail(id, "", "invalid_scene")
			continue
		_scene(doc)
		checked[id] = true
	for id: String in chapters:
		if not checked.has(id):
			_fail(id, "", "not_scanned")
	for source: String in EXPECTED:
		var counters: Dictionary = stats.get(source, {})
		if counters.get("chapters") != EXPECTED[source] or counters.get("lines") != LINE_COUNTS[source] \
				or counters.get("streams") != VOICE_COUNTS[source]:
			_fail(source, "", "coverage")
		print(source, " ", JSON.stringify(counters))
	print("Chapters ", checked.size(), " cached voice streams ", decoded.size(), " failures ", JSON.stringify(failures))
	if failures.is_empty():
		quit(0)


func _page(s: String, scene: String, step: String, row: Dictionary) -> void:
	var id := s + ":" + scene
	_count(s, "lines")
	if row.is_empty():
		_fail(id, step, "missing_book")
		return
	var label := Speaker.label(row.speaker)
	if row.get("anonymous", false):
		_count(s, "anonymous")
		if not label.is_empty():
			_fail(id, step, "anonymous_nameplate")
	elif not row.speaker.is_empty():
		_count(s, "named")
		if label.replace("　", "").strip_edges().is_empty() or "\n" in label or "\r" in label or "�" in label:
			_fail(id, step, "speaker")
		if label.length() > 12:
			_count(s, "long_label")
	var shown := Text.visible_text(s, row.text, row.speaker, id, step)
	if shown.replace("　", "").strip_edges().is_empty() or "�" in shown:
		_fail(id, step, "invalid_display_text")
	if shown.begins_with("<") and ">" in shown.left(6):
		_count(s, "leading_angle")
	if row.get("voice_hint", "") != "":
		_count(s, "hint")


func _scene(doc: Dictionary) -> void:
	var s: String = doc.source
	var scene: String = doc.scene
	var id := s + ":" + scene
	var site := {}
	var arms := {}
	_count(s, "chapters")
	for step: Dictionary in doc.steps:
		if s == "OTA" and step.get("command") == "audio.ota_chapter":
			_ota(scene, step, arms)
		if step.kind != "line":
			continue
		if site.has(step.id):
			_fail(id, step.id, "duplicate_step")
		site[step.id] = step
		var row := Book.line(s, scene, step.id)
		_page(s, scene, step.id, row)
		var body := session._store.read_line(doc, step)
		if row.is_empty() or body.is_empty() or body.get("manuscript_id") != row.id \
				or body.get("speaker") != row.speaker or body.get("text") != row.text:
			_fail(id, step.id, "line_evidence")
			continue
		var hint: String = row.get("voice_hint", "")
		if s == "NP":
			_np(scene, step, hint)
		elif s == "OTA":
			# OTA voice_hint also contains stage labels and omits some actor codes.
			# The source instruction and its page PC determine actual playback.
			var arm: Dictionary = arms.get(step.id, {})
			if arm.get("pc", -1) != step.ota_page.voice_site:
				_fail(id, step.id, "arm_site")
			var key: String = arm.get("name", "")
			if key != hint.to_lower():
				_count(s, "operand_only" if hint.is_empty() else "hint_only" if key.is_empty() else "hint_differs")
			arms.erase(step.id)
		else:
			_direct(s, scene, step, hint)
	for k: String in arms:
		_fail(id, k, "orphan_arm")
	for key: String in Book._steps(s, scene):
		if not site.has(key):
			_count(s, "outside_default_projection")
	if s == "OT":
		_ot_views(scene, site)


func _ot_views(scene: String, sites: Dictionary) -> void:
	var ref := {"source": "OT", "scene": scene}
	for pair: Array in [[true, session._cues.whole_plan], ["opening", session._cues.opening_plan],
			["inherited", session._cues.inherited_plan]]:
		if pair[1].scene_pin(scene).is_empty():
			continue
		var alt := session._load_target_scene(ref, pair[0])
		var seen := {}
		_count("OT", "alternate_views")
		for step: Dictionary in alt.get("steps", []):
			if step.kind != "line":
				continue
			if seen.has(step.id) or not sites.has(step.id):
				_fail("OT:" + scene, step.id, "alternate_identity")
				continue
			seen[step.id] = true
			for field: String in ["line_ref", "voice", "voice_request", "voice_gate"]:
				if step.get(field) != sites[step.id].get(field):
					_fail("OT:" + scene, step.id, "alternate_" + field)
		if alt.is_empty() or seen.size() != sites.size():
			_fail("OT:" + scene, "", "alternate_count")


func _direct(s: String, scene: String, step: Dictionary, hint: String) -> void:
	var id := s + ":" + scene
	var wanted: Dictionary = step.voice if step.get("voice") is Dictionary else {}
	var request: Variant = step.get("voice_request")
	if hint.is_empty() and wanted.is_empty() and (request == null or str(request).is_empty()):
		return
	if str(request).to_lower() != hint.to_lower():
		_fail(id, step.id, "request_hint")
	var ref := {"source": s, "scene": scene, "step": step.id}
	var selection: Dictionary = _catalog.find(ref, wanted, "audio")
	var binding: Dictionary = selection.get("reference", {})
	var key: String = binding.get("asset_key", "")
	var expected := "VOICE.AWB::@id=" + hint if s == "OTV" else hint.to_lower() + ".ogg"
	if selection.get("status") != "staged" or binding.get("step_id") != step.id \
			or binding.get("scene") != scene or binding.get("source") != s:
		_fail(id, step.id, "binding")
	if not key.to_lower().ends_with(expected.to_lower()):
		_fail(id, step.id, "voice_operand")
	_stream(id, step.id, selection.get("files", {}).get("main", ""))


func _stream(id: String, step: String, path: String, owner := {}) -> void:
	var s := id.get_slice(":", 0)
	var part: Dictionary = _catalog.payload_part(path, owner) if not owner.is_empty() else {}
	var key: String = part.get("path", path)
	if not part.is_empty():
		_count(s, "payload")
	if not decoded.has(key):
		var stream: AudioStream = _catalog.payload_stream(part) if not part.is_empty() else _catalog.audio(path)
		decoded[key] = stream != null and is_finite(stream.get_length()) and stream.get_length() > 0.0
	if not decoded[key]:
		_fail(id, step, "voice_decode")
	else:
		_count(s, "streams")


func _ota(scene: String, step: Dictionary, arms: Dictionary) -> void:
	var ref := {"source": "OTA", "scene": scene, "step": step.id}
	var id := "OTA:" + scene
	var page: String = step.args.get("story_step", "")
	var pc := int(step.origin.site.offset)
	if step.origin.site.get("opcode") == 24 and page.begins_with("line-"):
		var selected: Dictionary = step.args.performance.selected
		if arms.has(page) or selected.get("physical_slot") != 6 or not selected.get("has_named_voice_operand") is bool \
				or step.args.get("resources", []).size() != int(selected.has_named_voice_operand):
			_fail(id, page, "invalid_arm")
			return
		arms[page] = {"pc": pc}
	for row: Dictionary in step.args.get("resources", []):
		if not str(row.get("role", "")).begins_with("voice"):
			continue
		var role: String = row.role
		var path := OTA._path(self, ref, row, role)
		var owner := {}
		if role == "voice_line":
			if arms.has(page) and arms[page].pc == pc:
				arms[page]["name"] = str(row.asset_key).get_slice(":", 2).get_basename().to_lower()
				owner = Payload.owner("OTA", scene, pc, role, int(row.use_id), row.asset_key)
			elif Choice.cue_bound(ref, step) and Choice.SOURCE[scene].asset_key == row.asset_key:
				_count("OTA", "voiced_prompt")
			else:
				_fail(id, page, "unbound_voice_operand")
		_count("OTA", role)
		_stream(id, step.id, path, owner)


func _np(scene: String, step: Dictionary, hint: String) -> void:
	var line: Dictionary = step.np_line
	var use: Variant = line.get("voice_setup_use_id")
	if use == null and hint.is_empty():
		return
	var id := "NP:" + scene
	if use == null:
		_fail(id, step.id, "no_use")
		return
	var row := np.material(int(use))
	var semantics: Dictionary = session._np_node(row.get("node", "")).get("semantics", {})
	var voice: Dictionary = semantics.get("voice", {})
	var following: Dictionary = voice.get("following_print", {}).get("site", {})
	if voice.get("use_id") != use or row.get("role") != "story_voice" or row.get("scene") != scene \
			or following.get(step.id.get_slice("/", 1)) != step.id.get_slice("/", 2).to_int() \
			or str(voice.get("name", "")).to_lower() != hint.to_lower():
		_fail(id, step.id, "voice_operand")
	if semantics.get("rule") == "voice_first_miss" and row.get("selection_status") == "missing":
		_count("NP", "source_first_miss")
		return
	var clip := np.audio(row)
	if semantics.get("rule") != "voice_present" or clip.is_empty() or clip.stream.get_length() <= 0.0:
		_fail(id, step.id, "voice_decode")
		return
	_count("NP", "streams")
	if absi(roundi(clip.stream.get_length() * 1000.0) - int(voice.get("original_duration_basis_ms", -1))) > 1:
		_fail(id, step.id, "voice_deadline")


func _prelude(chapters: Dictionary) -> void:
	var source := Paths.content_dir().path_join("prelude-source")
	# Audit the execution and audio pins without requiring visual adapter imports.
	var registry: Dictionary = preload("res://fast/ledger.gd").registry(
		source.path_join("resource-review/full-flow-shell-next/registry.json"), Shell.REG_SHA, true)
	var store := Shell.Store.new()
	var audio := History._prelude_audio(null)
	if audio == null or registry.get("schema") != "prelude-full-flow-shell/1" or not store.open_manifest(
			source.path_join(registry.execution_manifest.file), source.path_join("integration/full-pack/text"),
			registry.execution_manifest.sha256):
		_fail("Prelude", "", "setup")
		return
	for pin: Dictionary in registry.scenes:
		var scene: String = pin.scene
		var id := "Prelude:" + scene
		var doc := store.load_registered_scene("Prelude", scene, source.path_join(pin.execution.file), pin.execution.sha256)
		if doc.is_empty() or checked.has(id) or not chapters.has(id):
			_fail(id, "", "register")
			continue
		checked[id] = true
		_count("Prelude", "chapters")
		for step: Dictionary in doc.steps:
			if step.kind != "line":
				continue
			var row := Book.line("Prelude", scene, step.id)
			_page("Prelude", scene, step.id, row)
			var event := Gate.body(step)
			if event.is_empty() or row.is_empty() or not Book.legacy_matches(row, step.text, step.get("speaker", "")):
				_fail(id, step.id, "line_evidence")
				continue
			var name_hint: String = event.text.get("source_voice_exact", "")
			if name_hint.to_lower() != str(row.get("voice_hint", "")).to_lower():
				_fail(id, step.id, "request_hint")
			if name_hint.is_empty():
				continue
			var binding: Dictionary = audio.lookup(scene, int(event.pc))
			if binding.get("operation") != "voice_body" or binding.voice_name != name_hint \
					or binding.origin_site.sha256 != event.text.display.sha256 or binding.body.source_addr != event.text.operand_pc \
					or not audio.roles.has(name_hint.left(3).to_upper()):
				_fail(id, step.id, "voice_operand")
			elif audio.decode(binding.media[0]) == null:
				_fail(id, step.id, "voice_decode")
			else:
				_count("Prelude", "streams")
