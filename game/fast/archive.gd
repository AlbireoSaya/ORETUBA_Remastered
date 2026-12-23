extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## Seekable original JSON and manuscript bytes. Pins cover both representations.
## Unlisted paths, user files, and alternate development roots stay ordinary files.
const Data := preload("res://fast/data.gd")
static var entries := Data.table("archive")


static func entry(path: String) -> Array:
	if not path.ends_with(".json") and not path.ends_with(".jsonl"):
		return []
	var start:=path.rfind("/formal_data/")
	if start<1:
		return []
	return entries.get(path.substr(start+1),[])


static func _row(path: String) -> Array:
	var row:=entry(path)
	if row.is_empty() or FileAccess.file_exists(path):
		return []
	return row


static func file_exists(path: String) -> bool:
	if path.ends_with(".ogg"):return FastSound.exists(path)
	if FileAccess.file_exists(path):
		return true
	return not entry(path).is_empty() and FileAccess.file_exists(path+".wfc")


static func get_size(path: String) -> int:
	if path.ends_with(".ogg"):return FastSound.length(path)
	var row:=_row(path)
	if row.is_empty():
		return FileAccess.get_size(path)
	return int(row[0]) if FileAccess.get_size(path+".wfc")==int(row[2]) else -1


static func _authentic(path: String,row: Array) -> bool:
	return not row.is_empty() and int(row[0])>0 and int(row[0])<=Data.LIMIT and not Data.bounded(path+".wfc",row[2],row[3]).is_empty()


static func get_sha256(path: String) -> String:
	if path.ends_with(".ogg"):return FastSound.hash_file(path)
	var row:=_row(path)
	if row.is_empty():
		# Chapter and route receipts also include indirect references to scene
		# documents. Data verifies the packed record before returning its pin.
		if path.ends_with(".json"):
			return Data.document_sha(path)
		return Data.Integrity.file(path)
	return row[1] if _authentic(path,row) else ""


static func packed(path: String,row: Array) -> FileAccess:
	if not _authentic(path,row):
		return null
	var f:=FileAccess.open_compressed(path+".wfc",FileAccess.READ,FileAccess.COMPRESSION_ZSTD)
	if f==null or f.get_length()!=int(row[0]):
		return null
	return f


static func open_read(path: String) -> FileAccess:
	var row:=_row(path)
	return FileAccess.open(path,FileAccess.READ) if row.is_empty() else packed(path,row)


static func _content(path: String,row: Array) -> PackedByteArray:
	var f:=packed(path,row)
	if not f:
		return PackedByteArray()
	var bytes:=f.get_buffer(int(row[0]))
	f.close()
	if bytes.size()!=int(row[0]) or Data.sha(bytes)!=row[1]:
		return PackedByteArray()
	return bytes


static func get_file_as_bytes(path: String) -> PackedByteArray:
	var row:=_row(path)
	return FileAccess.get_file_as_bytes(path) if row.is_empty() else _content(path,row)


static func get_file_as_string(path: String) -> String:
	var row:=_row(path)
	return FileAccess.get_file_as_string(path) if row.is_empty() else _content(path,row).get_string_from_utf8()


