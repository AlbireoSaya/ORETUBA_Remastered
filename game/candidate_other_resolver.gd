extends RefCounted
## Candidate-only physical resolver. Never changes a formal library table.
## Source authority remains the verified host: pass only the current actually
## reached source PC after branch/visit admission, not a lexical replay scan.
const ManifestSha="73374612bc81a9888435c742140355f5821137be122ecf67d26926fbfd0a2d34"
var rows:Dictionary={}
var package_path:String=""
var directory_mode:=false
var enabled:=false
var last_hold:String=""
var cache:Dictionary={}
func _digest(b:PackedByteArray)->String:
 var h:=HashingContext.new();h.start(HashingContext.HASH_SHA256);h.update(b);return h.finish().hex_encode()
func _v(a:Array)->Vector2:
 return Vector2(float(a[0]),float(a[1]))
func _safe_member(path:String)->bool:
 return not path.is_empty() and not path.is_absolute_path() and not path.contains("\\") and not path.contains(":") and not ".." in path.split("/") and not "." in path.split("/") and path.get_extension().to_lower()=="png"
func configure(manifest_path:String,zip_or_returned_materials_root:String)->bool:
 enabled=false
 rows.clear();cache.clear()
 if FileAccess.get_sha256(manifest_path)!=ManifestSha:return false
 var m:Variant=JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
 if not m is Dictionary or m.get("schema")!="prelude-approved-candidate-resolver/1" or m.get("scope")!="other_art_138" or m.get("activation")!=false:return false
 var source_path:=ProjectSettings.globalize_path(zip_or_returned_materials_root)
 directory_mode=DirAccess.dir_exists_absolute(source_path)
 if not directory_mode and FileAccess.get_sha256(source_path)!=m.package_sha256:return false
 for r:Dictionary in m.rows:
  if r.activation!=false or r.formal_canonical_id!=null or rows.has(r.asset_key) or not _safe_member(r.package_member):return false
  if r.package_extracted_relative!=r.package_member or r.proposed_relative_path!="returned-materials/"+r.package_member:return false
  rows[r.asset_key]=r
 package_path=source_path
 enabled=rows.size()==138
 return enabled
func _physical(key:String)->Dictionary:
 if not enabled or not rows.has(key):return {}
 if cache.has(key):return cache[key]
 var r:Dictionary=rows[key]
 var b:PackedByteArray
 if directory_mode:
  var path:=package_path.path_join(r.package_member)
  if not FileAccess.file_exists(path):return {}
  b=FileAccess.get_file_as_bytes(path)
 else:
  var zip:=ZIPReader.new()
  if zip.open(package_path)!=OK:return {}
  b=zip.read_file(r.package_member);zip.close()
 if b.size()!=int(r.bytes) or _digest(b)!=r.file_sha256:return {}
 var img:=Image.new()
 if img.load_png_from_buffer(b)!=OK:return {}
 img.convert(Image.FORMAT_RGBA8)
 var g:Dictionary=r.descriptor_candidate.geometry
 if Vector2(img.get_size())!=_v(g.raster_size) or _digest(img.get_data())!=r.rgba8_sha256:return {}
 if _v(g.raster_size)!=_v(g.native_size)*2.0:return {}
 var v:Dictionary={"texture":ImageTexture.create_from_image(img),"asset_key":key,"origin":_v(g.native_origin),"size":_v(g.native_size),"raster_size":_v(g.raster_size),"media_fidelity":"candidate_hd_unapproved" if r.status=="new_hd_candidate_unapproved" else "manual_UI_review_only","candidate_physical_id":r.physical_candidate_id,"sha256":r.file_sha256,"activation":false}
 if cache.size()>=8:cache.erase(cache.keys()[0])
 cache[key]=v
 return v
func inspect_texture(key:String,explicit_qa:bool)->Dictionary:
 last_hold=""
 if not explicit_qa or not enabled:last_hold="candidate_mode_not_explicit";return {}
 if not rows.has(key):last_hold="candidate_asset_missing";return {}
 if rows[key].status!="new_hd_candidate_unapproved":last_hold="manual_UI_review_held";return {}
 return _physical(key)
func inspect_flagged_texture(key:String,explicit_manual_qa:bool)->Dictionary:
 # Separate manual visual inspection only. Never accepted as source use.
 if not explicit_manual_qa or not enabled or not rows.has(key) or rows[key].status!="manual_visual_UI_hold":return {}
 return _physical(key)
func resolve_scene_asset(key:String,scene:String,pc:int,raw_sha:String,source_sha:String,explicit_candidate:bool,source_program_sha:String="")->Dictionary:
 last_hold=""
 if not explicit_candidate or not enabled:last_hold="candidate_mode_not_explicit";return {}
 if not rows.has(key):last_hold="candidate_asset_missing";return {}
 var r:Dictionary=rows[key]
 if r.status!="new_hd_candidate_unapproved":last_hold="manual_UI_review_held";return {}
 if source_program_sha.is_empty():last_hold="actual_source_program_pin_required";return {}
 for pin:Dictionary in r.source_calls:
  if pin.scene==scene and int(pin.pc)==pc and pin.raw_sha256==raw_sha and pin.source_sha256==source_sha and pin.source_program_sha256==source_program_sha:
   var v:=_physical(key)
   if v.is_empty():last_hold="candidate_physical_verification_failed"
   return v
 last_hold="exact_source_call_not_pinned"
 return {}
