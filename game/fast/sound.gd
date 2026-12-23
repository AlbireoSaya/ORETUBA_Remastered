extends RefCounted
## Indexed Ogg pages. Header fields, packets and trailing data round trip exactly.
## A nominal URI never leaks the bank layout into saves or the dialogue history.
const Verify := preload("res://fast/integrity.gd")
const Pins := preload("res://fast/sound_identity.gd")
const MAGIC := "WFO-AUDIO-01"
const BASE := 64 + 65537 * 2
const WIDTH := 64
const LIMIT := 32 * 1024 * 1024
const MARKER := "/formal_data/media/"
static var _directory := _load_directory()
static var _files := {}
static var _reads := 0
static var _opened := 0
static var _fails := 0


static func _load_directory() -> PackedByteArray:
	var data:=FileAccess.get_file_as_bytes("res://fast/sound.idx")
	if data.size()!=Pins.SIZE or Verify.digest(data)!=Pins.SHA:
		return PackedByteArray()
	if data.slice(0,12).get_string_from_ascii()!=MAGIC or data.decode_u32(12)!=Pins.COUNT:
		return PackedByteArray()
	return data


static func locate(path:String, converted:=false) -> int:
	if _directory.is_empty() or not path.ends_with(".ogg") or path.length()<90:
		return -1
	var cut:=path.rfind(MARKER)
	if cut<=0:return -1
	var key:=path.get_file().get_basename()
	if key.length()!=64 or not key.is_valid_hex_number(false):return -1
	var prefix:=key.left(4).hex_to_int()
	var lo:=_directory.decode_u16(64+2*prefix)
	var hi:=_directory.decode_u16(66+2*prefix)
	if lo>=hi or hi>Pins.COUNT:return -1
	var id:=key.hex_decode()
	for i in range(lo,hi):
		var at:=BASE+WIDTH*i
		if _directory.slice(at,at+32)!=id:continue
		var kind:=_directory[at+43]
		if kind>2 or (kind==2)!=converted:return -1
		var relative:=("r05/objects/" if kind==1 else "")+key.left(2)+"/"+key+".ogg"
		if path.substr(cut+MARKER.length())==relative:return at
		return -1
	return -1


static func _open(path:String,at:int) -> FileAccess:
	var shard:=int(_directory[at])>>5
	var file:=path.left(path.rfind(MARKER)).path_join("WinglessSound%d.wdb"%shard)
	var main:=Thread.is_main_thread()
	if main and _files.has(file):return _files[file]
	var f:=FileAccess.open(file,FileAccess.READ)
	if not f or f.get_length()!=_directory.decode_u32(16+4*shard):return null
	if f.get_buffer(12).get_string_from_ascii()!=MAGIC or f.get_32()!=shard:return null
	if main:
		_opened+=1
		if _files.size()>=8:_files.erase(_files.keys()[0])
		_files[file]=f
	return f


static func exists(path:String, converted:=false) -> bool:
	var at:=locate(path,converted)
	return (at>=0 and _open(path,at)!=null) or FileAccess.file_exists(path)


static func length(path:String) -> int:
	var at:=locate(path)
	if at>=0 and _open(path,at)!=null:return _directory.decode_u32(at+36)
	return FileAccess.get_size(path)


static func _read(f:FileAccess,at:int,expected:String) -> PackedByteArray:
	var offset:=_directory.decode_u32(at+32)
	var size:=_directory.decode_u32(at+36)
	var head:=_directory.decode_u32(at+40)&0xffffff
	var length_bytes:=_directory.decode_u16(at+44)
	var page2:=_directory.decode_u16(at+46)
	if size>LIMIT or page2<27 or length_bytes<page2+27 or length_bytes>=size:
		return PackedByteArray()
	if offset<16 or offset+size-length_bytes>f.get_length() or head<BASE+WIDTH*Pins.COUNT or head+length_bytes>_directory.size():
		return PackedByteArray()
	f.seek(offset)
	var tail:=f.get_buffer(size-length_bytes)
	if tail.size()!=size-length_bytes:return PackedByteArray()
	var buf:=_directory.slice(head,head+length_bytes)
	buf.encode_u32(14,_directory.decode_u32(at+48))
	buf.encode_u32(22,_directory.decode_u32(at+52))
	buf.encode_u32(page2+14,_directory.decode_u32(at+56))
	buf.encode_u32(page2+22,_directory.decode_u32(at+60))
	buf.append_array(tail)
	if Thread.is_main_thread():_reads+=1
	if Verify.digest(buf)!=expected:
		if Thread.is_main_thread():_fails+=1
		return PackedByteArray()
	return buf


static func packet(path:String,converted_pin:="") -> PackedByteArray:
	var at:=locate(path,not converted_pin.is_empty())
	if at<0:return PackedByteArray()
	var f:=_open(path,at)
	if not f:return PackedByteArray()
	var wanted:=path.get_file().get_basename() if converted_pin.is_empty() else converted_pin
	return _read(f,at,wanted)


static func hash_file(path:String) -> String:
	if not path.ends_with(".ogg"):return FileAccess.get_sha256(path)
	var at:=locate(path)
	if at>=0:
		var f:=_open(path,at)
		if f:
			var key:=path.get_file().get_basename()
			return key if not _read(f,at,key).is_empty() else ""
	return Verify.file(path)


static func stream(path:String) -> AudioStreamOggVorbis:
	var at:=locate(path)
	if at>=0:
		var f:=_open(path,at)
		if f:
			var buf:=_read(f,at,path.get_file().get_basename())
			return AudioStreamOggVorbis.load_from_buffer(buf) if not buf.is_empty() else null
	return AudioStreamOggVorbis.load_from_file(path) if FileAccess.file_exists(path) else null


static func close() -> void:
	for f:FileAccess in _files.values():f.close()
	_files.clear()
