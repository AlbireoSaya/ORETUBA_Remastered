extends RefCounted
## Store the opaque background before live overlays and actors. A token is
## valid only for a particular upload of a particular ImageTexture. Released,
## updated, or evicted textures can never authorize a hit.
const Art:=preload("res://fast/art.gd")
const Pressure:=preload("res://fast/pressure.gd")
const MIB:=1048576
var _entries:={}
var _bytes:=0
static var stats:={"filled":0,"reused":0,"retired":0,"peak":0}


static func _token(texture:Texture2D)->Array:
	return Art.upload_token(texture)


func _forget(key:int)->void:
	_bytes-=_entries[key][1].get_data_size()
	_entries.erase(key)
	stats.retired+=1


func restore(texture:Texture2D,raster:Vector2i,rect:Rect2i)->Image:
	if texture==null:return null
	var id:=texture.get_instance_id()
	if not _entries.has(id):return null
	var entry:Array=_entries[id]
	if not is_same(entry[0],_token(texture)):
		_forget(id)
		return null
	if entry[1].get_size()!=raster or entry[2]!=rect or entry[3]!=texture.get_size():return null
	_entries.erase(id)
	_entries[id]=entry
	stats.reused+=1
	return Art._copy(entry[1])


func remember(texture:Texture2D,page:Image,source:Vector2i,rect:Rect2i)->void:
	var stamp:=_token(texture)
	if stamp.is_empty() or Vector2(source)!=texture.get_size() or not rect.has_area() or page==null or page.get_format()!=Image.FORMAT_RGBA8 or page.has_mipmaps():return
	var size:=page.get_data_size()
	var cap:=(6 if Art._capture else 12)*MIB
	if size>cap or size<128*1024 or Pressure.headroom()<256*MIB:return
	var id:=texture.get_instance_id()
	if _entries.has(id):_forget(id)
	while not _entries.is_empty() and (_entries.size()>=2 or _bytes+size>cap):
		_forget(_entries.keys()[0])
	_entries[id]=[stamp,Art._copy(page),rect,texture.get_size()]
	_bytes+=size
	stats.filled+=1
	stats.peak=maxi(stats.peak,_bytes)


func clear()->void:
	_bytes=0
	_entries.clear()
