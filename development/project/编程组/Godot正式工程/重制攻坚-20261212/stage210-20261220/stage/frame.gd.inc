
# OT assets verified against native portrait bindings. Each entry is the raw
# file identity and size in the original 800×600 coordinate system. These
# particular sprites were laid out in a 1440×1080 playfield with 240 px wings.
const _OT_PORTRAIT_FRAMES := @PINS@


func _ot_portrait_size(asset: Dictionary) -> Vector2:
	if asset.get("operation") != "file" or asset.has("asset_key") or asset.has("image_selection_request") \
			or asset.get("runtime_binding") != null or asset.has("ot_portrait_effect_word"):
		return Vector2.ZERO
	var path: String = asset.get("files",{}).get("main","")
	var digest := path.get_file().get_basename()
	if not _OT_PORTRAIT_FRAMES.has(digest) or path != "res://media/%s/%s.png" % [digest.left(2),digest]:
		return Vector2.ZERO
	var native := _vector(_OT_PORTRAIT_FRAMES[digest],Vector2.ZERO)
	if _vector(asset.get("geometry",{}).get("raster_size"),Vector2.ZERO) != native*2.0:
		return Vector2.ZERO
	return native


func _ot_portrait_frame(args: Dictionary, asset: Dictionary) -> Dictionary:
	if _canvas(args) != Vector2(1920,1080) or args.get("clip_to_canvas",false):
		return args
	var native := _ot_portrait_size(asset)
	if native == Vector2.ZERO:
		return args
	var rect := _decode_rect(args.get("rect"))
	var error := (rect.size-native*1.8).abs()
	# Exclude authored zooms, full-screen layers and deliberately offset poses.
	# Keep both authored axes and scale. Only remove the 16:9 side margin.
	if not rect.is_finite() or absf(rect.end.y-1080.0) > 0.01 or maxf(error.x,error.y) > 0.51:
		return args
	rect.position.x -= 240.0
	return args.merged({"canvas":[1440,1080],"rect":_encode_rect(rect),"clip_to_canvas":true},true)


func _ot_projected_portrait(layer: Dictionary) -> bool:
	return layer.get("clip_to_canvas",false) and _canvas(layer) == Vector2(1440,1080) \
			and _ot_portrait_size(layer.get("asset",{})) != Vector2.ZERO
