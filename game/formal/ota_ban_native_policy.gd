extends RefCounted
## Native input for the one authorized OTA source object. Its old fingerprint
## identifies a portrait in saves; the actual texture is assembled from HD.
const SOURCE_SHA := "f0744e92e6f069673ae94bba39a45fc398dabb62c16952e8c12b4e3d2c43be19"
const KEY := "ota:chr.lpk:ban01a.elg"
const RAW_SHA := "fd591d3e53f28b5967d9b42aeba434869373056e75029a510d020389763c9cfb"
const ROLE := ["foreground_image", "portrait_image"]
const MONOCHROME_PEER_LOADS := {"13_2b:tob:33917":2,"13_2b:tob:48427":4,"13_4f:tob:17239":2}


static func matches(request: Dictionary, sha: String) -> bool:
	return sha == SOURCE_SHA and request.get("source") == "OTA" and request.get("asset_key") == KEY and request.get("role") in ROLE


static func source_owner(row: Dictionary, reference: Dictionary, asset: Dictionary) -> Dictionary:
	if reference.get("source") != "OTA" or row.get("asset_key") != KEY or row.get("name") != "BAN01A":
		return {}
	var file: String = asset.get("files", {}).get("main", "")
	if not file.begins_with("res://media/") or file.get_file() != SOURCE_SHA + ".png" or asset.get("operation", "file") != "file":
		return {}
	var geometry: Dictionary = asset.get("geometry", {})
	if not pair(geometry.get("raster_size"), Vector2i(441,595)) 			or not pair(geometry.get("native_size"), Vector2i(441,595)) 			or not pair(geometry.get("native_origin"), Vector2i(165,5)) 			or not pair(row.get("dimensions"), Vector2i(441,595)) or not pair(row.get("origin"), Vector2i(165,5)):
		return {}
	var evidence: Variant = geometry.get("native_origin_evidence")
	if evidence is Dictionary and evidence.get("original_raw_sha256", RAW_SHA) != RAW_SHA:
		return {}
	var identity: Variant = row.get("bitmap_identity")
	if not identity is String:
		return {}
	var fields: PackedStringArray = identity.split(":")
	if fields.size() != 3 or fields[0].is_empty() or not fields[1].is_valid_int():
		return {}
	var serial_parts := fields[2].split("/copy-")
	if serial_parts.is_empty() or not serial_parts[0].is_valid_int() or int(serial_parts[0]) < 1:
		return {}
	for copy_tag: String in serial_parts.slice(1):
		var copied := copy_tag.split("-")
		if copied.size() != 2 or not copied[0].is_valid_int() or copied[1] not in ["0","1"]:
			return {}
	return {"scene": fields[0], "site": "tob:" + fields[1]}


static func paired_owner(row: Dictionary, peer: Dictionary, reference: Dictionary, asset: Dictionary, slot: int) -> Dictionary:
	if row.has("bitmap_identity") or row.get("dirty") != false or not _is_original_mono(peer.get("actor_tone")):
		return {}
	if peer.get("asset", {}).get("files") != asset.get("files"):
		return {}
	var proof := source_owner(peer, reference, peer.asset)
	if proof.is_empty() or MONOCHROME_PEER_LOADS.get(proof.scene + ":" + proof.site, -1) != slot:
		return {}
	# The registered op74 route erases the same exact row on the other page.
	# Use the opposite page only as proof. Do not re-create the erased serial.
	var lookup := row.merged({"bitmap_identity": peer.bitmap_identity}, true)
	return source_owner(lookup, reference, asset)


static func _is_original_mono(candidate: Variant) -> bool:
	if not candidate is Dictionary or candidate.size() != 2 or candidate.get("marker") != 1:
		return false
	var palette: Variant = candidate.get("palette")
	if not palette is PackedByteArray or palette.size() != 768:
		return false
	for level in 256:
		var i := level * 3
		# A fresh f074 bitmap starts without a palette. All three admitted
		# op74 uses request style 1, yielding the indexed grayscale ramp.
		if palette[i] != level or palette[i+1] != level or palette[i+2] != level:
			return false
	return true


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
