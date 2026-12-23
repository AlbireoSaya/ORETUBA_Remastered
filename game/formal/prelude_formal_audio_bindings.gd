extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## Formal approved catalog bridge. Merely possessing a candidate manifest
## or original OGG bytes cannot create approval. Integrator must provide the
## independently reviewed manifest digest explicitly (never inferred).
const StaticCatalog=preload("res://formal/prelude_audio_catalog.gd")
const SCHEMA="prelude-approved-formal-audio-bindings/1"
const GRADES=["exact_complete_file_sha256","exact_vorbis_packets_excluding_comment_container","exact_vorbis_audio_setup_packets_equal_shape","exact_decoded_pcm_f32le","exact_decoded_pcm_float32_libsndfile"]
var _reader:Variant
var bindings:Dictionary={}:
 get:
  if _reader!=null:return _reader.materialize(true)
  return bindings
 set(value):
  _reader=null
  bindings=value
var root:String=""
var media_resolver:=Callable()
var last_error:String=""
var uses_source_batch := false
var catalog_used := false
func _sha(v:Variant)->bool:return v is String and v.length()==64 and v.is_valid_hex_number(false)
func _fail(why:String)->bool:
 bindings={};root="";last_error=why;return false
func configure(path:String,approved_digest:String,formal_media_root:String,program_sha:String,allowed_originals:Dictionary,resolver:=Callable(),source_batch:=false,catalog_root:= "")->bool:
 bindings={};root="";last_error="";uses_source_batch=false;catalog_used=false
 if not _sha(approved_digest) or not FastSound.exists(path) or FastSound.hash_file(path)!=approved_digest:return _fail("formal_audio_approved_manifest_digest_unbound")
 var baked:Variant=StaticCatalog.binding_manifest(catalog_root,program_sha,approved_digest,source_batch)
 if baked!=null:
  catalog_used=_bind_manifest(baked,program_sha,allowed_originals,source_batch)
 if not catalog_used:
  last_error=""
  var data:Variant=JSON.parse_string(FileAccess.get_file_as_string(path))
  if not _bind_manifest(data,program_sha,allowed_originals,source_batch):return false
 root=formal_media_root.simplify_path()
 media_resolver=resolver
 uses_source_batch=source_batch
 return not root.is_empty()

func _bind_manifest(data:Variant,program_sha:String,allowed_originals:Dictionary,source_batch:bool)->bool:
 var approval := "source_batch_verified" if source_batch else "root_reviewed"
 if not data is Dictionary or data.get("schema")!=SCHEMA or data.get("approval")!=approval or data.get("source_program_sha256")!=program_sha or not data.get("bindings") is Array:return _fail("formal_audio_reviewed_manifest_schema")
 if source_batch and data.get("activation") != false:return _fail("formal_audio_source_batch_scope")
 for row:Variant in data.bindings:
  if not row is Dictionary or not _sha(row.get("source_original_sha256")) or not allowed_originals.has(row.source_original_sha256) or not _sha(row.get("catalog_byte_sha256")) or not row.get("canonical_id") is String or row.canonical_id!="file-sha256-"+row.catalog_byte_sha256 or row.get("content_grade") not in GRADES or bindings.has(row.source_original_sha256):return _fail("formal_audio_approved_binding_identity")
  if row.get("existing_approved_catalog_id")!=true and not _exact_source_batch_row(row,source_batch):return _fail("formal_audio_approved_binding_kind")
  bindings[row.source_original_sha256]=row.duplicate(true)
 return true
func _exact_source_batch_row(row:Dictionary,source_batch:bool)->bool:
 return source_batch and row.get("existing_approved_catalog_id")==false and row.get("source_batch_candidate")==true \
  and row.source_original_sha256==row.catalog_byte_sha256 and row.get("content_grade")=="exact_complete_file_sha256"
func resolve(pin:Dictionary)->Dictionary:
 var key:Variant=pin.get("sha256","")
 var row:Dictionary=_reader.lookup(true,key) if _reader!=null else bindings.get(key,{})
 if row.is_empty():return {}
 var h:String=row.catalog_byte_sha256
 var relative:=h.left(2).path_join(h+".ogg")
 var p:String=media_resolver.call("res://media/"+relative) if media_resolver.is_valid() else root.path_join(relative)
 if not FastSound.exists(p) or FastSound.hash_file(p)!=h:return {}
 return {"physical_path":p,"canonical_id":row.canonical_id,"catalog_byte_sha256":h,"source_original_sha256":row.source_original_sha256,"content_grade":row.content_grade}
