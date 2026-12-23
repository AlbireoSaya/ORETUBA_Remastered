extends RefCounted
## Optional representation of two pinned Prelude JSON inputs. The callers
## verify the original inputs and run the same validators after decoding.
const FILE := "prelude-audio-catalog-r01.txt"
const PROGRAM_SHA := "f86df93cf46d49f80eb9cf06f74d2fc8aeea78faf924e973f9679d7d17eb69b2"
const BINDING_SHA := "f5beb394643cb0ddcd2b5ad7f93e9c5055110818ff1b7f9784e4df963573801a"
const ENGINE_HASH := "ed1daf0bf001b61586d9930840f2f1394092c079"
# The baking tool updates these constants after producing the exact text file.
const CATALOG_SHA := "2ff94b083bf5db8aba35d10a223df7af62d6b7e91b53b32855f0b1bfacde48ab"
const CATALOG_BYTES := 1633808
const SOURCE_PACKED_BYTES := 748066
const BINDING_PACKED_BYTES := 477289
const SOURCE_DECODED_BYTES := 10258420
const BINDING_DECODED_BYTES := 5746780
const MAX_DECODED_BYTES := 16 * 1024 * 1024


static func source_rows(root: String, program_sha: String) -> Array:
	if program_sha != PROGRAM_SHA:
		return []
	var rows: Variant = _read_section(root, 0, SOURCE_PACKED_BYTES, SOURCE_DECODED_BYTES)
	return rows if rows is Array else []


static func binding_manifest(root: String, program_sha: String,
		approved_digest: String, source_batch: bool) -> Variant:
	if program_sha != PROGRAM_SHA or approved_digest != BINDING_SHA or not source_batch:
		return null
	return _read_section(root, SOURCE_PACKED_BYTES, BINDING_PACKED_BYTES, BINDING_DECODED_BYTES)


static func _read_section(root: String, offset: int, packed_size: int, decoded_size: int) -> Variant:
	if root.is_empty() or decoded_size < 1 or decoded_size > MAX_DECODED_BYTES \
			or Engine.get_version_info().get("hash", "") != ENGINE_HASH:
		return null
	var file := FileAccess.open(root.path_join(FILE), FileAccess.READ)
	if file == null or file.get_length() != CATALOG_BYTES:
		return null
	var text := file.get_buffer(CATALOG_BYTES)
	file.close()
	if text.size() != CATALOG_BYTES:
		return null
	var digest := HashingContext.new()
	if digest.start(HashingContext.HASH_SHA256) != OK or digest.update(text) != OK \
			or digest.finish().hex_encode() != CATALOG_SHA:
		return null
	var packed := Marshalls.base64_to_raw(text.get_string_from_ascii())
	if packed.size() != SOURCE_PACKED_BYTES + BINDING_PACKED_BYTES:
		return null
	var raw := packed.slice(offset, offset + packed_size).decompress(decoded_size, FileAccess.COMPRESSION_ZSTD)
	if raw.size() != decoded_size:
		return null
	return bytes_to_var(raw)
