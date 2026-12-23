extends RefCounted
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")
const FILE="presentation-otv-cg-program-v1.json"
const KEY="otv_cg_flags"
var _pins:Dictionary={}
var _flags:Dictionary={}
var last_error:=""
func configure(root:String,manifest:Dictionary,sha:String)->bool:
 _pins={};_flags={};last_error=""
 var path:=root.path_join(FILE)
 if sha.length()!=64 or not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=sha:return _fail("otv_cg_hash")
 var d:Variant=FastLedger.document(path)
 if not d is Dictionary or d.get("schema")!="wingless-otv-cg-source-pins/1" or not d.get("compatible_manifest_tree_sha256",[]).has(manifest.get("scene_tree_sha256")) or not d.get("pins") is Array or d.pins.size()!=32:return _fail("otv_cg_schema")
 var scenes:Dictionary={}
 for s:Dictionary in manifest.scenes:
  if s.source=="OTV":scenes[s.scene]=s.sha256
 for p:Variant in d.pins:
  if not p is Dictionary or not scenes.has(p.get("scene")) or scenes[p.scene]!=p.get("scene_sha256") or p.get("source_sha256","").length()!=64 or not p.get("origin_site") is Dictionary or p.origin_site.get("coordinate")!="PSV_BYTE" or not _int(p.origin_site.get("offset")) or p.origin_site.get("site_sha256","").length()!=64:return _fail("otv_cg_source_pin")
  if not _int(p.get("flag")) or p.get("value")!=1 or p.get("source_kind") not in ["SpriteBG","SpriteBS"] or p.get("action_id")!="otv-stage:%s:%d"%[p.scene,int(p.origin_site.offset)] or _pins.has(p.action_id) or _flags.has(str(int(p.flag))):return _fail("otv_cg_flag_pin")
  if not p.get("asset_key","").begins_with("CG.cpk::") or not p.get("asset_sha256") is String or p.asset_sha256.length()!=64 or p.get("asset_path")!="res://media/"+p.asset_sha256.substr(0,2)+"/"+p.asset_sha256+".png" or not _int(p.get("asset_use_id")):return _fail("otv_cg_media_pin")
  _pins[p.action_id]=p.duplicate(true);_flags[str(int(p.flag))]=true
 return true
func claim(location:Dictionary,action:Dictionary,receipt:Dictionary,admission:Dictionary)->Dictionary:
 if location.get("source")!="OTV" or location.get("scene")!=admission.get("scene") or location.get("epoch")!=admission.get("epoch") or location.get("visit_id")!=admission.get("visit_id") or admission.get("normal_source_entry")!=true or location.get("step")!=action.get("id") or action.get("verified_otv_stage_pilot")!=true or action.get("command")!="otv.stage_pilot":return {}
 var p:Dictionary=_pins.get(action.id,{})
 if p.is_empty() or p.scene!=location.scene or action.get("origin",{}).get("site")!=p.origin_site:return {}
 var row:Dictionary=action.get("args",{}).get("row",{})
 if row.get("id")!=p.action_id or row.get("task")!=p.task or row.get("kind")!=p.source_kind or row.get("fields_first_occurrence",{}).get("CGFlag")!=p.flag:return {}
 if receipt.get("ok")!=true or receipt.get("task")!=p.task or receipt.get("site")!=p.origin_site.offset or receipt.get("epoch")!=location.epoch or receipt.get("visit_id")!=location.visit_id:return {}
 var actual:Variant=receipt.get("source_cg_prepared")
 if not actual is Dictionary or actual.get("prepared")!=true or actual.get("flag")!=p.flag or actual.get("asset_key")!=p.asset_key or actual.get("asset_use_id")!=p.asset_use_id or actual.get("asset_sha256")!=p.asset_sha256:return {}
 return p
func apply(location:Dictionary,action:Dictionary,receipt:Dictionary,admission:Dictionary,profile:Dictionary)->Dictionary:
 var p:=claim(location,action,receipt,admission)
 if p.is_empty():return {"ok":false,"reason":"otv_cg_receipt_unproved"}
 var old:Variant=profile.get(KEY,{})
 if not old is Dictionary:return {"ok":false,"reason":"otv_cg_profile_unavailable"}
 var key:=str(int(p.flag));var before:Variant=old.get(key,0)
 if not _int(before) or before not in [0,1] and before not in [0.0,1.0]:return {"ok":false,"reason":"otv_cg_old_flag_invalid"}
 var out:=profile.duplicate(true);var flags:Dictionary=old.duplicate(true);flags[key]=1;out[KEY]=flags
 return {"ok":true,"profile":out,"flag":int(p.flag),"before":int(before),"after":1,"changed":before!=1,"grade":"target_profile_projection_exact_source_flag_id"}
func merge_profile(current:Dictionary,incoming:Dictionary)->Dictionary:
 var out:=current.duplicate(true);out.merge(incoming.duplicate(true),true)
 var old:Variant=current.get(KEY,{})
 if not old is Dictionary:return out
 var now:Variant=out.get(KEY,{})
 if not now is Dictionary:now={}
 for k:String in _flags:
  if old.get(k)==1:now[k]=1
 if current.has(KEY) or incoming.has(KEY):out[KEY]=now
 return out
func has_pin(id:String)->bool:return _pins.has(id)
func _int(v:Variant)->bool:return (v is int or (v is float and v==floorf(v))) and v>=0 and v<=2147483647
func _fail(reason:String)->bool:last_error=reason;_pins={};_flags={};return false
