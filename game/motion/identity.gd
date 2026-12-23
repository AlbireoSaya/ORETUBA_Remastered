extends RefCounted
const Profiles:=preload("res://fast/portraits.gd")
## Resolve only an already dispatched and drawable portrait. This table cannot authorize a load.
const Store := preload("res://formal/unified_picture_store.gd")
const Product := preload("res://formal/aki02_product_actor.gd")
const Saves := preload("res://formal/otr_pc_portrait_bindings.gd")
const Miy := preload("res://formal/miy_native_policy.gd")
const ROOT := "res://motion/identity/"
static var _index := {}
static var _started := false
static var _chapters := {}
static var _sites := {}


static func _read(name: String) -> Dictionary:
	if name.is_empty() or name.get_file() != name:
		return {}
	if name.begins_with("profile-") or name.begins_with("source-"):
		return Profiles.full(name)
	var path := ROOT + name + ".json"
	if not FileAccess.file_exists(path):
		return {}
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return data if data is Dictionary else {}


static func _ready_index() -> bool:
	if not _started:
		_started = true
		_index = _read("index")
	return _index.get("schema") == 1


static func _cached(cache: Dictionary, key: String, file: String, capacity: int) -> Dictionary:
	if not cache.has(key):
		if cache.size() >= capacity:
			cache.erase(cache.keys()[0])
		cache[key] = _read(file)
	return cache[key]


static func _chapter(source: String) -> Dictionary:
	if not _ready_index():
		return {}
	var path: String = _index.get("chapters",{}).get(source,"")
	return {} if path.is_empty() else _cached(_chapters,source,path,2)


static func by_id(id: String) -> Dictionary:
	if not _ready_index():
		return {}
	var canonical: String = _index.get("aliases",{}).get(id,id)
	var actor: String = _index.get("actors",{}).get(canonical,"")
	if actor.is_empty():
		return {}
	var item: Variant = Profiles.record("profile-"+actor,canonical)
	if not item is Dictionary or item.get("eligible") != true or item.get("id") != canonical or item.get("actor_id") != actor:
		return {}
	return item


static func profile(id: String) -> Dictionary:
	var item := by_id(id)
	if not item.get("body") is Dictionary or not item.get("facial") is Dictionary:
		return {}
	return item


static func _site(source: String, scene: String, page: Dictionary) -> Dictionary:
	var tag := JSON.stringify([source,scene])
	if _sites.has(tag):
		return _sites[tag]
	var rows: Variant = page.get("scenes",{}).get(scene)
	if not rows is Array:
		return {}
	var result := {}
	var views: Array = page.get("views",[])
	for compact: Array in rows:
		if compact.size() != 4:
			return {}
		var index := int(compact[3])
		if index < 0 or index >= views.size():
			return {}
		var view: Array = views[index]
		if view.size() != 14:
			return {}
		var key := Store.request_key({"source":source,"scene":scene,"asset_key":view[1],
			"site":compact[0],"use_id":compact[1],"role":compact[2]})
		if key.is_empty() or result.has(key):
			return {}
		result[key] = view
	if _sites.size() >= 4:
		_sites.erase(_sites.keys()[0])
	_sites[tag] = result
	return result


static func _unpack(asset: Dictionary) -> Dictionary:
	for field: String in ["image_selection_request","request"]:
		if asset.has(field):
			return asset[field] if asset[field] is Dictionary else {}
	if asset.has("source_bookmark_picture"):
		var bookmark: Variant = asset.source_bookmark_picture
		return bookmark.request if bookmark is Dictionary and bookmark.get("request") is Dictionary else {}
	if asset.has("np_original_expression_request"):
		var marker: Variant = asset.np_original_expression_request
		if not marker is Dictionary or marker.get("source","NP") != "NP":
			return {}
		return marker.merged({"source":"NP"})
	if asset.get("scoped_pc_portrait") is Dictionary:
		var proof: Dictionary = asset.scoped_pc_portrait
		return proof.request if proof.get("request") is Dictionary else {}
	if asset.get("files") is Dictionary:
		if asset.has(Saves.BAN_BOOKMARK_VIEW):
			return Saves.bookmark_view(asset)
		if asset.has(Saves.OTR_BOOKMARK_VIEW):
			return Saves.otr_bookmark_view(asset)
		var old: Variant = asset.get("pc_restored_miy_view")
		if old is Dictionary and Miy.may_use(old,str(asset.files.get("main","")).get_file().get_basename()):
			return old
	if asset.has_all(["source","scene","site","role","asset_key"]):
		return asset
	return {}


static func _fits(size: Array, rendered: Vector2i) -> bool:
	return size.size() == 2 and size[0] > 0 and size[1] > 0 and (rendered == Vector2i.ZERO or rendered == Vector2i(int(size[0]),int(size[1])))


static func _legacy(asset: Dictionary, rendered: Vector2i, context: Dictionary) -> Dictionary:
	# An unknown or failed explicit request must never fall through to a file match.
	for marker: String in ["source","scene","role","site","use_id","asset_key","image_selection_request",
			"request","source_bookmark_picture","np_original_expression_request","scoped_pc_portrait",
			Saves.BAN_BOOKMARK_VIEW,Saves.OTR_BOOKMARK_VIEW,"pc_restored_miy_view"]:
		if asset.has(marker):
			return {}
	var source := str(context.get("source",""))
	var scene := str(context.get("scene",""))
	var chapter:String=_index.get("chapters",{}).get(source,"")
	if chapter.is_empty() or scene.is_empty() or context.get("step") == null or asset.get("runtime_binding") != null:
		return {}
	var geometry: Variant = asset.get("geometry")
	var files: Variant = asset.get("files")
	if not geometry is Dictionary or not files is Dictionary:
		return {}
	var id := ""
	var kind := "legacy_file"
	if asset.has(Product.MARKER):
		if not Product.valid_recipe(asset):
			return {}
		var proof: Dictionary = asset[Product.MARKER]
		var tag := JSON.stringify([proof.scene,proof.step,proof.product_asset])
		var product: Array = Profiles.legacy(chapter,true,tag)
		if product.size() != 4 or product[1] != proof or product[2] != files or product[3] != geometry:
			return {}
		if scene != proof.scene:
			var carry := false
			for target: Dictionary in proof.get("saved_carry",[]):
				if scene == target.get("scene") and context.step in target.get("steps",[]):
					carry = true
			if not carry:
				return {}
		id = product[0]
		kind = "legacy_aki02"
	else:
		if asset.get("operation") != "file" or files.size() != 1 or geometry.size() != 1:
			return {}
		id = _index.get("art",{}).get(files.get("main"),"")
		if id.is_empty() or id not in Profiles.legacy(chapter,false,scene):
			return {}
	var row := profile(id)
	var size: Array = row.get("size",[])
	if not Product.same_numbers(geometry.get("raster_size"),size) or not _fits(size,rendered):
		return {}
	return _describe(row,source,[id,"",size,[1,1,0,0],[],[],kind,size,[0,0,size[0],size[1]],[1,1,0,0],"stage",false,null,null])


static func _describe(record: Dictionary, source: String, view: Array) -> Dictionary:
	var data := record.duplicate()
	data["source"] = source
	data["asset_key"] = view[1]
	data["size"] = view[2]
	data["transform"] = view[3]
	data["native_size"] = view[4]
	data["native_origin"] = view[5]
	data["view"] = {"kind":view[6],"master_size":view[7],"rect":view[8]}
	data["master_transform"] = view[9]
	data["origin_basis"] = view[10]
	data["face_only"] = view[11]
	data["image_size"] = record.get("size",[])
	return data


static func resolve(asset: Dictionary, rendered_size: Vector2i = Vector2i.ZERO, context: Dictionary = {}) -> Dictionary:
	if asset.is_empty() or not _ready_index():
		return {}
	var q := _unpack(asset)
	if q.is_empty():
		return _legacy(asset,rendered_size,context)
	if not q.has("use_id"):
		return {}
	var key := Store.request_key(q)
	if key.is_empty() or asset.get("asset_key",q.asset_key) != q.asset_key:
		return {}
	var source: String = q.source
	if not context.is_empty() and context.get("source") != source:
		return {}
	var rows := _page_site(source,q.scene)
	var view: Array = rows.get(key,[])
	if view.size() != 14 or not _fits(view[2],rendered_size):
		return {}
	if asset.has("scoped_pc_portrait"):
		var proof: Variant = asset.scoped_pc_portrait
		if not proof is Dictionary or view[6] != "pc_r16" or view[12] != proof.get("recipe") or view[13] != proof.get("original_sha256"):
			return {}
		if not proof.get("request") is Dictionary or Store.request_key(proof.request) != key:
			return {}
		if not Product.same_numbers(proof.get("native_size"),view[4]) or not Product.same_numbers(proof.get("native_origin"),view[5]):
			return {}
	if view[11]:
		return {"id":view[0],"source":source,"face_only":true,"size":view[2],"eligible":false}
	var record := profile(view[0])
	if record.is_empty():
		return {}
	return _describe(record,source,view)


static func _page_site(source:String,scene:String)->Dictionary:
	var tag:=JSON.stringify([source,scene])
	if _sites.has(tag):return _sites[tag]
	var name:String=_index.get("chapters",{}).get(source,"")
	if name.is_empty():return {}
	return _site(source,scene,Profiles.select_scene(name,scene))
