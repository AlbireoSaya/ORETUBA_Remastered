extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const FastIntegrity := preload("res://fast/integrity.gd")
## The generated header indexes independently compressed, verified scene inputs.
## Keep the verified bytes alive so later scene reads use the same snapshot.
const FILE := "session-cue-catalog-r01.bin"
const FORMAT := "wingless-session-cue-catalog/1"
const SHA256 := "a9d44b362487f3ae3152de4bcff57e824d2b7924ac93945c8246c8ba510ac482"
const BYTE_COUNT := 4562132
# SHA-256 of newline-joined remap and compressed script digests, in VALIDATORS order.
const EXPORTED_VALIDATORS_SHA256 := "4bb69fdb1c3240f8889a7e3d4b9ed0fb9fec8763e2ff5adcf5b9835559b8b896"
const VALIDATORS := ["res://formal/session_cues.gd", "res://formal/session_cue_packs.gd",
	"res://formal/ot_whole_owner_plan.gd"]

# One raw-script Windows variant of the catalog, revalidated against
# configure(use_catalog=false) for all 419 scenes and all three plans.
# The extra script inputs close the current SessionCues preload graph.
const A1_RAW_SHA256 := "4d9cd4f7f28855ad5f4e044c5915350a1b849ba859129969cbf965e44e336f6b"
const A1_EXTRA := [
	"res://formal/ot_ui_entry_pin.gd",
	"res://formal/side_ota_chapter_program.gd",
	"res://formal/side_ota_route13_choice.gd",
	"res://formal/ota_author_addendum.gd",
	"res://formal/ota_compiled_program.gd",
	"res://formal/ota_body_format.gd",
	"res://formal/ota_state_source_admission.gd",
	"res://formal/ota_state_ops.gd",
	"res://fast/archive.gd",
	"res://fast/data.gd",
	"res://fast/extra.gd",
	"res://fast/integrity.gd",
	"res://fast/ledger.gd",
	"res://fast/pins.gd",
	"res://fast/seal.gd",
	"res://fast/sound.gd",
	"res://fast/sound_identity.gd",
]

var scenes: Dictionary
var _bytes: PackedByteArray
var _payload_at: int
var _input_root: String
var _verified_inputs: Dictionary


func open(root: String, manifest: Dictionary, active_ota: bool, plans: Array) -> bool:
	_verified_inputs = {}
	var source := FileAccess.open(root.path_join(FILE), FileAccess.READ)
	if source == null or source.get_length() != BYTE_COUNT:
		return false
	var wire := source.get_buffer(BYTE_COUNT)
	if wire.size() < 4 or wire.size() != BYTE_COUNT or digest(wire) != SHA256:
		return false
	var header_end := 4 + wire.decode_u32(0)
	if header_end > wire.size():
		return false
	var header: Dictionary = bytes_to_var(wire.slice(4, header_end))
	if header.get("format") != FORMAT or header.active_ota != active_ota or header.manifest != digest(var_to_bytes(manifest)):
		return false
	if not _validators_match(header.validators) or not _inputs_match(root, header.inputs):
		return false

	# Publish only after every input and the catalog itself pass validation.
	for index: int in plans.size():
		var plan = plans[index]
		var compiled: Dictionary = header.plans[index]
		plan._packed = true
		plan.last_error = ""
		plan.plan_sha = compiled.plan_sha
		plan.program_sha = compiled.program_sha
		plan.rows = compiled.rows
		plan.patches = compiled.patches
	scenes = header.scenes
	_payload_at = header_end
	_bytes = wire
	_input_root = root
	_verified_inputs = header.inputs
	return true


# Reuse only checks completed in this admission of the same data root.
func verified_input(root: String, leaf: String) -> String:
	return _verified_inputs.get(leaf, "") if root == _input_root else ""


static func _validators_match(expected: Dictionary) -> bool:
	var source := {}
	for path: String in VALIDATORS:
		var sha := FastArchive.get_sha256(path)
		if sha.is_empty():
			source.clear()
			break
		source[path] = sha
	if not source.is_empty():
		if source == expected:
			return true
		if OS.get_name() != "Windows" or not OS.has_feature("template_release") or not FastArchive.file_exists("res://project.binary"):
			return false
		# Exact validator set from the pinned R01 input catalog.
		var original := {"res://formal/session_cues.gd":"e6cc56d713c15a4b3150a0b64993ab0f3d59591c0acf715a4b8ce22c2d4e1be0","res://formal/session_cue_packs.gd":"685e963bfdf8344f48985392cf4ffc2aa1e90a4129a1490cdb74fd26e9ba1a8c","res://formal/ot_whole_owner_plan.gd":"4b011b47a9ecbcb02fc5a362e4672d41ead70da6004dad2573e946cbde84f9a5"}
		if expected != original:
			return false
		var chain := PackedStringArray()
		for path: String in VALIDATORS + A1_EXTRA:
			if FastArchive.file_exists(path + ".remap") or FastArchive.file_exists(path + "c"):
				return false
			var sha: String = source[path] if source.has(path) else FastArchive.get_sha256(path)
			var script := ResourceLoader.load(path, "GDScript") as GDScript
			if script == null or sha.is_empty() or script.source_code.sha256_text() != sha:
				return false
			chain.append(sha)
		return digest("\n".join(chain).to_utf8_buffer()) == A1_RAW_SHA256

	var compiled := PackedStringArray()
	for path: String in VALIDATORS:
		if FastArchive.file_exists(path):
			return false
		var remap := FastArchive.get_sha256(path + ".remap")
		var tokens := FastArchive.get_sha256(path + "c")
		if remap.is_empty() or tokens.is_empty():
			return false
		compiled.append(remap)
		compiled.append(tokens)
	return digest("\n".join(compiled).to_utf8_buffer()) == EXPORTED_VALIDATORS_SHA256


# Each worker opens its own file. Every result slot is assigned once and the
# caller waits for all workers before publishing any part of the catalog.
static func _inputs_match(root: String, expected: Dictionary) -> bool:
	var leaves := expected.keys()
	var matches: Array[bool] = []
	matches.resize(leaves.size())
	var verify := func(index: int) -> void:
		var leaf: String = leaves[index]
		matches[index] = fingerprint(root.path_join(leaf)) == expected[leaf]
	var workers := _input_workers()
	var task := -1
	if workers > 1:
		task = WorkerThreadPool.add_group_task(verify, leaves.size(), workers, true, "Session cue input checks")
	if task >= 0:
		WorkerThreadPool.wait_for_group_task_completion(task)
	else:
		for index: int in leaves.size():
			verify.call(index)
	return not matches.has(false)


static func _input_workers() -> int:
	# A pool task must not wait for a nested group in its own pool.
	if OS.has_feature("nothreads") or WorkerThreadPool.get_caller_task_id() != -1 or WorkerThreadPool.get_caller_group_id() != -1:
		return 0
	var workers := mini(3, OS.get_processor_count())
	var limit := int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
	return mini(workers, limit) if limit >= 0 else workers


func scene_inputs(key: String) -> Array:
	if not scenes.has(key):
		return []
	var span: PackedInt32Array = scenes[key]
	var start := _payload_at + span[0]
	var raw := _bytes.slice(start, start + span[1]).decompress(span[2], FileAccess.COMPRESSION_ZSTD)
	return bytes_to_var(raw)


static func fingerprint(path: String) -> String:
	return FastArchive.get_sha256(path) if FastArchive.file_exists(path) else ""


static func digest(bytes: PackedByteArray) -> String:
	if bytes.size()>=512:return FastIntegrity.digest(bytes)
	var sha := HashingContext.new()
	sha.start(HashingContext.HASH_SHA256)
	if not bytes.is_empty():
		sha.update(bytes)
	return sha.finish().hex_encode()
