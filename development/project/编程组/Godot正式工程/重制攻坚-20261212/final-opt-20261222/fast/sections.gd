extends RefCounted
## One session owns a verified stream and may seek an individual scene.
## No visit, route state or playback cursor enters the descriptors.
const Ledger:=preload("res://fast/ledger.gd")
const Archive:=preload("res://fast/archive.gd")
const Data:=preload("res://fast/data.gd")
const MAPS:=@INDEX@
var _packet:PackedByteArray
var _fields:Dictionary
var _available:Dictionary
var _last_scene:=""
var _last_item:Dictionary


static func open(path:String)->RefCounted:
	var pos:=Data._location(path)
	if pos<=0:return null
	var k:=path.substr(pos+1)
	var spec:Dictionary=MAPS.get(k,{})
	var row:Array=Ledger.ROWS.get(k,[])
	if spec.is_empty() or row.size()!=5 or spec.original!=row[0] or Archive.get_sha256(path)!=row[0]:return null
	var raw:=Ledger.stream(row)
	if raw.size()!=spec.size or Data.sha(raw)!=spec.sha:return null
	var parts:=new()
	parts._packet=raw
	parts._fields=spec.fields
	parts._available=spec.positions.duplicate(false)
	return parts


func field(key:String)->Variant:
	var pos:int=_fields.get(key,0)
	return _packet.decode_var(pos,false) if pos>0 else null


func find_scene(key:String)->Dictionary:
	if not _last_scene.is_empty() and _last_scene==key:return _last_item
	var offset:int=_available.get(key,0)
	if offset<=0:return {}
	var item:Variant=_packet.decode_var(offset,false)
	if not item is Dictionary or item.get("scene")!=key:return {}
	_last_scene=key
	_last_item=item
	return item


func take(key:String)->Array:
	var selected:=[]
	if key.is_empty():
		for name:String in _available:
			selected.append(find_scene(name))
		_available.clear()
	elif _available.has(key):
		selected.append(find_scene(key))
		_available.erase(key)
	_last_scene=""
	_last_item={}
	return selected
