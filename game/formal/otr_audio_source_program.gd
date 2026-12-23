extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## Immutable reviewed TOB sites, source-specific runtime settings/ownership.
const FILE="presentation-otr-audio-source-program-v1.json"
const SHA="f5f761e63d31ab295df3529e3eff9818d6cdd315d26d588f029047db653b0198"
const TREE="33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
const SCHEMA="wingless-otr-audio-source-program/1"
const OPS={"op116":"otr_bgm_request","op117":"otr_bgm_fade_wait","op119":"otr_se_request","op121":"otr_se_fade_stop","op122":"otr_se_clear_active","op125":"otr_se_wait"}
var rows:Dictionary={}
var last_error:=""
func _fail(s:String)->bool:
 rows={};last_error=s;return false
func _hash(b:PackedByteArray)->String:
 var h=HashingContext.new();h.start(HashingContext.HASH_SHA256);h.update(b);return h.finish().hex_encode()
func configure(root:String,manifest:Dictionary)->bool:
 rows={};last_error=""
 var p=root.path_join(FILE)
 if not FastArchive.file_exists(p):return true # optional, closed
 if FastArchive.get_sha256(p)!=SHA or manifest.get("scene_tree_sha256")!=TREE:return _fail("otr_audio_program_identity")
 var d:Variant=JSON.parse_string(FastArchive.get_file_as_string(p))
 if not d is Dictionary or d.get("schema")!=SCHEMA or d.get("scene_tree_sha256")!=TREE or not d.get("rows") is Array or d.rows.size()!=680:return _fail("otr_audio_program_schema")
 var pins:Dictionary={}
 for s:Dictionary in manifest.get("scenes",[]):
  if s.get("source")=="OTR":pins[s.scene]=s.sha256
 for r:Variant in d.rows:
  if not r is Dictionary or r.get("source")!="OTR" or pins.get(r.get("scene"))!=r.get("scene_sha256") or not r.get("origin_site") is Dictionary or not r.get("raw_hex") is String:return _fail("otr_audio_scene_unpinned")
  var q:Dictionary=r.origin_site
  if q.get("coordinate")!="TOB_FILE" or r.get("id")!="otr-source:%s:%d"%[r.scene,int(q.start)] or rows.has(r.id) or OPS.get(q.native)!=r.get("method") or r.get("condition",{}).get("kind")!="always":return _fail("otr_audio_site_unpinned")
  var raw:PackedByteArray=r.raw_hex.hex_decode()
  if raw.size()!=int(q.end)-int(q.start) or _hash(raw)!=q.sha256:return _fail("otr_audio_raw_record_mismatch")
  if not r.get("source_operand_values") is Array or not r.get("media") is Array:return _fail("otr_audio_operands")
  for m:Dictionary in r.media:
   if not m.get("path") is String or not m.path.begins_with("res://media/") or m.path.contains("..") or not m.path.ends_with(".ogg") or m.path.get_file().get_basename()!=m.get("sha256") or not m.get("use_id") is float and not m.get("use_id") is int:return _fail("otr_audio_media_identity")
  rows[r.id]=r
 return true
func lookup(id:String)->Dictionary:
 return rows.get(id,{}).duplicate(true)
