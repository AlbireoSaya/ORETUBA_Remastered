extends RefCounted
const FastTables := preload("res://fast/extra.gd")
const FastArchive := preload("res://fast/archive.gd")
const FastIntegrity := preload("res://fast/integrity.gd")
const CGWrites := preload("res://formal/ot_cg_write_capabilities.gd")
## Exact source local G787 writes. This is NOT a generic flag writer and never
## reads or changes gallery/profile state. G788 is saved source state only; no
## admitted plot write. Old bookmarks lacking source state marker fall back.
const FILE:="presentation-ot-lighting-writes-v1.json"
# Validated with the scene bytes named in each row. A different table still
# verifies its anchors against the decoded scripts.
const VERIFIED_TABLE_SHA256 := "abc1c2e5cd7655fe4138056df54d6451bd75f0441a56a3e25fc19671cddd6a6b"
const COMMAND:="ot.source_lighting_write"
const SCHEMA:="wingless-ot-source-lighting-write-capability/1"
const BOOKMARK:="ot-source-lighting-state/1"
var last_error:=""
var _pins:Dictionary={}
var _enabled:=false
func _whole(v:Variant,lo:int,hi:int)->bool:
 return (v is int or v is float) and is_finite(float(v)) and floorf(float(v))==float(v) and v>=lo and v<=hi
func _sha(v:Variant)->bool:return v is String and v.length()==64 and v.is_valid_hex_number(false)
func _fail(reason:String)->bool:
 last_error=reason;_enabled=false;_pins={}
 return false
func enabled()->bool:return _enabled
func configure(root:String,manifest:Dictionary={},use_audited_anchors:=false,scene_checks:CGWrites.SceneChecks=null) -> bool:
 last_error="";_pins={};_enabled=false
 var path:String=root.path_join(FILE)
 if not FastArchive.file_exists(path):return true
 if manifest.is_empty():
  var mm:Variant=JSON.parse_string(FastArchive.get_file_as_string(root.path_join("执行稿/r07/manifest.json")))
  if not mm is Dictionary:return _fail("lighting_manifest_unavailable")
  manifest=mm
 var fixed_anchors := false
 var table:Variant
 if use_audited_anchors:
  var bytes := FastArchive.get_file_as_bytes(path)
  if not bytes.is_empty():
   fixed_anchors = FastIntegrity.digest(bytes)==VERIFIED_TABLE_SHA256
   if fixed_anchors:
    table=FastTables.parse_bytes(bytes)
 if not fixed_anchors:
  table=FastTables.parse_text(FastArchive.get_file_as_string(path))
 if not table is Dictionary or table.get("schema")!=SCHEMA or not _sha(table.get("scene_tree_sha256")) or table.scene_tree_sha256!=manifest.get("scene_tree_sha256") or not table.get("writes") is Array or not table.get("declarations") is Array or table.declarations.size()!=2:return _fail("lighting_table_scope_mismatch")
 var decs:Dictionary={}
 for d:Variant in table.declarations:
  if not d is Dictionary or not _whole(d.get("flag"),787,788) or decs.has(int(d.flag)) or not _declaration(d):return _fail("lighting_source_declaration_invalid")
  decs[int(d.flag)]=d
 if decs[787].sha256!=decs[788].sha256:return _fail("lighting_declaration_source_mismatch")
 var scene_rows:Dictionary={}
 for r:Variant in manifest.get("scenes",[]):
  if r is Dictionary and r.get("source")=="OT":
   if not r.get("scene") is String or scene_rows.has(r.scene):return _fail("lighting_manifest_duplicate_scene")
   scene_rows[r.scene]=r
 if fixed_anchors and scene_checks != null:
  scene_checks.prefetch(root,table.writes,scene_rows)
 var docs:Dictionary={};var seen:Dictionary={}
 for p:Variant in table.writes:
  if not p is Dictionary or p.get("source")!="OT" or not p.get("scene") is String or not scene_rows.has(p.scene):return _fail("lighting_scene_unverified")
  var s:String=p.scene;var m:Dictionary=scene_rows[s]
  if not _sha(p.get("scene_sha256")) or p.scene_sha256!=m.get("sha256") or not _sha(p.get("source_sha256")):return _fail("lighting_scene_digest_mismatch")
  if not docs.has(s):
   var rel:Variant=m.get("file")
   if not rel is String or not rel.begins_with("scenes/") or rel.contains("..") or rel.contains("\\"):return _fail("lighting_scene_path_invalid")
   var file:String=root.path_join("执行稿/r07").path_join(rel)
   if fixed_anchors and scene_checks != null:
    if not scene_checks.matches(file,p.scene_sha256):return _fail("lighting_scene_bytes_mismatch")
   elif not FastArchive.file_exists(file) or FastArchive.get_sha256(file)!=p.scene_sha256:return _fail("lighting_scene_bytes_mismatch")
   if fixed_anchors:
    docs[s]=true
   else:
    var doc:Variant=JSON.parse_string(FastArchive.get_file_as_string(file))
    if not doc is Dictionary or not doc.get("steps") is Array:return _fail("lighting_scene_unreadable")
    docs[s]=doc
  if not fixed_anchors and not _valid_pin(p,docs[s]):return _fail("lighting_invalid_pin:"+str(p.get("id","")))
  var site_key:String="%s:%d"%[s,int(p.origin_site.offset)]
  if seen.has(site_key) or _pins.has(p.id):return _fail("lighting_duplicate_site")
  seen[site_key]=true;_pins[p.id]=p if fixed_anchors else p.duplicate(true)
 if _pins.size()!=308:return _fail("lighting_complete_reviewed_pin_domain_mismatch")
 _enabled=true
 return true
func _declaration(d:Dictionary)->bool:
 if d.get("file")!="user_var.sob" or not _sha(d.get("sha256")) or d.get("type")!=0 or d.get("flags")!=1 or d.get("size")!=4 or (not d.get("init_words_u32") is Array or d.init_words_u32.size()!=1 or d.init_words_u32[0]!=0):return false
 var f:int=int(d.flag)
 if d.get("file_offset")!=6436+10*f or not _whole(d.get("storage_offset"),0,6423):return false
 var expect_offset:int=4676 if f==787 else 4680
 if int(d.storage_offset)!=expect_offset:return false
 var h:Variant=d.get("raw_hex")
 if not h is String or h.length()!=20 or not h.is_valid_hex_number(false):return false
 var bytes:PackedByteArray=h.hex_decode()
 return bytes[0]==0 and bytes[1]==1 and bytes.decode_u32(2)==expect_offset and bytes.decode_u32(6)==4
func _source_pc(step:Dictionary)->int:
 var o:Dictionary=step.get("origin",{})
 var site:Variant=o.get("site")
 if site is Dictionary:
  var p:Variant=site.get("source_address",site.get("offset"))
  if _whole(p,0,2147483647):return int(p)
 if _whole(site,0,2147483647) and o.get("coordinate")=="SOB_CODE":return int(site)
 var c:Variant=o.get("corroborating_source_anchor",{})
 if c is Dictionary and _whole(c.get("offset"),0,2147483647):return int(c.offset)
 return -1
func _valid_pin(p:Dictionary,doc:Dictionary)->bool:
 var site:Variant=p.get("origin_site");var args:Variant=p.get("args")
 if not site is Dictionary or site.size()!=2 or site.get("coordinate")!="SOB_CODE" or not _whole(site.get("offset"),0,2147483647):return false
 var pc:int=int(site.offset)
 if not args is Dictionary or args.size()!=2 or args.get("flag")!=787 or not _whole(args.get("value"),0,2):return false
 if p.get("id")!="ot-lighting:%s:%d"%[p.scene,pc] or p.get("source_gates")!=[] or (not p.get("raw_words") is Array or p.raw_words.size()!=3 or p.raw_words[0]!=31 or p.raw_words[1]!=args.value or p.raw_words[2]!=25404424) or (not p.get("raw_relocation") is Dictionary or p.raw_relocation.get("pc")!=pc+8 or p.raw_relocation.get("space")!="G" or p.raw_relocation.get("flag")!=787):return false
 var prev:Variant=p.get("predecessor");var anchor:Variant=p.get("anchor")
 if not prev is Dictionary or not anchor is Dictionary or not prev.get("id") is String or not anchor.get("id") is String or not p.get("effective_anchor") is String or not p.get("entry") is String:return false
 if not _whole(prev.get("pc"),-1,2147483647) or not _whole(anchor.get("pc"),0,2147483647) or not (prev.pc<pc and pc<anchor.pc):return false
 var steps:Array=doc.steps;var pi:=-1;var ai:=-1;var ei:=-1
 if steps.is_empty() or p.entry!=doc.get("entry") or p.entry!=steps[0].get("id"):return false
 for i in steps.size():
  var st:Dictionary=steps[i]
  if st.get("id")==prev.id:
   if st.get("kind")!="line" or _source_pc(st)!=int(prev.pc):return false
   pi=i
  if st.get("id")==anchor.id:
   if st.get("kind") not in ["line","jump","dispatch"] or st.get("kind")!=anchor.kind or _source_pc(st)!=int(anchor.pc):return false
   ai=i
  if st.get("id")==p.effective_anchor:ei=i
 if ai<0 or ei<=pi or ei>ai:return false
 if prev.id.is_empty():
  if pi!=-1 or prev.pc!=-1 or prev.kind!="fresh_scene_entry":return false
 elif pi<0 or prev.kind!="line":return false
 for i in range(pi+1,ai):
  if steps[i].get("kind") not in ["action","parallel"]:return false
 for i in range(ei,ai):
  if steps[i].get("kind")!="action" or steps[i].get("priority")!="production_fallback":return false
 var proof:Variant=p.get("source_proof")
 if not proof is Dictionary or proof.get("source_no_lexical_conditional")!=true or proof.get("actual_fresh_entry_required")!=prev.id.is_empty() or proof.get("source_ordinary_predecessor_required")!=(not prev.id.is_empty()):return false
 return true
func state_valid(state:Dictionary)->bool:
 var flags:Variant=state.get("ot",{}).get("flags",{})
 return flags is Dictionary and _whole(flags.get("787"),0,2) and _whole(flags.get("788"),-2147483648,4294967295)
func initial_defaults_valid(state:Dictionary)->bool:
 return enabled() and state_valid(state) and state.ot.flags["787"]==0 and state.ot.flags["788"]==0
func history_marker_valid(mark:Variant,state:Dictionary,scene_ref:Dictionary,epoch:String,visit_id:String)->bool:
 if not enabled() or not mark is Dictionary or mark.get("schema")!=BOOKMARK or mark.get("known")!=true or not state_valid(state) or not mark.get("visit") is Dictionary:return false
 var v:Dictionary=mark.visit
 if scene_ref.get("source")!="OT":return v.is_empty()
 return v.get("source")=="OT" and v.get("scene")==scene_ref.get("scene") and v.get("epoch")==epoch and v.get("visit_id")==visit_id and v.get("entry_proven") is bool
func resolve(location:Dictionary,action:Dictionary)->Dictionary:
 if not enabled() or not last_error.is_empty():return {"ok":false,"reason":"lighting_capability_unavailable"}
 if location.get("source")!="OT" or not location.get("scene") is String or location.get("step")!=action.get("id") or action.get("kind")!="action" or action.get("command")!=COMMAND or action.get("verified_source_cue")!=true or action.get("wait")!="none" or action.get("optional_stage_route",false)==true:return {"ok":false,"reason":"lighting_source_reference_unverified"}
 var p:Dictionary=_pins.get(action.id,{})
 var o:Variant=action.get("origin")
 if p.is_empty() or p.scene!=location.scene or not o is Dictionary or o.get("system")!="original_source" or o.get("site")!=p.origin_site or o.get("source_sha256")!=p.source_sha256 or action.get("args")!=p.args or action.get("lighting_source_predecessor")!=p.predecessor.id:return {"ok":false,"reason":"lighting_source_pin_mismatch"}
 return {"ok":true,"pin":p.duplicate(true)}
func source_path_ready(pin:Dictionary,location:Dictionary,visit:Dictionary,completed_line:Dictionary)->bool:
 if visit.get("source")!="OT" or visit.get("scene")!=pin.scene or visit.get("epoch")!=location.get("epoch") or visit.get("visit_id")!=location.get("visit_id") or not location.get("epoch") is String or location.epoch.is_empty() or not location.get("visit_id") is String or location.visit_id.is_empty():return false
 if pin.predecessor.id.is_empty():return visit.get("entry_proven")==true and completed_line.is_empty()
 return completed_line.get("source")=="OT" and completed_line.get("scene")==pin.scene and completed_line.get("step")==pin.predecessor.id and completed_line.get("epoch")==location.epoch and completed_line.get("visit_id")==location.visit_id
func apply_write(location:Dictionary,action:Dictionary,state:Dictionary,visit:Dictionary,completed_line:Dictionary)->Dictionary:
 var claim:=resolve(location,action)
 if not claim.ok:return claim
 if not source_path_ready(claim.pin,location,visit,completed_line):return {"ok":false,"reason":"lighting_actual_source_predecessor_unproved"}
 if not state_valid(state):return {"ok":false,"reason":"lighting_actual_source_state_unavailable"}
 # Direct STORE: no helper G905 gate. Local source scene/save state only.
 var next:Dictionary=state.duplicate(true)
 var before:int=int(next.ot.flags["787"])
 next.ot.flags["787"]=int(claim.pin.args.value)
 return {"ok":true,"state":next,"before":before,"after":int(claim.pin.args.value)}
