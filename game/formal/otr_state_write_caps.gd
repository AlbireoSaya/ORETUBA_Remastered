extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const FILE := "presentation-otr-source-state-writes-v1.json"
const SHA := "ddb2a800dd5d0c18d68adfd85a2fe5133e01b47cff620757d7703a5cd3af07ab"
var rows:Dictionary={}
var last_error:=""
func _hash(b:PackedByteArray)->String:
 var h=HashingContext.new();h.start(HashingContext.HASH_SHA256);h.update(b);return h.finish().hex_encode()
func _bad(reason:String)->bool:
 last_error=reason;rows={};return false
func configure(root:String,manifest:Dictionary)->bool:
 rows={};last_error=""
 var path:=root.path_join(FILE)
 if not FastArchive.file_exists(path):return true
 if FastArchive.get_sha256(path)!=SHA:return _bad("otr_state_raw_capability_pin_invalid")
 var doc:Variant=JSON.parse_string(FastArchive.get_file_as_string(path))
 if not doc is Dictionary or doc.get("schema")!="wingless-otr-source-state-write/1"or doc.get("scene_tree_sha256")!=manifest.get("scene_tree_sha256")or not doc.get("rows")is Array or doc.rows.size()!=57:return _bad("otr_state_capability_table_invalid")
 var pins:Dictionary={}
 var verified:Dictionary={}
 for s:Dictionary in manifest.scenes:
  if s.get("source")=="OTR":pins[s.scene]=s.sha256
 for r:Dictionary in doc.rows:
  if r.get("source")!="OTR"or r.get("scene_sha256")!=pins.get(r.scene)or rows.has(r.id)or r.get("persistent_profile_permission")!=false or r.get("source_condition",{}).get("kind")!="always"or r.get("source_write",{}).get("bank")!="G0"or r.source_write.get("element_index")!=0 or r.source_write.get("value_u32")!=1:return _bad("otr_state_capability_source_scope_invalid")
  var src:=root.path_join("otr-donors").path_join(r.scene)
  if not verified.has(src):
   if not FastArchive.file_exists(src):return _bad("otr_state_capability_donor_missing")
   var packet:=FastArchive.get_file_as_bytes(src)
   if packet.is_empty():return _bad("otr_state_capability_donor_missing")
   verified[src]=[FastArchive.Data.sha(packet),packet]
  if verified[src][0]!=r.source_sha256:return _bad("otr_state_capability_donor_missing")
  var raw:PackedByteArray=verified[src][1];var s:Dictionary=r.origin_site;var b:=raw.slice(int(s.offset),int(s.end));var w:PackedByteArray=r.raw_expression_wire.hex_decode()
  if b.hex_encode()!=r.source_record_hex or _hash(b)!=s.record_sha256 or w.size()!=40 or w.decode_u32(4)!=31 or w.decode_u32(8)!=1 or w.decode_u32(32)!=int(r.source_write.index)or w.decode_u32(36)!=0:return _bad("otr_state_capability_direct_native_word_invalid")
  rows[r.id]=r
 return true
func pin_action(source:Dictionary,step:Dictionary)->Dictionary:
 var id:=str(step.get("id",""));var row:Dictionary=rows.get(id,{})
 if row.is_empty()or source.get("source")!="OTR"or source.get("scene")!=row.scene or source.get("step")!=id or step.get("verified_source_cue")!=true or step.get("command")!="otr.source_state_write"or step.get("wait")!="none"or step.get("args")!=row.args or step.get("origin",{}).get("site")!=row.origin_site:return {}
 return row
func apply(source:Dictionary,step:Dictionary,state:Dictionary,actual_owner:Dictionary,actual_previous:Dictionary)->Dictionary:
 var row:=pin_action(source,step)
 if row.is_empty()or actual_owner.get("epoch")!=source.get("epoch")or actual_owner.get("visit_id")!=source.get("visit_id")or actual_owner.get("scene")!=source.scene or actual_previous!={"source":"OTR","scene":source.scene,"step":row.args.source_predecessor,"epoch":source.epoch,"visit_id":source.visit_id}:return {"ok":false,"status":"otr_state_actual_source_path_not_admitted"}
 var r:Dictionary=state.get("otr",{});var accepted:Dictionary=r.get("r_01d",{});var owner:Variant=r.get("owner")
 if not owner is String or owner.is_empty()or actual_owner.get("source_owner")!=owner or accepted.get("epoch")!=source.epoch or accepted.get("accepted")!=true or accepted.get("r_owner")!=owner or not r.get("flags")is Dictionary:return {"ok":false,"status":"otr_state_actual_Aya_owner_unverified"}
 var next:=state.duplicate(true);var key:=str(int(row.source_write.index));var before:Variant=next.otr.flags.get(key);next.otr.flags[key]=int(row.source_write.value_u32)
 return {"ok":true,"status":"otr_native_source_runtime_word_written","state":next,"receipt":{"id":row.id,"source_pc":row.origin_site.offset,"source_index":int(key),"before":before,"after":next.otr.flags[key],"epoch":source.epoch,"visit_id":source.visit_id,"source_owner":owner,"persistent_profile":false}}
