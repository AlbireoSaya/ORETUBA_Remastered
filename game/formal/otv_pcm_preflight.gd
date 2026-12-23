extends RefCounted
const FastData := preload("res://fast/data.gd")

## Shipped PCM16 WAV files carry a canonical 44-byte RIFF header. Admission
## checks the physical bytes without duplicating a whole AudioStreamWAV.
static func matches(catalog, uri: String, pin: Dictionary, frames: int) -> bool:
	if catalog == null or frames < 1:
		return false
	var path: String = catalog.physical_path(uri)
	return matches_path(path,pin,frames)


static func matches_path(path:String,pin:Dictionary,frames:int)->bool:
	if frames<1 or path.is_empty():return false
	var record := FastData.wave_info(path)
	var length: int
	var header: PackedByteArray
	var identity: String
	if not record.is_empty():
		identity = path.get_file().get_basename()
		length = int(record[0])
		if length != int(pin.get("bytes",-1)) or identity != pin.get("sha256"):
			return false
		header = FastData.wave_header(path,record)
	else:
		var file := FileAccess.open(path, FileAccess.READ) if not path.is_empty() else null
		if file == null:
			return false
		length = file.get_length()
		if length != int(pin.get("bytes", -1)) or length < 44:
			return false
		header = file.get_buffer(44)
		file.close()
		identity = FileAccess.get_sha256(path)


	if header.size() != 44 or header.slice(0, 4).get_string_from_ascii() != "RIFF" \
			or header.slice(8, 16).get_string_from_ascii() != "WAVEfmt " \
			or header.slice(36, 40).get_string_from_ascii() != "data":
		return false
	var channels := int(pin.get("channels", 0))
	var sample_rate := int(pin.get("sample_rate", 0))
	# Only the release's measured PCM32 -> mixer representation is
	# also admissible here. Other 32-bit media take the regular decoder.
	var folded:=record.size()==11
	var width:=4 if folded else 2
	if folded and (record[5]!=32 or record[6]!=frames or record[8]!=44+2*channels*frames or record[3]!=channels or record[4]!=sample_rate):return false
	var frame_bytes := channels * width
	var payload := frames * frame_bytes
	return (channels in [1, 2] and sample_rate > 0 and length == 44 + payload
		and header.decode_u32(4) == length - 8 and header.decode_u32(16) == 16
		and header.decode_u16(20) == 1 and header.decode_u16(22) == channels
		and header.decode_u32(24) == sample_rate and header.decode_u32(28) == sample_rate * frame_bytes
		and header.decode_u16(32) == frame_bytes and header.decode_u16(34) == 8*width
		and header.decode_u32(40) == payload and identity == pin.get("sha256"))
