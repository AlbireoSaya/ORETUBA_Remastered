extends RefCounted
## The Staff background choice is visual only. Godot supplies the draw.
const Routes := preload("res://formal/prelude_chapter_routes.gd")
const STAFF := "staff.sob"
const STAFF_SHA := "8ec36da7dc95796090582331e999b8e87e5e8b2184c767b9ebcb29e062146dda"
const PC := 2136
const PROOF := {"native":75,"library_pc":43944,"switch_pc":44544,"limit":8}
const TAG := "godot_original_H75_visual_domain"


static func project(context: Dictionary, row: Dictionary, library: PackedByteArray, frame_id: String) -> Dictionary:
	if context.get("scene") != STAFF or context.get("pc") != PC or context.get("source_sha256") != STAFF_SHA \
			or row.get("scene") != STAFF or row.get("pc") != PC or row.get("raw_sha256") != context.get("raw_sha256") \
			or row.get("method") != "bg_prepare" or frame_id.is_empty():
		return {}
	var args: Dictionary = row.get("args", {})
	if args.get("source_selector") != "H75_8" or args.get("source_selection_visual_only") != true \
			or args.get("source_random_choices", []).size() != 8:
		return {}
	for index: int in range(8):
		if args.source_random_choices[index] != "Prelude:PIC.LPK/bg06b_%d.elg" % index:
			return {}
	if Routes.code_sha(library,43936,43944) != "c0cdbb6e45249a718e7e605f801cf43f673a22fcf0347034da71f6be2e4f4d5e" \
			or Routes.code_sha(library,43944,43960) != "db2391bc1849ace01f78b5958f279e1e62873762265d2f61f9d548d547e91fbe" \
			or Routes.code_sha(library,44544,44588) != "62e60510d820b5c690b16aa2bd092f8b4369c28c1a6cb15505882ad1535d7acc":
		return {}
	var pick := Crypto.new().generate_random_bytes(1)
	if pick.size() != 1:
		return {}
	return {"source":"Prelude","scene":STAFF,"source_sha256":STAFF_SHA,"pc":PC,
		"raw_sha256":context.raw_sha256,"epoch":context.epoch,"visit_id":context.visit_id,
		"operation_id":context.operation_id,"frame_id":frame_id,"basis":TAG,"index":int(pick[0]) % 8}


static func matches(pick: Dictionary, context: Dictionary, proof: Dictionary = PROOF) -> bool:
	for key: String in PROOF:
		if proof.get(key) != PROOF[key]:
			return false
	if pick.get("basis") != TAG or pick.get("source") != "Prelude" \
			or pick.get("scene") != STAFF or pick.get("source_sha256") != STAFF_SHA or pick.get("pc") != PC \
			or not pick.get("frame_id") is String or pick.frame_id.is_empty() \
			or not pick.get("index") is int or pick.index not in range(8):
		return false
	for field: String in ["source","scene","source_sha256","pc","raw_sha256","epoch","visit_id","operation_id"]:
		if pick.get(field) == null or pick.get(field) != context.get(field):
			return false
	return true
