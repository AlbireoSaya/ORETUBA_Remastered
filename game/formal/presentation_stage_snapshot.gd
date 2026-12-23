extends RefCounted
## Pure data approved by the original seven configure owners on fixed Linux #91.
## Caller must run MainOpeningStageWitness.matches(root) in the same admission
## attempt. On a miss, call the original configure_stages.
## No Object/Resource is deserialized; only fields of freshly constructed
## PreparedData owners are assigned after the complete payload is checked.
const Decoder := preload("res://formal/presentation_snapshot.gd")
const Inputs := preload("res://formal/presentation_optional_inputs.gd")
const FILE := "res://formal/presentation_stage_snapshot.json"
const FILE_SHA256 := "d1125dac6529cfd0f6a8be19a6e79b2ebf07202a29e0303ad8f0683720361135"
const FILE_BYTES := 259238
const DECODED_BYTES := 3045032
const FIELD_COUNTS := {
	"audio":680, "caps":7, "entry":7, "entry_docs":11, "carry":7,
	"span":14, "span_caps":14, "otr_span":97, "cg":12,
	"cg_writes":32, "cg_caps":12, "cg_prior":12,
}
const OWNER_TYPES := {
	"_otr_audio_bridge":"res://formal/otr_audio_bridge.gd",
	"_ot_stage_capabilities":"res://formal/ot_stage_capabilities.gd",
	"_ot_stage_entry":"res://formal/ot_stage_entry.gd",
	"_ot_stage_carry":"res://formal/ot_stage_carry.gd",
	"_ot_stage_span":"res://formal/ot_stage_span.gd",
	"_otr_stage_span":"res://formal/otr_stage_span.gd",
	"_ot_stage_cg_span":"res://formal/ot_stage_cg_span.gd",
}

static func restore(data: RefCounted, root: String) -> bool:
	if not Inputs.supports_root(root) or not _fresh(data):
		return false
	var payload: Dictionary = Decoder.read_dictionary(FILE, FILE_SHA256, FILE_BYTES, DECODED_BYTES)
	if not _valid_payload(payload):
		return false
	var owners: Dictionary = payload.owners
	# The new instances retain their runtime defaults: audio epoch/track/lanes,
	# decoded streams, receipts, CG pending transaction, errors and validators.
	data._otr_audio_bridge.runtime.program.rows = owners.audio
	data._ot_stage_capabilities._root = root
	data._ot_stage_capabilities._scenes = owners.caps
	data._ot_stage_entry._root = root
	data._ot_stage_entry._scenes = owners.entry
	data._ot_stage_entry._docs = owners.entry_docs
	data._ot_stage_carry._edges = owners.carry
	data._ot_stage_carry._reader._root = root
	data._ot_stage_span._scenes = owners.span
	data._ot_stage_span._entry._root = root
	data._ot_stage_span._caps._root = root
	data._ot_stage_span._caps._scenes = owners.span_caps
	data._otr_stage_span.rows = owners.otr_span
	data._ot_stage_cg_span._scenes = owners.cg
	data._ot_stage_cg_span._writes = owners.cg_writes
	data._ot_stage_cg_span._entry._root = root
	data._ot_stage_cg_span._caps._root = root
	data._ot_stage_cg_span._caps._scenes = owners.cg_caps
	data._ot_stage_cg_span._entry._docs = owners.cg_prior
	return true


static func _fresh(data: RefCounted) -> bool:
	if data == null or not _script_is(data, "res://formal/presentation_prepared_data.gd"):
		return false
	for field: String in OWNER_TYPES:
		if not _script_is(data.get(field), OWNER_TYPES[field]):
			return false
	return (data._otr_audio_bridge.runtime.program.rows.is_empty()
		and data._otr_audio_bridge.runtime.epoch.is_empty()
		and data._otr_audio_bridge.runtime.track == -1
		and data._otr_audio_bridge.runtime.lanes.is_empty()
		and data._otr_audio_bridge.runtime.retained_buffers.is_empty()
		and data._ot_stage_capabilities._scenes.is_empty()
		and data._ot_stage_entry._scenes.is_empty()
		and data._ot_stage_carry._edges.is_empty()
		and data._ot_stage_span._scenes.is_empty()
		and data._otr_stage_span.rows.is_empty()
		and data._ot_stage_cg_span._scenes.is_empty()
		and data._ot_stage_cg_span._pending.is_empty())


static func _script_is(value: Variant, path: String) -> bool:
	if not value is Object or not is_instance_valid(value):
		return false
	var script: Variant = value.get_script()
	return script is Script and script.resource_path == path


static func _valid_payload(payload: Variant) -> bool:
	if not payload is Dictionary or payload.size() != 2 or payload.get("schema") != "presentation-stage-runtime-data/1":
		return false
	var owners: Variant = payload.get("owners")
	if not owners is Dictionary or owners.size() != FIELD_COUNTS.size():
		return false
	for field: String in FIELD_COUNTS:
		var value: Variant = owners.get(field)
		if field == "carry":
			if not value is Array or value.size() != FIELD_COUNTS[field]: return false
		elif not value is Dictionary or value.size() != FIELD_COUNTS[field]:
			return false
	var cg: Dictionary = owners.cg
	var prior: Dictionary = owners.cg_prior
	for scene: String in prior:
		if not cg.has(scene) or not prior[scene] is Dictionary:
			return false
	return true
