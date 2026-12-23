extends RefCounted
## Optional tables are read as fresh, independently mutable Godot values.
## Every external file is matched by the actual current bytes; the embedded
## NP graph is selected by its original path AND its approved source digest.
const Data:=preload("res://fast/data.gd")
const Archive:=preload("res://fast/archive.gd")
const ROWS:=@ROWS@
const LENGTHS:=@LENGTHS@
const GRAPH:=@GRAPH@
const USES:="res://formal/np_r10_data/uses.json"
static var _materials:Dictionary={}


static func _load(row:Array,shared:=false)->Variant:
	var buf:=Data._stream_path("res://fast/extra.bin",int(row[0]),int(row[1]),row[3])
	if buf.is_empty() or row[2]<=0 or row[2]>Data.LIMIT:return null
	if shared and not _materials.is_empty():return _materials
	var wire:=buf.decompress(int(row[2]),FileAccess.COMPRESSION_ZSTD)
	if wire.size()!=row[2]:return null
	var item:Variant=bytes_to_var(wire)
	if shared and item is Dictionary and not item.is_empty():
		# Recheck the live packet on each configuration. Graph.material()
		# always hands out a deep copy, and all route cursors stay private.
		preload("res://fast/ledger.gd").seal(item)
		_materials=item
	return item


static func graph(path:String,pin:String)->Variant:
	if pin.length()!=64 or GRAPH.get(path)!=pin or not ROWS.has(pin):return null
	return _load(ROWS[pin],path==USES and Thread.is_main_thread())


static func parse_bytes(buf:PackedByteArray,trim:=false)->Variant:
	if buf.size() in LENGTHS:
		var id:String=Data.sha(buf)
		if ROWS.has(id):
			var parsed:Variant=_load(ROWS[id])
			if parsed is Dictionary or parsed is Array:return parsed
	var text:=buf.get_string_from_utf8()
	return JSON.parse_string(text.trim_prefix("\ufeff") if trim else text)


static func parse_text(text:String)->Variant:
	if text.length()>=12000:
		return parse_bytes(text.to_utf8_buffer())
	return JSON.parse_string(text)


static func document(path:String)->Variant:
	return parse_bytes(Archive.get_file_as_bytes(path))
