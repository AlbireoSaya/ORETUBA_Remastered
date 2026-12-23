extends RefCounted

const Pictures := preload("res://formal/ot_picture_calls.gd")
const LEGACY := "res://media/70/70c1dcd94e0f179f2b1af933fe83134a3d31145df67a0cd95bcde3dc0e6ad149.jpg"
const SPARE := "res://media/73/73319793d750606d2cf8f216558884e7556cf49de61d0850016ef3c708de660a.png"
const RASTER := [2560,1440]
const CHECKED_SCENES := ["s01_17a.sob","s04_27a.sob"]


static func targets(stage: Dictionary, reference: Dictionary) -> bool:
	return reference.get("source") == "OT" and reference.get("scene") in CHECKED_SCENES \
		and reference.get("step") == "line-10" \
		and stage.get("background",{}).get("asset",{}).get("files",{}).get("main") == LEGACY


static func prepare(catalog, stage: Dictionary, reference: Dictionary) -> Dictionary:
	if catalog.picture_library_status() != "active" or not targets(stage,reference):
		return {"stage":stage}
	var front: Dictionary = stage.background
	var asset: Dictionary = front.asset
	var layout: Dictionary = front.get("args",{})
	var chapter: Dictionary = stage.get("chapter01",{})
	var spare: Dictionary = chapter.get("pending",{}).get("background",{}).get("asset",{})
	if asset.get("operation") != "file" or asset.get("files") != {"main":LEGACY} \
			or not _size(asset.get("geometry",{}).get("raster_size"),RASTER) \
			or not _size(layout.get("canvas"),[1920,1080]) or not _size(layout.get("asset_size"),RASTER) \
			or layout.get("fit") != "contain" or layout.has("rect") \
			or not stage.get("ot_stage_scope",{}).is_empty() or not stage.get("layers",{}).is_empty() \
			or not stage.get("pending_background",{}).is_empty() or not stage.get("previous_background",{}).is_empty() \
			or not chapter.get("transition",{}).is_empty() or not chapter.get("prior",{}).is_empty() \
			or spare.get("asset_key") != "OT:PIC.LPK/ec28.elg" or spare.get("files",{}).get("main") != SPARE \
			or catalog.texture(spare) == null:
		return {"failure":Pictures.load_failure("ot_saved_black_picture_scope_unproved",reference)}
	# Decoded r19 JPG 70c1… is opaque RGB(0,0,0) at every pixel, and in
	# these snapshots occupies the front only. Keep its full-frame aspect
	# and do not replace the independent EC28 spare with a solid.
	var result := stage.duplicate(true)
	result.background.asset = {"solid_color":0,"geometry":{"native_size":RASTER}}
	return {"stage":result,"remapped":true}


static func _size(value: Variant, expected: Array) -> bool:
	return value is Array and value.size() == 2 and value[0] == expected[0] and value[1] == expected[1]
