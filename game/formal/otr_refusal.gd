extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## OTR S03C_01D2. The historical r07 edge and its one native voice are
## preserved verbatim. Its first instruction now has a verified earlier cue.
const Pin := preload("res://formal/otr_refusal_pin.gd")
const Manuscript := preload("res://formal/manuscript.gd")
const SCENE := "s03c_01d2.tob"
const OLD_WAIT := "site-line-2140"
const TAIL := "OTR:s03c_01d2.tob@TOB:4121:canon-OT:s03c_01e.sob"
const DONOR_SHA := "4288593096d2fae9e3913436c4f50a8a79a691b71f120cc8af8546653aa2abd3"
const PLAN := "otr-refusal-r01.json"
const WRITES := {"d2:1423": "180", "d2:1932": "179", "d2:4069": "577"}

static func owns(ref: Dictionary) -> bool:
	return ref.get("scene") == SCENE and ref.get("source") == "OTR"

static func accepted(state: Dictionary, epoch: String) -> bool:
	var route: Dictionary = state.get("otr", {})
	var ticket: Dictionary = route.get("r_01d", {})
	return ticket.get("epoch") == epoch and ticket.get("accepted") == true and ticket.get("row") == 1 \
		and ticket.get("r_owner") == route.get("owner") and not str(route.get("owner", "")).is_empty() \
		and ticket.get("scene") == "s03c_01d.tob" and ticket.get("pc") == 15209 \
		and ticket.get("dispatch") == 15273 and route.get("flags", {}).get("752") == 1

static func project(scene: Dictionary, root: String) -> Dictionary:
	if not owns(scene) or scene.get("entry") != "native-2077" or scene.get("steps", []).size() != 3:
		return {}
	var base: Array = scene.steps
	if base[0].id != scene.entry or base[1].id != OLD_WAIT or base[2].id != TAIL \
			or base[2].origin.get("source_sha256") != DONOR_SHA:
		return {}
	var bytes := FastArchive.get_file_as_bytes(root.path_join(PLAN))
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	if hash.finish().hex_encode() != Pin.SHA:
		return {}
	var proof: Variant = JSON.parse_string(bytes.get_string_from_utf8())
	if not proof is Dictionary or proof.get("schema") != "wingless-otr-refusal/1" \
			or proof.get("source") != DONOR_SHA or proof.get("scene") != SCENE \
			or FastArchive.get_sha256(root.path_join("otr-donors/" + SCENE)) != DONOR_SHA:
		return {}
	for part: String in proof.files:
		if FastArchive.get_sha256(root.path_join(part)) != proof.files[part]:
			return {}
	var steps: Array = []
	for row: Dictionary in proof.plan:
		if row.has("sealed"):
			steps.append(base[0] if row.sealed == "native-2077" else base[1])
		else:
			steps.append(row)
	steps.append(base[2])
	var view := scene.duplicate(false)
	view.steps = steps
	view["otr_refusal_revision"] = Pin.SHA
	view["cue_leading"] = {"native-2077": steps.front().id}
	return view

# Recover the scene head from the verified plan. The old ticket already
# holds the refused choice and the predecessor's page, before either cross.
static func chapter_entry(row: Dictionary, scene: Dictionary) -> Dictionary:
	var mark: Dictionary = row.bookmark
	var saved: Dictionary = mark.runtime
	var ref: Dictionary = saved.reference
	var head: String = scene.get("cue_leading", {}).get(scene.get("entry", ""), "")
	if not owns(scene) or scene.get("otr_refusal_revision") != Pin.SHA or head.is_empty() \
			or not owns(ref) or ref.get("step") != OLD_WAIT or row.get("target") != ref \
			or saved.event.get("kind") != "line" or saved.resume.get("origin") != "step" \
			or not saved.native_cursor.is_empty() or not accepted(saved.state, saved.epoch):
		return {}
	var entry := mark.duplicate(true)
	entry.runtime.reference.step = head
	entry.runtime.entry_pending = true
	entry.runtime.event = {}
	entry.runtime.resume = {}
	# AI_5001 is armed later by native-2077. Keep the inherited BGM and SE.
	entry.presentation.sounds.erase("voice")
	entry.presentation.voice = ""
	entry.presentation.armed_voice = {}
	return row.merged({"bookmark": entry, "target": entry.runtime.reference.duplicate(),
			"entry_position": "runtime_head"}, true)

static func read(scene: Dictionary, step: Dictionary, row: Dictionary) -> Dictionary:
	var pin: Dictionary = step.get("otr_refusal", {})
	if not owns(scene) or scene.get("otr_refusal_revision") != Pin.SHA or pin.is_empty() \
			or step.get("id") != "site-line-%d" % int(pin.pc) or row.get("seq") != pin.seq \
			or row.get("site") != pin.site or row.get("id") != "otr/s03c_01d2#%d" % int(pin.seq) \
			or step.get("voice_request", "") != pin.voice \
			or row.get("legacy_sha256") != "" or row.get("legacy_speaker_sha256") != "":
		return {}
	var result := {}
	for key: String in ["voice", "voice_request", "otr_refusal_font"]:
		if step.has(key):
			result[key] = step[key]
	Manuscript.apply_line(result, row)
	return result
