extends RefCounted
## Exact geometry only. No actor identity, live points or clock is cached.
const Data:=preload("res://fast/data.gd")
const PathRoot:=preload("res://formal/data_paths.gd")
static var _directory:Dictionary
static var _recent:={}
static var _limb:=0
static var stats:={"memory":0,"bank":0,"built":0,"peak":0}
static var _budget:=3145728 if OS.has_environment("WINGLESS_CAPTURE_MANAGED") else 6291456


static func identity(body:Dictionary)->String:
	# Drawing uses ["formal_rect"] (String), the compiler used .formal_rect
	# (StringName). They compare equal but serialize differently. Mirror the
	# compiler without changing the dictionary or any of the rectangle bits.
	if body.has("formal_rect"):
		var page:Rect2=body.formal_rect
		var view:=body.duplicate()
		view.erase("formal_rect")
		view.formal_rect=page
		return Data.sha(var_to_bytes(view))
	return Data.sha(var_to_bytes(body))


static func _freeze(stream:RefCounted) -> Array:
	return [stream.ids,stream.push,stream.s,stream.c,stream.flick_s,stream.flick_c]


static func _fill(stream:RefCounted,fields:Array) -> void:
	stream.ids=fields[0].duplicate()
	stream.push=fields[1].duplicate()
	stream.s=fields[2].duplicate()
	stream.c=fields[3].duplicate()
	stream.flick_s=fields[4].duplicate()
	stream.flick_c=fields[5].duplicate()


static func freeze(r:RefCounted) -> Array:
	return [r.rest,r.uv,r._head,r._chest,r._lean,r._hands,r._ground,r._release,_freeze(r._hair),_freeze(r._cloth)]


static func _remember(key:String, fields:Array, byte_count:int) -> void:
	if not Thread.is_main_thread() or byte_count>_budget or _recent.has(key):
		return
	while not _recent.is_empty() and (_recent.size()>=40 or _limb+byte_count>_budget):
		var first:String=_recent.keys()[0]
		_limb-=_recent[first][1]
		_recent.erase(first)
	_recent[key]=[fields,byte_count]
	_limb+=byte_count
	stats.peak=maxi(stats.peak,_limb)


static func remember(key:String,rig:RefCounted) -> void:
	if not Thread.is_main_thread():return
	stats.built+=1
	var row:=freeze(rig)
	for i in 8:row[i]=row[i].duplicate()
	for i in [8,9]:
		for k in row[i].size():row[i][k]=row[i][k].duplicate()
	_remember(key,row,var_to_bytes(row).size())
	_remember("cols/"+str(rig._cols),[rig.indices.duplicate()],rig.indices.size()*4+64)


static func warm_index()->void:
	if _directory.is_empty() and Thread.is_main_thread() and Data.Pins.TABLES.has("geometry"):
		_directory=Data.table("geometry")


static func _find(key:String) -> Array:
	if _recent.has(key):
		var hit:Array=_recent[key]
		_recent.erase(key)
		_recent[key]=hit
		stats.memory+=1
		return hit[0]
	if _directory.is_empty():
		if not Data.Pins.TABLES.has("geometry"):return []
		_directory=Data.table("geometry")
	var pin:Array=_directory.get(key,[])
	if pin.is_empty():return []
	var path:=PathRoot.root().get_base_dir().path_join("WinglessMotion.wdb")
	if not FileAccess.file_exists(path):return []
	var handle:=FileAccess.open(path,FileAccess.READ)
	if not handle or int(pin[0])+int(pin[1])>handle.get_length() or int(pin[2])>4194304:return []
	handle.seek(int(pin[0]))
	var encoded:=handle.get_buffer(int(pin[1]))
	handle.close()
	if encoded.size()!=int(pin[1]) or Data.sha(encoded)!=pin[3]:return []
	var raw:=encoded.decompress(int(pin[2]),FileAccess.COMPRESSION_ZSTD)
	if raw.size()!=int(pin[2]):return []
	var fields:Variant=bytes_to_var(raw)
	if not fields is Array:return []
	stats.bank+=1
	_remember(key,fields,raw.size())
	return fields


static func fill(rig:RefCounted,key:String) -> bool:
	if not Thread.is_main_thread():return false
	var row:=_find(key)
	if row.size()!=10:return false
	var layout:=_find("cols/"+str(rig._cols))
	if layout.size()!=1 or row[0].size()!=rig._cols*58 or layout[0].size()!=(rig._cols-1)*57*6:return false
	rig.rest=row[0].duplicate()
	rig.uv=row[1].duplicate()
	rig.indices=layout[0].duplicate()
	rig._head=row[2].duplicate()
	rig._chest=row[3].duplicate()
	rig._lean=row[4].duplicate()
	rig._hands=row[5].duplicate()
	rig._ground=row[6].duplicate()
	rig._release=row[7].duplicate()
	_fill(rig._hair,row[8])
	_fill(rig._cloth,row[9])
	return true
