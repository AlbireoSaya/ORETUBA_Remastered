extends RefCounted
## Read only the original, current expression. A missing page takes the
## renderer's ordinary hold/static path. Nothing here advances a timeline.
const Data:=preload("res://fast/data.gd")
const CELLS:=[17899,"53ba9fc14c4963fce530cca0bd8443b3e99dc620b0cb3b5107ddb337e98f868e",38418]
const JOINS:=[35927,"ad82133f896e135fe737b1f348f3c5c410ef91061db9b52105a9e63492f2a9b8"]
const VOICE:=[2542954,"f1b032c4e071fc49487d27fe1ae7e1b3728fc7c39c7ea1bb6c687d404c046428"]
const MAX_PAGES:=4
const MAX_FACES:=32
static var _spans:Dictionary={}
static var _directories:Dictionary={}
static var _pages:Dictionary={}
static var _entries:Dictionary={}

static func _read(path:String,row:Array,limit:int)->PackedByteArray:
	if row.size()!=4 or row[1]<1 or row[1]>limit+4096 or row[2]<1 or row[2]>limit:return PackedByteArray()
	var encoded:=Data._stream_path(path,int(row[0]),int(row[1]),row[3])
	if encoded.is_empty():return encoded
	var raw:=encoded.decompress(int(row[2]),FileAccess.COMPRESSION_ZSTD)
	return raw if raw.size()==row[2] else PackedByteArray()

static func _directory()->Dictionary:
	if not _spans.is_empty():return _spans
	var packet:=Data.bounded("res://fast/eyes.idx",CELLS[0],CELLS[1])
	if packet.is_empty() or CELLS[2]>131072:return {}
	var raw:=packet.decompress(CELLS[2],FileAccess.COMPRESSION_ZSTD)
	if raw.size()!=CELLS[2]:return {}
	var groups:Variant=JSON.parse_string(raw.get_string_from_utf8())
	if not groups is Dictionary or groups.size()!=3:return {}
	if not groups.has_all(["iris","lids","folds"]):return {}
	for k:String in groups:
		groups[k].make_read_only()
	groups.make_read_only()
	_spans=groups
	return _spans

static func piece(kind:String,ref:Dictionary)->PackedByteArray:
	if kind not in ["iris","folds","lids"] or not ref.has_all(["offset","bytes","digest"]):return PackedByteArray()
	var at:=int(ref.offset)
	if at!=ref.offset or at<0:return PackedByteArray()
	var row:Array=_directory().get(kind,{}).get(str(at),[])
	if row.size()!=4 or ref.bytes!=row[2]:return PackedByteArray()
	var packet:=_read("res://motion/events/"+kind+".bin",row,8388608)
	if not packet.is_empty() and Data.sha(packet)==ref.digest:return packet
	return PackedByteArray()

static func _guides()->Dictionary:
	if not _directories.is_empty():return _directories
	var file:=Data.bounded("res://motion/faces/joins.json",JOINS[0],JOINS[1])
	if file.is_empty():return {}
	var directory:Variant=JSON.parse_string(file.get_string_from_utf8())
	if not directory is Dictionary or not directory.has_all(["rows","pages"]):return {}
	if directory.rows.size()!=942 or directory.pages.size()!=30:return {}
	directory.rows.make_read_only()
	directory.pages.make_read_only()
	directory.make_read_only()
	_directories=directory
	return directory

static func face(key:String)->Variant:
	if _entries.has(key):return _entries[key]
	var dir:=_guides()
	if dir.is_empty():return null
	var ref:Array=dir.rows.get(key,[])
	if ref.size()!=3 or ref[0]<0 or ref[0]>=dir.pages.size():return null
	var page:=int(ref[0])
	var raw:PackedByteArray
	if _pages.has(page):
		raw=_pages[page]
	else:
		raw=_read("res://fast/joins.bin",dir.pages[page],131072)
		if raw.is_empty():return null
		if _pages.size()>=MAX_PAGES:_pages.erase(_pages.keys()[0])
		_pages[page]=raw
	var start:=int(ref[1])
	var end:=start+int(ref[2])
	if start<0 or end<=start or end>raw.size():return null
	var entry:Variant=JSON.parse_string(raw.slice(start,end).get_string_from_utf8())
	if not entry is Array and not entry is Dictionary:return null
	if _entries.size()>=MAX_FACES:_entries.erase(_entries.keys()[0])
	_entries[key]=entry
	return entry

## Keys without a measured guide follow the unmodified portrait logic.
## Only a missing directory or a failed read of a listed face is an error.
static func failed(key:String)->bool:
	return _directories.is_empty() or (_directories.rows.has(key) and not _entries.has(key))

static func curves(length:int,pin:String)->PackedByteArray:
	if length<32 or length>8388608:return PackedByteArray()
	var file:=Data.bounded("res://motion/voice/curves.bin",VOICE[0],VOICE[1])
	if file.is_empty():return file
	var raw:=file.decompress(length,FileAccess.COMPRESSION_ZSTD)
	return raw if raw.size()==length and Data.sha(raw)==pin else PackedByteArray()
