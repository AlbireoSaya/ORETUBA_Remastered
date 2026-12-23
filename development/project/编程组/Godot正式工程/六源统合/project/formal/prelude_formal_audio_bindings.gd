extends RefCounted
## Formal approved catalog bridge. Merely possessing a candidate manifest
## or original OGG bytes cannot create approval. Integrator must provide the
## independently reviewed manifest digest explicitly (never inferred).
const SCHEMA="prelude-approved-formal-audio-bindings/1"
const GRADES=["exact_complete_file_sha256","exact_vorbis_packets_excluding_comment_container","exact_vorbis_audio_setup_packets_equal_shape","exact_decoded_pcm_f32le","exact_decoded_pcm_float32_libsndfile"]
var bindings:Dictionary={}
var root:String=""
var media_resolver:=Callable()
var last_error:String=""
var uses_source_batch := false
func _sha(v:Variant)->bool:return v is String and v.length()==64 and v.is_valid_hex_number(false)
func _fail(why:String)->bool:
 bindings={};root="";last_error=why;return false
func configure(path:String,approved_digest:String,formal_media_root:String,program_sha:String,allowed_originals:Dictionary,resolver:=Callable(),source_batch:=false)->bool:
 bindings={};root="";last_error="";uses_source_batch=false
 if not _sha(approved_digest) or not FileAccess.file_exists(path) or FileAccess.get_sha256(path)!=approved_digest:return _fail("formal_audio_approved_manifest_digest_unbound")
 var data:Variant=JSON.parse_string(FileAccess.get_file_as_string(path))
 var approval := "source_batch_verified" if source_batch else "root_reviewed"
 if not data is Dictionary or data.get("schema")!=SCHEMA or data.get("approval")!=approval or data.get("source_program_sha256")!=program_sha or not data.get("bindings") is Array:return _fail("formal_audio_reviewed_manifest_schema")
 if source_batch and data.get("activation") != false:return _fail("formal_audio_source_batch_scope")
 for row:Variant in data.bindings:
  if not row is Dictionary or not _sha(row.get("source_original_sha256")) or not allowed_originals.has(row.source_original_sha256) or not _sha(row.get("catalog_byte_sha256")) or not row.get("canonical_id") is String or row.canonical_id!="file-sha256-"+row.catalog_byte_sha256 or row.get("content_grade") not in GRADES or bindings.has(row.source_original_sha256):return _fail("formal_audio_approved_binding_identity")
  if row.get("existing_approved_catalog_id")!=true and not _exact_source_batch_row(row,source_batch):return _fail("formal_audio_approved_binding_kind")
  bindings[row.source_original_sha256]=row.duplicate(true)
 root=formal_media_root.simplify_path()
 media_resolver=resolver
 uses_source_batch=source_batch
 return not root.is_empty()
func _exact_source_batch_row(row:Dictionary,source_batch:bool)->bool:
 return source_batch and row.get("existing_approved_catalog_id")==false and row.get("source_batch_candidate")==true \
  and row.source_original_sha256==row.catalog_byte_sha256 and row.get("content_grade")=="exact_complete_file_sha256"
func resolve(pin:Dictionary)->Dictionary:
 var row:Dictionary=bindings.get(pin.get("sha256",""),{})
 if row.is_empty():return {}
 var h:String=row.catalog_byte_sha256
 var relative:=h.left(2).path_join(h+".ogg")
 var p:String=media_resolver.call("res://media/"+relative) if media_resolver.is_valid() else root.path_join(relative)
 if not FileAccess.file_exists(p) or FileAccess.get_sha256(p)!=h:return {}
 return {"physical_path":p,"canonical_id":row.canonical_id,"catalog_byte_sha256":h,"source_original_sha256":row.source_original_sha256,"content_grade":row.content_grade}
