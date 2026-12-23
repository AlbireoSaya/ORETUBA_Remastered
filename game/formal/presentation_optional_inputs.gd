extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const NativeSHA = preload("res://formal/presentation_native_sha256.gd")
## Content witness for the optional configure owners on A1 Windows (see perf/qualify.gd).
## The caller MUST first pass MainOpeningStageWitness.matches(root); its
## validator code and 57 shared data inputs are intentionally excluded here.
## Each owner still uses its original configure when this witness misses.
## Inventory: gallery, three OTR previews, opening/inherited/whole programs,
## and InheritedTail. The default visual program appears only as a tail pin.
## The baseline default visual configure is deferred and not certified here.

const ENGINE_HASH := "ed1daf0bf001b61586d9930840f2f1394092c079"
const SOURCE_CODE_SHA256 := "9c6bf0c2e83b3da55979ec54db06f7583f07d037bfd4e7aec2d145c38da1e968"
const EXPORTED_CODE_SHA256 := "a6f690abf9d5b663404fd8043f1ab33a41da57e295c01ebb8588c8cbd03ef6d2"
const INPUTS_SHA256 := "dbeaa6b3cf3325f617b93da21ce0be1ead3ac22e68d1056bed26b39244388fff"
const DATA_ROOT_ARGUMENT := "--formal-data-root="
const DATA_DIRECTORY := "formal_data"

const CODE_SCRIPTS := [
	"res://fast/actions.gd",
	"res://fast/archive.gd",
	"res://fast/art.gd",
	"res://fast/data.gd",
	"res://fast/extra.gd",
	"res://fast/filters.gd",
	"res://fast/integrity.gd",
	"res://fast/ledger.gd",
	"res://fast/literals.gd",
	"res://fast/pins.gd",
	"res://fast/pressure.gd",
	"res://fast/scale.gd",
	"res://fast/seal.gd",
	"res://fast/sound.gd",
	"res://fast/sound_identity.gd",
	"res://formal/ot_opening_background_decode.gd",
	"res://formal/ot_picture_calls.gd",
	"res://formal/ot_stage_capabilities.gd",
	"res://formal/ot_stage_entry.gd",
	"res://formal/ota_ban_native_policy.gd",
	"res://formal/otr_06a_haze_rows.gd",
	"res://formal/otr_audio_reference_context.gd",
	"res://formal/otr_aya_snow_retail.gd",
	"res://formal/otr_aya_snow_retail_data.gd",
	"res://formal/otr_effect_clock.gd",
	"res://formal/otr_effect_preview.gd",
	"res://formal/otr_effect_recipe.gd",
	"res://formal/otr_stage_renderer.gd",
	"res://formal/pc_native_portrait_texture.gd",
	"res://formal/presentation_native_sha256.gd",
	"res://formal/ot_approx_fixed_scene_index.gd",
	"res://formal/ot_approx_program.gd",
	"res://formal/ot_approx_scene_catalog.gd",
	"res://formal/ot_dynamic_background_selector.gd",
	"res://formal/ot_inherited_tail.gd",
	"res://formal/ot_named_camera_preview.gd",
	"res://formal/ot_portrait_effects.gd",
	"res://formal/ot_replay_prefix_plan.gd",
	"res://formal/ot_ui_entry_pin.gd",
	"res://formal/ot_whole_owner_plan.gd",
	"res://formal/ot_zz04_picture.gd",
	"res://formal/otr_06a_haze_preview.gd",
	"res://formal/otr_actor_target_preview.gd",
	"res://formal/otr_audio_admission.gd",
	"res://formal/otr_target_background_preview.gd",
	"res://formal/session_cue_catalog.gd",
	"res://formal/session_cue_packs.gd",
]
const CODE_RESOURCES := [
	"res://formal/otr_effect_approx.gdshader",
	"res://fast/art.idx",
	"res://fast/voices.idx",
	"res://fast/waves.idx",
	"res://fast/documents.idx",
	"res://fast/archive.idx",
	"res://formal/otr_06a_haze_preview.gdshader",
]
const INPUTS := [
	"otr-donors/s03c_06b.tob",
	"otr-donors/s03c_09a.tob",
	"otr-donors/s03c_12b.tob",
	"otr-donors/s03c_20a.tob",
	"presentation-ot-inherited-owner-program-v1.json",
	"presentation-ot-inherited-owner-tail-seals-v1.json",
	"presentation-ot-inherited-owner-upgrades-v1.json",
	"presentation-ot-opening-owner-program-v1.json",
	"presentation-ot-opening-owner-upgrades-v1.json",
	"presentation-ot-source-visual-program-v1.json",
	"presentation-ot-whole-owner-program-v1.json",
	"presentation-ot-whole-owner-upgrades-v1.json",
	"presentation-otr-06a-haze-preview-v1.json",
	"presentation-otr-actor-target-preview-v1.json",
	"presentation-otr-target-background-preview-v1.json",
	"replay-prefix-plan.candidate.json",
	"执行稿/r07/scenes/OT-009fb165e4a608214a8a.json",
	"执行稿/r07/scenes/OT-7fc7a7352e26eaa79483.json",
	"执行稿/r07/scenes/OT-b8b62fbba50d0379cf6d.json",
]

static func matches(root: String) -> bool:
	var platform := OS.get_name()
	var windows := platform == "Windows"
	if not supports_root(root):
		return false
	var version := Engine.get_version_info()
	if ((platform != "Linux" and not (windows and OS.has_feature("template_release")))
			or Engine.get_architecture_name() != "x86_64"
			or version.get("string") != "4.7.2-stable (official)" or version.get("hash") != ENGINE_HASH):
		return false
	var override_seen := false
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with(DATA_ROOT_ARGUMENT):
			var override := argument.trim_prefix(DATA_ROOT_ARGUMENT)
			if override_seen or not _native_absolute(override, windows) or override.simplify_path() != root:
				return false
			override_seen = true
	if windows and not override_seen:
		var installed := OS.get_executable_path().get_base_dir().path_join(DATA_DIRECTORY).simplify_path()
		if installed != root:
			return false
	return _code_matches(windows) and _input_digest(root) == INPUTS_SHA256


## Restore callers must already have passed the content witnesses for this root.
static func supports_root(root: String) -> bool:
	return _native_absolute(root, OS.get_name() == "Windows") and root == root.simplify_path()


static func _native_absolute(path: String, windows: bool) -> bool:
	if not windows:
		return path.begins_with("/")
	var normalized := path.replace("\\", "/")
	if normalized.substr(1, 2) != ":/":
		return false
	var drive := normalized.to_upper().unicode_at(0)
	return drive >= 65 and drive <= 90


static func _code_matches(windows: bool) -> bool:
	var exported := FileAccess.file_exists("res://project.binary")
	if windows and not exported:
		return false
	if not exported and (OS.has_feature("template") or not FileAccess.file_exists("res://project.godot")):
		return false
	var compiled := exported and not windows
	var digests := PackedStringArray()
	for path: String in CODE_SCRIPTS:
		if compiled:
			if FileAccess.file_exists(path):
				return false
			var remap := FileAccess.get_sha256(path + ".remap")
			var tokens := FileAccess.get_sha256(path + "c")
			if remap.is_empty() or tokens.is_empty():
				return false
			digests.append(remap)
			digests.append(tokens)
		else:
			if windows and (FileAccess.file_exists(path + ".remap") or FileAccess.file_exists(path + "c")):
				return false
			var script := ResourceLoader.load(path, "GDScript") as GDScript
			var digest := FileAccess.get_sha256(path)
			if script == null or digest.is_empty() or script.source_code.sha256_text() != digest:
				return false
			digests.append(digest)
	for path: String in CODE_RESOURCES:
		if windows and FileAccess.file_exists(path + ".remap"):
			return false
		var digest := FileAccess.get_sha256(path)
		if digest.is_empty():
			return false
		digests.append(digest)
	var expected := EXPORTED_CODE_SHA256 if compiled else SOURCE_CODE_SHA256
	return "\n".join(digests).sha256_text() == expected

static func _input_digest(root: String) -> String:
	var entries := PackedStringArray()
	var paths := PackedStringArray()
	for leaf: String in INPUTS:
		paths.append(root.path_join(leaf))
	var native := NativeSHA.files(paths)
	for leaf: String in INPUTS:
		var path := root.path_join(leaf)
		if not FastArchive.file_exists(path):
			return ""
		var digest: String = native.get(path, "")
		if digest.is_empty():
			digest = FastArchive.get_sha256(path)
		if digest.is_empty():
			return ""
		entries.append(digest + "  " + leaf)
	return "\n".join(entries).sha256_text()
