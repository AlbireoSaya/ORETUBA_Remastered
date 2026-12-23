extends RefCounted
## Small secondary tables have stable content IDs. Each procedural JSON load
## returns a new object. Only sealed Prelude tables are shared.
const Archive:=preload("res://fast/archive.gd")
const Data:=preload("res://fast/data.gd")
const ROWS:=@ROWS@
const MAPPING:="prelude-source/art-work/final-mapping.jsonl"
const FIELDS:=@FIELDS@
const REGISTRY:="@REGISTRY@"
static var _artwork:Dictionary={}
static var _registry:Dictionary={}
static var _registry_sha:=""


static func registry(path:String,pin:String,readonly:=false)->Variant:
	# The stage shell never edits the exported registry. Supply its readers
	# with a sealed tree while callers requesting mutable rows get a deep copy.
	if not FileAccess.file_exists(path):return null
	var length:=FileAccess.get_size(path)
	if length<=0 or length>Data.LIMIT:return null
	var packet:=Data.bounded(path,length,pin)
	if packet.is_empty():return null
	if Thread.is_main_thread() and pin==_registry_sha and not _registry.is_empty():
		return _registry if readonly else _registry.duplicate(true)
	var parsed:Variant
	if pin==ROWS[REGISTRY][0]:parsed=_fetch(ROWS[REGISTRY])
	if not parsed is Dictionary:parsed=JSON.parse_string(packet.get_string_from_utf8())
	if Thread.is_main_thread() and parsed is Dictionary and not parsed.is_empty():
		_registry_sha=pin
		_registry=parsed if readonly else parsed.duplicate(true)
		seal(_registry)
	return parsed


static func _fetch(row:Array)->Variant:
	var f:=FileAccess.open("res://fast/ledger.bin",FileAccess.READ)
	if f==null or row[1]<16 or row[2]<=0 or row[2]>Data.LIMIT or row[3]<=0 or row[3]>Data.LIMIT or f.get_length()<row[1]+row[2]:
		return null
	f.seek(row[1])
	var bytes:=f.get_buffer(row[2])
	f.close()
	if bytes.size()!=row[2] or Data.sha(bytes)!=row[4]:return null
	var expanded:=bytes.decompress(row[3],FileAccess.COMPRESSION_ZSTD)
	if expanded.size()!=row[3]:return null
	return bytes_to_var(expanded)


static func from_bytes(path:String,bytes:PackedByteArray)->Variant:
	var pos:=Data._location(path)
	var k:=path.substr(pos+1) if pos>0 else ""
	var row:Array=ROWS.get(k,[])
	if not row.is_empty() and k.ends_with(".json") and Data.sha(bytes)==row[0]:
		var table:Variant=_fetch(row)
		if table is Dictionary or table is Array:return table
	return JSON.parse_string(bytes.get_string_from_utf8())


static func by_field(path:String,field:String)->Variant:
	var pos:=Data._location(path)
	var k:=path.substr(pos+1) if pos>0 else ""
	if FIELDS.get(k)!=field:return null
	var row:Array=ROWS[k]
	return _fetch(row) if Archive.get_sha256(path)==row[0] else null


static func document(path:String)->Variant:
	var pos:=Data._location(path)
	var k:=path.substr(pos+1) if pos>0 else ""
	if Data._documents.has(k):
		return Data.document(path)
	var row:Array=ROWS.get(k,[])
	if not row.is_empty() and k!=MAPPING and not FIELDS.has(k) and Archive.get_sha256(path)==row[0]:
		var table:Variant=_fetch(row)
		if table is Dictionary or table is Array:return table
	return JSON.parse_string(Archive.get_file_as_string(path))


static func seal(value:Variant)->void:
	if value is Dictionary or value is Array:
		if value.is_read_only():return
		if value is Dictionary:
			for item:Variant in value.values():
				if item is Dictionary or item is Array:seal(item)
		else:
			for item:Variant in value:
				if item is Dictionary or item is Array:seal(item)
		value.make_read_only()


static func mapping(path:String)->Variant:
	var row:Array=ROWS[MAPPING]
	if path.ends_with("/"+MAPPING) and Data.Integrity.file(path)==row[0]:
		if Thread.is_main_thread() and not _artwork.is_empty():return _artwork
		var map:Variant=_fetch(row)
		if map is Dictionary and not map.is_empty():
			if Thread.is_main_thread():
				seal(map)
				_artwork=map
			return map
	# Keep the source format usable for a different, approved mapping.
	var f:=FileAccess.open(path,FileAccess.READ)
	if f==null:return null
	var catalog:={}
	while not f.eof_reached():
		var line:=f.get_line()
		if line.strip_edges().is_empty():continue
		var parsed:Variant=JSON.parse_string(line)
		if parsed is Dictionary and parsed.get("source_asset_key") is String:
			catalog[parsed.source_asset_key]=parsed
	f.close()
	return catalog
