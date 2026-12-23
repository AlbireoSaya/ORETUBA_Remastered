extends SceneTree
## Isolated image verification. Never modify a sidecar or a player profile.
const Catalog := preload("res://formal/presentation_catalog.gd")
const Data := preload("res://formal/data_paths.gd")
const Resolver := preload("res://formal/chapter_missing_pictures.gd")
const Recipes := preload("res://formal/chapter_picture_recipes.gd")

var errors: Array[String]=[]
var rasters := []
var rejected := 0


func check(ok: bool, label: String) -> void:
	if not ok:
		errors.append(label)


func reject(catalog, desc: Dictionary, label: String) -> void:
	if Resolver.texture(catalog,desc) == null and catalog.texture(desc) == null:
		rejected+=1
	else:
		errors.append(label)


func record(image: Texture2D) -> String:
	if image==null:
		return ""
	var data := image.get_image()
	data.convert(Image.FORMAT_RGBA8)
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(data.get_data())
	return context.finish().hex_encode()


func _initialize() -> void:
	var user := ProjectSettings.globalize_path("user://").replace("\\","/")
	if DisplayServer.get_name()!="headless" or not user.contains("/翼重制攻坚-20261212/chapters/light/"):
		quit(2)
		return
	run.call_deferred()


func run() -> void:
	var catalog = Catalog.prepare_private(Data.root())
	check(catalog.error.is_empty() and catalog.picture_library_status()=="active", "library")
	var example: Dictionary
	for uri: String in Recipes.BY_URI:
		for row: Dictionary in Recipes.BY_URI[uri]:
			var asset: Dictionary=row.asset
			var raw:=Resolver.texture(catalog,asset)
			var current: Texture2D=catalog.texture(asset)
			var key := uri.get_file().get_basename()
			var size: Array=asset.geometry.raster_size
			check(raw!=null and current!=null and raw.get_size()==Vector2(size[0],size[1]) and raw.get_size()==current.get_size(),key)
			rasters.append({"sha":key, "tone":asset.get("ot_portrait_effect_word",0), "raw":record(raw),"final":record(current)})
			var fake: Dictionary=asset.duplicate(true)
			fake.geometry.native_bindings.elg_offset_y+=1
			reject(catalog,fake,"native "+key)
			fake=asset.duplicate(true)
			fake.geometry.raster_size[0]+=1
			reject(catalog,fake,"size "+key)
			fake=asset.duplicate(true)
			fake.geometry.native_origin[1]=str(fake.geometry.native_origin[1])
			reject(catalog,fake,"type "+key)
			reject(catalog,asset.merged({"source":"OTR"}),"source "+key)
			reject(catalog,asset.merged({"operation":"source_over"},true),"composition "+key)
			reject(catalog,asset.merged({"ot_portrait_effect_word":99},true),"tone "+key)
			if asset.files.has("patch"):
				example=row
				fake=asset.duplicate(true)
				fake.geometry.patch_rect[0]+=1
				reject(catalog,fake,"rect "+key)
				fake=asset.duplicate(true)
				fake.files.patch=asset.files.base
				reject(catalog,fake,"pair "+key)
				fake=asset.duplicate(true)
				fake.files.erase("patch")
				reject(catalog,fake,"missing-patch "+key)
			if asset.has("asset_key"):
				reject(catalog,asset.merged({"asset_key":"OT:PIC.LPK/bg00.elg"},true),"wrong key "+key)
	var sandbox := ProjectSettings.globalize_path("user://bad-catalog")
	var folder := sandbox.path_join("chapter-entry/pictures")
	check(DirAccess.make_dir_recursive_absolute(folder)==OK,"scratch")
	var base: String=example.parts.base.sha+".png"
	var patch: String=example.parts.patch.sha+".png"
	var normal: String=catalog.root.path_join("chapter-entry/pictures")
	catalog.root=sandbox
	reject(catalog,example.asset,"missing file")
	# Same path, length and PNG dimensions, one bit altered. The digest must fail.
	var damaged := FileAccess.get_file_as_bytes(normal.path_join(base))
	damaged[damaged.size()/2] ^= 1
	var out := FileAccess.open(folder.path_join(base),FileAccess.WRITE)
	out.store_buffer(damaged)
	out.close()
	check(DirAccess.copy_absolute(normal.path_join(patch),folder.path_join(patch))==OK,"fixture")
	reject(catalog,example.asset,"corrupt base")
	check(DirAccess.copy_absolute(normal.path_join(base),folder.path_join(base))==OK,"fixture repaired")
	damaged=FileAccess.get_file_as_bytes(normal.path_join(patch))
	damaged[damaged.size()/2] ^= 1
	out=FileAccess.open(folder.path_join(patch),FileAccess.WRITE)
	out.store_buffer(damaged)
	out.close()
	reject(catalog,example.asset,"corrupt patch")
	check(DirAccess.copy_absolute(normal.path_join(patch),folder.path_join(patch))==OK,"fixture repaired patch")
	check(catalog.texture(example.asset)!=null,"authentic copy")
	var evidence := {"rasters":rasters, "rejected":rejected, "errors":errors}
	out=FileAccess.open(Data.root().get_base_dir().path_join("matrix.json"),FileAccess.WRITE)
	out.store_line(JSON.stringify(evidence,"\t"))
	out.close()
	print("MATRIX rasters=",rasters.size()," rejected=",rejected," errors=",errors)
	quit(0 if errors.is_empty() and rasters.size()==40 else 4)
