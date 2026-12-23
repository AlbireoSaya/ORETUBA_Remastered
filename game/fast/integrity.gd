extends RefCounted
## Always authenticate current bytes. The platform implementation is optional.
## No positive digest cache and no write or ownership decisions in this class.
const RASTER := &"WinglessRaster"
const LIMIT := 64 * 1024 * 1024

static func digest(packet: PackedByteArray) -> String:
	if packet.size() >= 512 and ClassDB.class_exists(RASTER):
		var value: Variant = ClassDB.class_call_static(RASTER,&"sha256_bytes",packet)
		if value is String and value.length() == 64:
			return value
	var ctx := HashingContext.new()
	if packet.is_empty() or ctx.start(HashingContext.HASH_SHA256) != OK or ctx.update(packet) != OK:
		return ""
	return ctx.finish().hex_encode()


static func file(path: String) -> String:
	if path.begins_with("res://") or path.begins_with("user://") or not ClassDB.class_exists(RASTER):
		return FileAccess.get_sha256(path)
	var source := FileAccess.open(path, FileAccess.READ)
	if not source:
		return ""
	var n := source.get_length()
	if n <= 0 or n > LIMIT:
		source.close()
		return FileAccess.get_sha256(path)
	var packet := source.get_buffer(n)
	if packet.size() != n or source.get_length() != n:
		return ""
	source.close()
	return digest(packet)
