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

const StageInputs := preload("res://formal/main_opening_stage_witness.gd")
const SOURCE_CODE_SHA256 := "cb4103c1d9be83f7a7c70b53855bdf5eb8a891139206ec2079e67315cbca1a84"
const EDITOR_CODE_SHA256 := "698eaefb45307ef1583f49a021d697e5a8fd885b0efef8c5137f582d7e9f05b6"
const EXPORTED_CODE_SHA256 := "676ab28ae8c2e2d0b5dada2a603aa0685378438295a78a37687986cac3e97fcb"
const INPUTS_SHA256 := "dbeaa6b3cf3325f617b93da21ce0be1ead3ac22e68d1056bed26b39244388fff"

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
	"res://formal/hd_frame.gd",
	"res://formal/hd_framing.gd",
	"res://formal/hd_sampling.gd",
]
const CODE_RESOURCES := [
	"res://formal/otr_effect_approx.gdshader",
	"res://fast/art.idx",
	"res://fast/voices.idx",
	"res://fast/waves.idx",
	"res://fast/documents.idx",
	"res://fast/archive.idx",
	"res://formal/otr_06a_haze_preview.gdshader",
	"res://formal/ui/h12_sides.gdshader",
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
	return (StageInputs.supports_install(root) and _code_matches(OS.get_name() == "Windows")
		and _input_digest(root) == INPUTS_SHA256)


## Restore callers must already have passed the content witnesses for this root.
static func supports_root(root: String) -> bool:
	return StageInputs._is_native_absolute(root, OS.get_name() == "Windows") and root == root.simplify_path()


static func _code_matches(windows: bool) -> bool:
	return StageInputs.scripts_match(windows, CODE_SCRIPTS, CODE_RESOURCES,
		SOURCE_CODE_SHA256, EXPORTED_CODE_SHA256, EDITOR_CODE_SHA256)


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
