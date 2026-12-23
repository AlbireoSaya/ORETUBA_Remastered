extends RefCounted
## Scope for a verified second source bitmap. A restored asset's representative
## lookup only picks this exact art recipe; it is never submitted to script dispatch.
const SHA := "c96b7261842ca0e168b3a833a78f06e649d164187db2bdc70c28a5e830354468"
const KEYS := {
	"OT": "OT:CHR.LPK/miy02a.elg",
	"OTR": "OTR:chr.lpk:miy02a.elg",
	"OTA": "ota:chr.lpk:miy02a.elg",
}
const ROLES := {"OT":["portrait_set","portrait_pose"],"OTR":["character_image"],"OTA":["foreground_image","portrait_image"]}


static func may_use(request: Dictionary, part: String) -> bool:
	var src: String = request.get("source","")
	return part == SHA and KEYS.get(src) == request.get("asset_key") and request.get("role") in ROLES.get(src,[])


static func legacy_matches(asset: Dictionary, reference: Dictionary) -> bool:
	var src: String = reference.get("source","")
	if not KEYS.has(src) or not reference.get("scene") is String or str(reference.get("scene")).is_empty() 			or asset.get("operation","file")!="file":
		return false
	var uri: String = asset.get("files",{}).get("main","")
	if not uri.begins_with("res://media/") or uri.get_file()!=SHA+".png":
		return false
	var key: Variant = asset.get("asset_key")
	if key != null and key != KEYS[src]:
		return false
	var geo: Dictionary = asset.get("geometry",{})
	return (pair(geo.get("native_origin"),Vector2i(216,43))
		and pair(geo.get("native_size"),Vector2i(381,557))
		and pair(geo.get("raster_size"),Vector2i(381,557)))


static func ota_actor_row(row: Dictionary) -> bool:
	return row.get("name") == "MIY02A" and row.get("asset_key") == KEYS.OTA \
		and pair(row.get("dimensions"), Vector2i(381,557)) and pair(row.get("origin"), Vector2i(216,43))


static func ota_bitmap_origin(row: Dictionary) -> Dictionary:
	var serial: Variant = row.get("bitmap_identity")
	if not serial is String:
		return {}
	var parts: PackedStringArray = serial.split(":")
	if parts.size() != 3 or parts[0].is_empty() or not parts[1].is_valid_int() or int(parts[1]) < 0:
		return {}
	var serial_parts: PackedStringArray = parts[2].split("/copy-")
	if not serial_parts[0].is_valid_int() or int(serial_parts[0]) < 1:
		return {}
	for copied: String in serial_parts.slice(1):
		var copy_fields := copied.split("-")
		if copy_fields.size() != 2 or not copy_fields[0].is_valid_int() or copy_fields[1] not in ["0","1"]:
			return {}
	return {"scene": parts[0], "site": "tob:" + parts[1]}


static func pair(input: Variant, expected: Vector2i) -> bool:
	return input is Array and input.size() == 2 and input[0] == expected.x and input[1] == expected.y


static func synthesize(master: Texture2D, native: Vector2i, view: Rect2, fragments: Array[Dictionary]) -> Texture2D:
	var source := preload("res://fast/art.gd").pixels(master)
	if source == null or source.is_empty():
		return null
	source.convert(Image.FORMAT_RGBA8)
	var rgba := source.get_data()
	var raster := source.get_size()
	var ratio := view.size / Vector2(native)
	var dest:=preload("res://fast/scale.gd").grid(rgba,raster,native,view.position,ratio)
	if dest.is_empty():
		dest.resize(native.x * native.y * 4)
		var x0s := PackedInt32Array()
		var weights := PackedFloat32Array()
		for x in native.x:
			var u := view.position.x + (float(x) + 0.5) * ratio.x - 0.5
			x0s.append(floori(u))
			weights.append(u - floorf(u))
		for y in native.y:
			var v := view.position.y + (float(y) + 0.5) * ratio.y - 0.5
			if v < -1.0 or v >= raster.y:
				continue
			var y0 := floori(v)
			var fy := v - float(y0)
			var top := clampi(y0,0,raster.y-1) * raster.x * 4
			var bottom := clampi(y0+1,0,raster.y-1) * raster.x * 4
			for x in native.x:
				var sx := x0s[x]
				if sx < -1 or sx >= raster.x:
					continue
				var x0 := clampi(sx,0,raster.x-1)*4
				var x1 := clampi(sx+1,0,raster.x-1)*4
				var fx := weights[x]
				var at := (y*native.x+x)*4
				var a := top+x0
				var b := top+x1
				var c := bottom+x0
				var d := bottom+x1
				var w0 := (1.0-fx)*(1.0-fy)*rgba[a+3] if y0 >= 0 and sx >= 0 else 0.0
				var w1 := fx*(1.0-fy)*rgba[b+3] if y0 >= 0 and sx+1 < raster.x else 0.0
				var w2 := (1.0-fx)*fy*rgba[c+3] if y0+1 < raster.y and sx >= 0 else 0.0
				var w3 := fx*fy*rgba[d+3] if y0+1 < raster.y and sx+1 < raster.x else 0.0
				var alpha := w0+w1+w2+w3
				if alpha < 0.5:
					continue
				dest[at+3] = roundi(alpha)
				for ch in 3:
					dest[at+ch] = clampi(roundi((w0*rgba[a+ch]+w1*rgba[b+ch]+w2*rgba[c+ch]+w3*rgba[d+ch])/alpha),0,255)
	var native_image := Image.create_from_data(native.x,native.y,false,Image.FORMAT_RGBA8,dest)
	for patch: Dictionary in fragments:
		var piece: Image = preload("res://fast/art.gd").pixels(patch.texture)
		var region: Rect2i = Rect2i(patch.rect)
		if piece == null or piece.get_size() != region.size:
			return null
		piece.convert(Image.FORMAT_RGBA8)
		native_image.blit_rect(piece, Rect2i(Vector2i.ZERO, region.size), region.position)
	return ImageTexture.create_from_image(native_image)
