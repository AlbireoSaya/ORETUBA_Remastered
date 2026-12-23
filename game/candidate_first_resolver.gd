extends RefCounted
## The user-authorized candidate lane is separate from definitive library approval.
var rows:Dictionary={}
var package_path:String=""
var extracted_root:String=""
var enabled:=false
var last_hold:String=""
var cache:Dictionary={}
const ManifestSha="383104c8135e6c3833421b79796063c1f98c5be8058bda4f518a0a0611f491eb"
func _digest(b:PackedByteArray)->String:
	var h:=HashingContext.new()
	h.start(HashingContext.HASH_SHA256)
	h.update(b)
	return h.finish().hex_encode()
func _v(a:Array)->Vector2:
	return Vector2(float(a[0]),float(a[1]))
func _configure_manifest(manifest_path:String)->bool:
	enabled=false
	rows.clear()
	cache.clear()
	package_path=""
	extracted_root=""
	if FileAccess.get_sha256(manifest_path)!=ManifestSha:return false
	var m:Variant=JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if not m is Dictionary or m.get("schema")!="prelude-approved-candidate-resolver/1" or m.get("activation")!=false:return false
	for row:Dictionary in m.rows:
		if row.activation!=false or rows.has(row.asset_key):return false
		rows[row.asset_key]=row
	enabled=rows.size()==73
	return enabled
func configure(manifest_path:String,zip_path:String)->bool:
	if not _configure_manifest(manifest_path):return false
	var m:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if FileAccess.get_sha256(zip_path)!=m.package_sha256:
		enabled=false
		return false
	package_path=zip_path
	return true
func configure_extracted(manifest_path:String,returned_materials_root:String)->bool:
	if not _configure_manifest(manifest_path):return false
	if not DirAccess.dir_exists_absolute(returned_materials_root):
		enabled=false
		return false
	extracted_root=returned_materials_root
	return true
func _physical(key:String)->Dictionary:
	if not enabled or not rows.has(key):return {}
	if cache.has(key):return cache[key]
	var r:Dictionary=rows[key]
	var b:PackedByteArray
	var member:String=r.package_member
	if not member.begins_with("素材/") or member.contains("..") or member.contains("\\"):return {}
	if not extracted_root.is_empty():
		var physical:=extracted_root.path_join(member)
		if not FileAccess.file_exists(physical):return {}
		b=FileAccess.get_file_as_bytes(physical)
	else:
		var zip:=ZIPReader.new()
		if zip.open(package_path)!=OK:return {}
		b=zip.read_file(member)
		zip.close()
	if _digest(b)!=r.file_sha256:return {}
	var img:=Image.new()
	if img.load_png_from_buffer(b)!=OK:return {}
	img.convert(Image.FORMAT_RGBA8)
	var g:Dictionary=r.descriptor_candidate.geometry
	if Vector2(img.get_size())!=_v(g.raster_size) or _digest(img.get_data())!=r.rgba8_sha256:return {}
	var v:Dictionary={"texture":ImageTexture.create_from_image(img),"asset_key":key,"origin":_v(g.native_origin),"size":_v(g.native_size),"raster_size":_v(g.raster_size),"media_fidelity":"candidate_hd_unapproved" if r.status=="new_hd_candidate_unapproved" else "exact_catalog_texture_binding_held","sha256":r.file_sha256,"activation":false}
	if cache.size()>=8:cache.erase(cache.keys()[0])
	cache[key]=v
	return v
func inspect_texture(key:String,explicit_qa:bool)->Dictionary:
	# This function is for actual physical decoding only, not source-call admission.
	return _physical(key) if explicit_qa else {}
func resolve_scene_asset(key:String,scene:String,pc:int,raw_sha:String,source_sha:String,explicit_candidate:bool)->Dictionary:
	last_hold=""
	if not explicit_candidate or not enabled:last_hold="candidate_mode_not_explicit";return {}
	if not rows.has(key):last_hold="candidate_asset_missing";return {}
	var r:Dictionary=rows[key]
	if r.status!="new_hd_candidate_unapproved":last_hold="catalog_texture_call_binding_held";return {}
	for pin:Dictionary in r.source_calls:
		if pin.scene==scene and int(pin.pc)==pc and pin.raw_sha256==raw_sha and pin.source_sha256==source_sha:
			var v:=_physical(key)
			if v.is_empty():last_hold="candidate_physical_verification_failed"
			return v
	last_hold="exact_source_call_not_pinned"
	return {}
