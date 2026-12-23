extends RefCounted
## The release stores approved, data-only Variants alongside the other JSON
## resources. Bounds and SHA come from the caller, independently of the file.
static func read_dictionary(path: String, file_sha256: String, file_size: int, decoded_size: int) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() != file_size:
		return {}
	var bytes := file.get_buffer(file_size)
	var digest := HashingContext.new()
	if (bytes.size() != file_size or digest.start(HashingContext.HASH_SHA256) != OK
			or digest.update(bytes) != OK or digest.finish().hex_encode() != file_sha256):
		return {}
	var envelope: Variant = JSON.parse_string(bytes.get_string_from_utf8())
	if not envelope is Dictionary or not envelope.get("zstd_base64") is String:
		return {}
	var compressed := Marshalls.base64_to_raw(envelope.zstd_base64)
	if compressed.is_empty():
		return {}
	var decoded := compressed.decompress(decoded_size, FileAccess.COMPRESSION_ZSTD)
	if decoded.size() != decoded_size:
		return {}
	var value: Variant = bytes_to_var(decoded)
	return value if value is Dictionary else {}
