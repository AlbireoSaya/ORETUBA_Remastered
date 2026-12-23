extends RefCounted
## The deterministic byte windows are into the original UTF-8 text. Parse only
## the exact rows used by this actor in this scene. The old full-page reader
## is available to inspectors without creating a second catalog.
const Data:=preload("res://fast/data.gd")
const MAPS:=@MAPS@
const STRIDE:=65536
const MAX_BLOCKS:=12
const MAX_TABLES:=10
const MAX_ACTORS:=64
static var _blocks:Dictionary={}
static var _tables:Dictionary={}
static var _actors:Dictionary={}

static func _table(name:String)->Dictionary:
	if _tables.has(name):return _tables[name]
	var stamp:Array=MAPS.get(name,[])
	if stamp.size()!=5 or stamp[1]<1 or stamp[1]>262144:return {}
	var file:=Data.bounded("res://"+stamp[0],stamp[1],stamp[2])
	if file.is_empty():return {}
	var dir:Variant=JSON.parse_string(file.get_string_from_utf8())
	if not dir is Dictionary or dir.get("schema")!=1:return {}
	if not dir.get("items") is Dictionary or not dir.get("blocks") is Array:return {}
	if dir.blocks.size()!=ceili(float(stamp[3])/STRIDE):return {}
	dir.length=stamp[3]
	dir.make_read_only()
	if _tables.size()>=MAX_TABLES:_tables.erase(_tables.keys()[0])
	_tables[name]=dir
	return dir

static func _span(dir:Dictionary,where:Array)->PackedByteArray:
	if dir.is_empty() or where.size()!=2:return PackedByteArray()
	var pos:=int(where[0])
	var end:=pos+int(where[1])
	if pos<0 or pos>=end or end>dir.length:return PackedByteArray()
	var buf:=PackedByteArray()
	while pos<end:
		var i:=pos>>16
		var page:Array=dir.blocks[i]
		if page.size()!=4 or page[1]<1 or page[1]>STRIDE+4096 or page[2]!=mini(STRIDE,int(dir.length)-i*STRIDE):return PackedByteArray()
		var id:=int(page[0])
		var raw:PackedByteArray
		if _blocks.has(id):
			raw=_blocks[id]
		else:
			var wire:=Data._stream_path("res://fast/portraits.bin",id,int(page[1]),page[3])
			if wire.is_empty():return PackedByteArray()
			raw=wire.decompress(int(page[2]),FileAccess.COMPRESSION_ZSTD)
			if raw.size()!=page[2]:return PackedByteArray()
			if _blocks.size()>=MAX_BLOCKS:_blocks.erase(_blocks.keys()[0])
			_blocks[id]=raw
		var head:=pos%STRIDE
		var count:=mini(end-pos,raw.size()-head)
		if count<=0:return PackedByteArray()
		var part:=raw.slice(head,head+count)
		if buf.is_empty() and pos+count==end:return part
		buf.append_array(part)
		pos+=count
	return buf

static func _select(dir:Dictionary,where:Array)->Variant:
	if where.is_empty():return null
	var bytes:=_span(dir,where)
	if bytes.is_empty():return null
	return JSON.parse_string(bytes.get_string_from_utf8())

static func record(name:String,id:String)->Dictionary:
	var ids:Dictionary=_actors.get(name,{})
	if ids.has(id):return ids[id]
	var dir:=_table(name)
	if dir.is_empty():return {}
	var row:Variant=_select(dir,dir.items.get(id,[]))
	if not row is Dictionary:return {}
	if not _actors.has(name):
		if _actors.size()>=8:_actors.erase(_actors.keys()[0])
		_actors[name]=ids
	if ids.size()>=MAX_ACTORS:ids.erase(ids.keys()[0])
	ids[id]=row
	return row

static func select_scene(name:String,scene:String)->Dictionary:
	if not name.begins_with("source-"):return {}
	var dir:=_table(name)
	if dir.is_empty():return {}
	var group:Variant=_select(dir,dir.items.scenes.get(scene,[]))
	if not group is Array:return {}
	var cells:Array=dir.items.views
	var views:Array=[]
	views.resize(cells.size())
	for entry:Variant in group:
		if not entry is Array or entry.size()!=4:return {}
		var i:=int(entry[3])
		if i<0 or i>=cells.size():return {}
		if views[i]!=null:continue
		var v:Variant=_select(dir,cells[i])
		if not v is Array or v.size()!=14:return {}
		views[i]=v
	return {"scenes":{scene:group},"views":views}

static func legacy(name:String,product:bool,key:String)->Array:
	if not name.begins_with("source-"):return []
	var dir:=_table(name)
	if dir.is_empty():return []
	var records:Dictionary=dir.items.products if product else dir.items.media
	var row:Variant=_select(dir,records.get(key,[]))
	return row if row is Array else []

static func full(name:String)->Dictionary:
	var dir:=_table(name)
	if dir.is_empty():return {}
	var stamp:Array=MAPS[name]
	var raw:=_span(dir,[0,stamp[3]])
	if raw.is_empty() or Data.sha(raw)!=stamp[4]:return {}
	var doc:Variant=JSON.parse_string(raw.get_string_from_utf8())
	return doc if doc is Dictionary else {}
