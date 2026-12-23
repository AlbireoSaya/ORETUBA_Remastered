extends RefCounted
## Fixed release template for three optional OT programs and the inherited tail.
## The caller must first pass StageInputs.matches(root) and OptionalInputs.matches(root)
## in this same admission worker. A miss leaves normal configure as the fallback.
const Snapshot = preload("res://formal/presentation_snapshot.gd")
const Inputs = preload("res://formal/presentation_optional_inputs.gd")
const FORMAT := "wingless-optional-owner-template/1"
const PATH := "res://formal/optional_owner_template_data.json"
const FILE_SHA256 := "a3c4aafc163880c9a5d1e5c605406ddbefbe5091888786d88499db3edf96b28f"
const FILE_SIZE := 461522
const DECODED_SIZE := 478960
const SHA_FIELDS := ["_opening_plan_sha", "_opening_program_sha", "_inherited_plan_sha", "_inherited_program_sha", "_whole_upgrade_plan_sha", "_whole_upgrade_program_sha"]
const PROGRAMS := ["opening", "inherited", "whole"]

static func _pure(value: Variant, depth: int = 0) -> bool:
	if depth > 64:
		return false
	match typeof(value):
		TYPE_NIL, TYPE_BOOL, TYPE_INT, TYPE_FLOAT, TYPE_STRING, TYPE_PACKED_BYTE_ARRAY:
			return true
		TYPE_ARRAY:
			for item: Variant in value:
				if not _pure(item, depth + 1):
					return false
			return true
		TYPE_DICTIONARY:
			for key: Variant in value:
				if not key is String or not _pure(value[key], depth + 1):
					return false
			return true
		_:
			return false

static func _template() -> Dictionary:
	var decoded: Dictionary = Snapshot.read_dictionary(PATH, FILE_SHA256, FILE_SIZE, DECODED_SIZE)
	if not decoded is Dictionary or not _pure(decoded) or decoded.get("schema") != FORMAT:
		return {}
	if not decoded.get("programs") is Dictionary or decoded.programs.size() != PROGRAMS.size() or not decoded.get("tail") is Dictionary or decoded.tail.is_empty() or not decoded.get("shas") is Dictionary or decoded.shas.size() != SHA_FIELDS.size():
		return {}
	for name: String in PROGRAMS:
		var program: Variant = decoded.programs.get(name)
		if not program is Dictionary or program.is_empty():
			return {}
		for scene: Variant in program:
			var packed: Variant = program[scene]
			if not scene is String or not packed is Dictionary or packed.size() != 2 or not packed.get("packed") is PackedByteArray or packed["packed"].is_empty() or not packed.get("size") is int or packed["size"] <= 0 or packed["size"] > 5000000:
				return {}
	for field: String in SHA_FIELDS:
		var sha: Variant = decoded.shas.get(field)
		if not sha is String or sha.length() != 64:
			return {}
	return decoded

static func _install_program(program: RefCounted, root: String, scenes: Dictionary) -> void:
	scenes.make_read_only()
	program.last_error = ""
	program._entry._root = root
	program._scenes = scenes
	program._scenes_packed = true
	program._scene_catalog = null
	program._decoded_scenes = {}
	program._share_inputs = {}
	program._media = {}

## Only call on a fresh private Data instance after both current witnesses pass.
## The caller has already configured Gallery and the three OTR previews once.
## A false result makes the caller continue its original optional configure.
static func restore(data: RefCounted, root: String) -> bool:
	if data == null or not Inputs.supports_root(root) or data.status().cancelled:
		return false
	var payload := _template()
	if payload.is_empty():
		return false
	_install_program(data._opening_program, root, payload.programs.opening)
	_install_program(data._inherited_program, root, payload.programs.inherited)
	_install_program(data._whole_upgrade_program, root, payload.programs.whole)
	data._inherited_tail.rows = payload.tail
	for field: String in SHA_FIELDS:
		data.set(field, payload.shas[field])
	return true
