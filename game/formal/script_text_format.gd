extends RefCounted

# Lucifen message-size markers retained by the OT and Prelude manuscripts.
const SIZE_WORDS := ["-6", "-5", "-4", "4", "5", "6", "8", "10", "12", "15", "16", "20"]
const BARE_SIZE_WORDS := ["-5", "8", "10", "15"]
const Manuscript := preload("res://formal/manuscript.gd")
const SpeakerDisplay := preload("res://formal/speaker_display.gd")
const Takashi := preload("res://formal/takashi_display.gd")

static func current_line(ref: Dictionary) -> Dictionary:
	var row := Manuscript.lookup(ref).duplicate()
	if not row.is_empty():
		row.speaker = Takashi.name_text(row.speaker)
		row.text = Takashi.body(row.text, ref.source + ":" + ref.scene, ref.step)
	return row

static func chapter(node_id: String) -> Dictionary:
	var copy := Manuscript.chapter(node_id)
	if copy.get("title") is String:
		copy.title = Takashi.title(copy.title)
	if copy.get("summary") is String:
		copy.summary = Takashi.summary(copy.summary)
	return copy

static func menu(group: String) -> Dictionary:
	# FlowChoiceProof authenticates the exact localized rows against a save.
	# Only project the caption on the button and the corresponding map card.
	return Manuscript.menu(group)

static func choice_label(ref: Dictionary, option: Dictionary) -> String:
	return Takashi.choice(Manuscript.group_for(ref), option)

# Compatibility for UI imports from previous builds.
static func ota_title(text: String) -> String:
	return Takashi.title(text)

static func revised_ot_title(text: String) -> String:
	return Takashi.title(text)

static func slot_metadata(record: Dictionary) -> Dictionary:
	var updated := record.duplicate(false)
	for field: String in ["title", "chapter_title"]:
		if updated.get(field) is String:
			updated[field] = Takashi.title(updated[field])
	if updated.get("line") is String:
		updated.line = Takashi.body(updated.line, "", "")
	if updated.get("speaker") is String:
		updated.speaker = Takashi.name_text(updated.speaker)
	var ref: Variant = record.get("source_reference")
	if ref is Dictionary and ref.get("step") is String and record.get("line") is String:
		var row := Manuscript.lookup(ref)
		if not row.is_empty() and not row.text.is_empty():
			updated.line = visible_text(ref.source, row.text, row.speaker, ref.source + ":" + ref.scene, ref.step).left(180)
			if updated.has("speaker"):
				updated.speaker = Takashi.name_text(row.speaker)
		else:
			var group := menu(Manuscript.group_for(ref))
			if group.get("prompt") is String:
				updated.line = Takashi.name_text(group.prompt).left(180)
	return updated

static func history_line(ref: Dictionary, saved: Dictionary, speaker_only := false) -> Dictionary:
	var record := Manuscript.lookup(ref)
	if record.is_empty() or not Manuscript.saved_matches(ref, saved, record):
		return {}
	if speaker_only:
		return {"speaker": record.speaker}
	return {"speaker": record.speaker,
		"text": visible_text(ref.source, record.text, record.speaker, ref.source + ":" + ref.scene, ref.step)}

static func previous_choice_line(ref: Dictionary, preceding: Dictionary) -> Dictionary:
	# A previous-edition choice can store only a rendered string with no ID.
	# Require an unambiguous line in its own scene, or use the actual prompt.
	var options := menu(Manuscript.group_for(ref))
	if options.get("prompt") is String and not options.prompt.is_empty():
		return {"speaker": "", "text": Takashi.name_text(options.prompt)}
	if not preceding.get("text") is String or not preceding.get("speaker") is String:
		return {}
	var hit := {}
	for step: String in Manuscript._steps(ref.source, ref.scene):
		var record := Manuscript.line(ref.source, ref.scene, step)
		if record.is_empty() or record.text.is_empty():
			continue
		var node_id: String = ref.source + ":" + ref.scene
		var prior: String = _original_projection(ref.source, record.text, record.speaker, node_id, step).get("text", record.text)
		var shown := Takashi.body(prior, node_id, step)
		var previous: String = preceding.text
		if not (preceding.speaker == record.speaker and previous in [shown, prior]) and not (
			Manuscript.legacy_matches(record, previous, preceding.speaker)
			or Manuscript.legacy_matches(record, ("“" + previous.substr(1, previous.length() - 2) + "”") if previous.begins_with("「") and previous.ends_with("」") else previous, preceding.speaker)):
			continue
		var candidate := {"speaker": record.speaker, "text": shown}
		if not hit.is_empty() and hit != candidate:
			return {}
		hit = candidate
	return hit

static func project(source: String, text: String, speaker := "", node_id := "", step := "") -> Dictionary:
	var projected := _original_projection(source, text, speaker, node_id, step)
	var body: String = projected.get("text", text)
	var shown := Takashi.body(body, node_id, step)
	if shown != body:
		projected["text"] = shown
	return projected

static func _original_projection(source: String, text: String, speaker: String, node_id: String, step: String) -> Dictionary:
	var projected := _font_projection(source, text)
	if node_id == "OTR:s03c_01d2.tob" and step == "site-line-3753" and source == "OTR":
		projected["font_delta"] = 8
	var body: String = projected.get("text", text)
	var anonymous := false
	if (speaker.is_empty() or speaker == SpeakerDisplay.ANONYMOUS_SPACE) \
			and not step.is_empty() and node_id.begins_with(source + ":"):
		var row := Manuscript.line(source, node_id.substr(source.length() + 1), step)
		anonymous = row.get("text") == text and row.get("anonymous", false) == true
	var formatted := dialogue_quotes(body, speaker, anonymous)
	if formatted != body:
		projected["text"] = formatted
	return projected


static func _font_projection(source: String, text: String) -> Dictionary:
	if source not in ["OT", "Prelude", "OTR", "OTV"]:
		return {}
	var start := 0
	if source == "OT" and text.begins_with("“<8>\\“"):
		# Two OT translations place the original prefix after an opening quote.
		start = 1
	elif not text.begins_with("<"):
		return {}
	var end := text.find(">", start + 1)
	if end < start + 2 or end > start + 3:
		return {}
	var size_word := text.substr(start + 1, end - start - 1)
	if size_word not in SIZE_WORDS:
		return {}
	var payload := text.substr(end + 1)
	if payload.begins_with("\\"):
		payload = payload.substr(1)
		if payload.begins_with("\\"):
			payload = payload.substr(1)
	elif size_word not in BARE_SIZE_WORDS or payload.substr(0, 1) not in ["“", "「"]:
		return {}
	if payload.is_empty() or payload.substr(0, 1) in ["\\", "<"] or payload.begins_with("“<8>\\“"):
		return {}
	return {"text": text.left(start) + payload, "font_delta": int(size_word)}


static func visible_text(source: String, text: String, speaker := "", node_id := "", step := "") -> String:
	return project(source, text, speaker, node_id, step).get("text", text)


static func dialogue_quotes(text: String, speaker: String, anonymous := false) -> String:
	var name := speaker.replace("　", "").strip_edges()
	if (name.is_empty() and not anonymous) or name == "旁白":
		return text
	var start := text.find("“")
	var end := text.rfind("”")
	if start == -1 or end <= start or not text.left(start).replace("　", "").strip_edges().is_empty() \
			or not text.substr(end + 1).replace("　", "").strip_edges().is_empty():
		return text
	# Accept a single enclosing pair. Preserve nested citations and every newline.
	var depth := 0
	for index in range(start, end):
		var mark := text[index]
		if mark == "“":
			depth += 1
		elif mark == "”":
			depth -= 1
			if depth <= 0:
				return text
	if depth != 1:
		return text
	return text.left(start) + "「" + text.substr(start + 1, end - start - 1) + "」" + text.substr(end + 1)
