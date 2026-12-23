extends RefCounted

## Shipped PCM16 WAV files carry a canonical 44-byte RIFF header. Admission
## checks the physical bytes without duplicating a whole AudioStreamWAV.
static func matches(catalog, uri: String, pin: Dictionary, frames: int) -> bool:
	if catalog == null or frames < 1:
		return false
	var path: String = catalog.physical_path(uri)
	var file := FileAccess.open(path, FileAccess.READ) if not path.is_empty() else null
	if file == null:
		return false
	var length := file.get_length()
	if length != int(pin.get("bytes", -1)) or length < 44:
		return false
	var header := file.get_buffer(44)
	file.close()
	if header.size() != 44 or header.slice(0, 4).get_string_from_ascii() != "RIFF" \
			or header.slice(8, 16).get_string_from_ascii() != "WAVEfmt " \
			or header.slice(36, 40).get_string_from_ascii() != "data":
		return false
	var channels := int(pin.get("channels", 0))
	var sample_rate := int(pin.get("sample_rate", 0))
	var frame_bytes := channels * 2
	var payload := frames * frame_bytes
	return (channels in [1, 2] and sample_rate > 0 and length == 44 + payload
		and header.decode_u32(4) == length - 8 and header.decode_u32(16) == 16
		and header.decode_u16(20) == 1 and header.decode_u16(22) == channels
		and header.decode_u32(24) == sample_rate and header.decode_u32(28) == sample_rate * frame_bytes
		and header.decode_u16(32) == frame_bytes and header.decode_u16(34) == 16
		and header.decode_u32(40) == payload and FileAccess.get_sha256(path) == pin.get("sha256"))
