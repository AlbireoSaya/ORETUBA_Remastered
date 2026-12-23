extends RefCounted
## Initial unlock qualifications for the isolated full-clear profile.

const Progress := preload("res://formal/flow_product_progress.gd")
const Prelude := preload("res://formal/prelude_completion_profile.gd")
const OTReplay := preload("res://formal/ot_gallery_replay_table.gd")
const OTAAdditional := preload("res://formal/flow_ota_additional_entry.gd")
const OTAGallery := preload("res://formal/ota_gallery_rows.gd")

# The OTR completion words admitted by controls_ot.gd's persistent_state.
const OTR_COMPLETION := ["1", "2", "3", "4", "5", "6", "7", "8", "9", "582", "294",
	"608", "609", "712", "713", "10:5"]
# Source CGFlag words in presentation-otv-cg-program-v1.json.
const OTV_CG := [39, 40, 89, 90, 91, 179, 180, 181, 238, 239, 240, 241, 242, 243, 244,
	245, 246, 247, 248, 249, 250, 251, 252, 253, 254, 284, 285, 306, 330, 331, 332, 333]


static func apply_to(profile: Dictionary) -> Dictionary:
	var result := profile.duplicate(true)
	var returns := _bank(result, Progress.BANK)
	for route: String in Progress.ROUTES:
		returns[route] = true

	var ot := _bank(result, "ot_flags")
	for route: String in Progress.PROOF_FLAGS:
		for key: String in Progress.PROOF_FLAGS[route]:
			ot[key] = 1
	# These are the contiguous Gallery words in the verified OT CG declarations.
	for flag in range(13, 368):
		ot[str(flag)] = 1
	for row: Dictionary in OTReplay.TABLE:
		ot[str(row.G_flag)] = 1

	var otr := _bank(result, "otr_flags")
	for key: String in OTR_COMPLETION:
		otr[key] = 1

	var ota := _bank(result, "side_ota")
	# G0–G2 are the first three title completions. G3 is also promoted to 2
	# by the original fourth title selection.
	ota.merge({"0": 1, "1": 1, "2": 1, "3": 2, "movie_v25": 1}, true)
	for key: String in OTAAdditional.PERSISTENT_COMPLETION_WORDS:
		ota[key] = OTAAdditional.word(ota, key) | 1
	for row: Dictionary in OTAGallery.ENTRIES.values():
		ota[str(row.flag)] = OTAAdditional.word(ota, str(row.flag)) | 1

	var otv := _bank(result, "otv_cg_flags")
	for flag: int in OTV_CG:
		otv[str(flag)] = 1
	result["otv_misaki_clear"] = true
	result["otv_misaki_movie_viewed"] = true
	result["np_asuka_clear"] = true
	result["np_asuka_flag1921"] = 1
	result[Prelude.BANK] = Prelude.merge_bank(Prelude.TERMINAL, _bank(result, Prelude.BANK))
	return result


static func _bank(profile: Dictionary, key: String) -> Dictionary:
	var saved: Variant = profile.get(key)
	if saved is Dictionary:
		return saved
	var bank := {}
	profile[key] = bank
	return bank
