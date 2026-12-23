extends RefCounted
## A small index of the exact source steps referenced by the route map.
## It does not contain a previous user's options or chosen branches.
## All graph checks, translations, conditions and target checks stay live.
const Data:=preload("res://fast/data.gd")
const PIN:=@PIN@
static var _items:=_read()


static func _read()->Dictionary:
	var bytes:=Data.bounded("res://fast/menu.bin",PIN[0],PIN[1])
	if bytes.is_empty() or PIN[2]<1 or PIN[2]>2097152:return {}
	var buf:=bytes.decompress(PIN[2],FileAccess.COMPRESSION_ZSTD)
	if buf.size()!=PIN[2] or Data.sha(buf)!=PIN[3]:return {}
	var x:Variant=bytes_to_var(buf)
	if not x is Dictionary or x.size()!=PIN[4]:return {}
	x.make_read_only()
	return x


static func find(store:RefCounted,source:String,scene:String,id:String)->Dictionary:
	var key:=source+":"+scene+"@"+id
	var item:Array=_items.get(key,[])
	if item.size()!=2 or store.get_script().resource_path!="res://formal/vendor/execution_store.gd":return {}
	var entry:Dictionary=store._scene_files.get(source,{}).get(scene,{})
	if entry.get("sha256")!=item[0] or not entry.get("file") is String or item[1].get("id")!=id:return {}
	var path:String=store._pack_root.path_join(entry.file)
	# Overrides take the regular loader. For a packed scene, document_sha
	# authenticates the current compressed record before returning the key.
	if FileAccess.file_exists(path) or Data.document_sha(path)!=item[0]:return {}
	store.last_error=""
	return item[1].duplicate(true)
