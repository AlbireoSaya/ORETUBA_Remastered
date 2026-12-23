extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## Content keys remain the original scene and media identities. The installed
## representation is independently pinned in the main pack, including size.
const Pins := preload("res://fast/pins.gd")
const Integrity := preload("res://fast/integrity.gd")
const LIMIT := 64 * 1024 * 1024

static func sha(data: PackedByteArray) -> String:
	return Integrity.digest(data)


static func bounded(path: String, size: int, expected: String) -> PackedByteArray:
	if size < 1 or size > LIMIT:
		return PackedByteArray()
	var file := FileAccess.open(path, FileAccess.READ)
	if not file or file.get_length() != size:
		return PackedByteArray()
	var bytes := file.get_buffer(size)
	file.close()
	if bytes.size() != size or sha(bytes) != expected:
		return PackedByteArray()
	return bytes


static func table(name: String) -> Dictionary:
	var pin: Array = Pins.TABLES[name]
	var bytes := bounded("res://fast/" + name + ".idx", pin[0], pin[1])
	if not bytes.is_empty() and pin[2] > 0 and pin[2] < 8388608:
		var raw := bytes.decompress(pin[2], FileAccess.COMPRESSION_ZSTD)
		if raw.size() == pin[2]:
			var value: Variant = JSON.parse_string(raw.get_string_from_utf8())
			if value is Dictionary and value.size() == pin[3]:
				value.make_read_only()
				return value
	push_error("Invalid resource directory " + name)
	return {}


static var _documents := table("documents")
static var _voices := table("voices")
static var _waves := table("waves")


static func _location(path: String) -> int:
	return maxi(path.rfind("/formal_data/"),path.rfind("/prelude-source/"))


static func _stream(root: String, row: Array) -> PackedByteArray:
	var offset := int(row[2])
	var length := int(row[3])
	if offset < 16 or length < 1 or length > LIMIT or row[4] < 1 or row[4] > LIMIT:
		return PackedByteArray()
	return _stream_path(root.path_join("WinglessStory.wdb"),offset,length,row[5])


static func _stream_path(path:String,offset:int,length:int,pin:String)->PackedByteArray:
	if offset<16 or length<1 or length>LIMIT:return PackedByteArray()
	var f := FileAccess.open(path,FileAccess.READ)
	if f == null or f.get_length() < offset + length:
		return PackedByteArray()
	f.seek(offset)
	var blob := f.get_buffer(length)
	f.close()
	return blob if blob.size() == length and sha(blob) == pin else PackedByteArray()


## Every call returns a fresh container. A projection, a choice handler, and
## an independent restore can all mutate their own copy of the same scene.
static func checked(path: String, expected: String = "") -> Dictionary:
	var split := _location(path)
	var row: Array = _documents.get(path.substr(split+1),[]) if split>0 else []
	var source := PackedByteArray()
	var original := ""
	if row.is_empty() or row[6] == 0 or FileAccess.file_exists(path):
		source = FileAccess.get_file_as_bytes(path)
		if source.is_empty():
			return {}
		original = sha(source)
		if (not expected.is_empty() and original != expected) or original.is_empty():
			return {}
		if row.is_empty() or row[1] != original or row[0] != source.size():
			var fresh: Variant = JSON.parse_string(source.get_string_from_utf8().trim_prefix("\ufeff"))
			return {"value":fresh,"sha":original} if fresh is Dictionary or fresh is Array else {}
	elif not expected.is_empty() and row[1] != expected:
		return {}
	var compressed := _stream(path.left(split),row)
	if compressed.is_empty():
		return {}
	var decoded := compressed.decompress(int(row[4]),FileAccess.COMPRESSION_ZSTD)
	if decoded.size() != int(row[4]):
		return {}
	# Never enable object decoding. Only data from the verified scene directory.
	var obj: Variant = bytes_to_var(decoded)
	return {"value":obj,"sha":row[1]} if obj is Dictionary or obj is Array else {}


static func document(path: String, expected: String = "") -> Variant:
	return checked(path,expected).get("value")


static func document_sha(path: String) -> String:
	if FileAccess.file_exists(path):
		return Integrity.file(path)
	var split := _location(path)
	var row: Array = _documents.get(path.substr(split+1),[]) if split>0 else []
	if not row.is_empty() and row[6] == 1 and not _stream(path.left(split),row).is_empty():
		return row[1]
	return ""


static func voice_name(local: String) -> String:
	if not local.ends_with(".wav") or local.length() < 78:
		return ""
	var key := local.get_file().get_basename()
	if not _voices.has(key) or not local.ends_with("/media/" + key.left(2) + "/" + key + ".wav"):
		return ""
	return local.get_basename() + ".ogg"


static func voice(local: String) -> AudioStreamOggVorbis:
	var path := voice_name(local)
	if path.is_empty():
		return null
	var row: Array = _voices[local.get_file().get_basename()]
	var bytes:=FastSound.packet(path,row[1])
	if bytes.is_empty() and FileAccess.file_exists(path):
		bytes=bounded(path,row[0],row[1])
	if bytes.size()!=int(row[0]):return null
	if bytes.is_empty():
		return null
	var stream := AudioStreamOggVorbis.load_from_buffer(bytes)
	if not stream or absf(stream.get_length() * int(row[3]) - int(row[2])) > 1.01:
		return null
	return stream


static func wave_info(path: String) -> Array:
	if not path.ends_with(".wav") or path.length() < 78:
		return []
	var key := path.get_file().get_basename()
	if not _waves.has(key) or not path.ends_with("/media/" + key.left(2) + "/" + key + ".wav"):
		return []
	return _waves[key]


## The source header and the encoded file's exact hash share a single pack
## pin. Check the current bytes at preflight without cold decoding every BGM
## in the chapter. Actual playback also verifies its own RIFF digest. For a
## 32-bit integer source, rows 8..10 describe the previously compared mixer
## input while rows 0,3..7 still identify the unmodified source format.
static func wave_header(path: String, row: Array) -> PackedByteArray:
	if row.is_empty() or bounded(path+".zst",int(row[1]),row[2]).is_empty():
		return PackedByteArray()
	return String(row[7]).hex_decode()


static func _unfilter(packet: PackedByteArray, channels: int, width: int, count: int) -> PackedByteArray:
	if not channels in [1,2] or not width in [2,4] or count < 1 or count > LIMIT or packet.size() != 44 + count * channels * width:
		return PackedByteArray()
	var dest := packet.duplicate()
	var mask := (1 << (width * 8)) - 1
	for c in channels:
		var plane := 44 + c * width * count
		var offset := 44 + c * width
		var slope := 0
		var value := 0
		for i in count:
			var z := packet[plane+i] | (packet[plane+i+count]<<8)
			if width == 4:
				z |= (packet[plane+i+count*2]<<16) | (packet[plane+i+count*3]<<24)
			slope = (slope + ((z >> 1) ^ -(z & 1))) & mask
			value = (value + slope) & mask
			if width == 2:
				dest.encode_u16(offset,value)
			else:
				dest.encode_u32(offset,value)
			offset += channels * width
	return dest


static func playback_bytes(path: String) -> PackedByteArray:
	var row := wave_info(path)
	if row.is_empty() or row[0] < 46 or row[0] > LIMIT:
		return PackedByteArray()
	return pcm_packet(path+".zst",row,path.get_file().get_basename())


static func pcm_packet(file:String,row:Array,original:String)->PackedByteArray:
	if row.size() not in [8,11]:return PackedByteArray()
	var rendered:=row.size()==11
	var width:=2 if rendered else int(row[5])/8
	var size:=int(row[8] if rendered else row[0])
	var pin:String=row[9] if rendered else original
	var header:String=row[10] if rendered else row[7]
	if rendered and (int(row[5])!=32 or int(row[0])!=44+(size-44)*2):return PackedByteArray()
	if size<46 or size>LIMIT or size!=44+int(row[6])*int(row[3])*width or header.length()!=88:return PackedByteArray()
	var blob := bounded(file,int(row[1]),row[2])
	if blob.is_empty():
		return PackedByteArray()
	var packed := blob.decompress(size,FileAccess.COMPRESSION_ZSTD)
	if packed.size()!=size or packed.slice(0,44).hex_encode()!=header or packed.decode_u16(34)!=width*8 \
			or packed.decode_u16(22)!=int(row[3]) or packed.decode_u32(24)!=int(row[4]):
		return PackedByteArray()
	var raw := PackedByteArray()
	if ClassDB.class_exists(&"WinglessRaster"):
		var restored: Variant = ClassDB.class_call_static(&"WinglessRaster",&"restore_wave",packed)
		if restored is PackedByteArray:
			raw = restored
	else:
		raw = _unfilter(packed,int(row[3]),width,int(row[6]))
	if raw.size() != packed.size() or sha(raw) != pin:
		return PackedByteArray()
	return raw


static func wave(path: String) -> AudioStreamWAV:
	return playback_stream(playback_bytes(path))


static func playback_stream(bytes:PackedByteArray) -> AudioStreamWAV:
	if bytes.is_empty():
		return null
	if bytes.decode_u16(34) == 16:
		var stream := AudioStreamWAV.new()
		stream.format = AudioStreamWAV.FORMAT_16_BITS
		stream.mix_rate = bytes.decode_u32(24)
		stream.stereo = bytes.decode_u16(22) == 2
		stream.data = bytes.slice(44)
		return stream
	return AudioStreamWAV.load_from_buffer(bytes)
