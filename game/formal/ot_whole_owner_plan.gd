extends RefCounted
const FastTables := preload("res://fast/extra.gd")
const FastArchive := preload("res://fast/archive.gd")
const CuePacks=preload("res://formal/session_cue_packs.gd")
## Alternate visual-only view. The default r14 overlay files are never changed.
const FILE="presentation-ot-whole-owner-upgrades-v1.json"
const PROGRAM="presentation-ot-whole-owner-program-v1.json"
const SCHEMA="wingless-ot-whole-owner-upgrade-candidate/1"
const MARKER="ot-whole-owner-visit/1"
const OLD_STAGE=["ot.chapter01_visual","ot.stage_visual","ot.stage_span","ot.stage_cg_shot","ot.stage_cg_wait","ot.stage_entry","ot.stage_approx"]
var inherited:=false
var opening:=false
var last_error:String=""
var plan_sha:String=""
var program_sha:String=""
var rows:Dictionary={}
var patches:Dictionary={}
var _packed:=false
func _fail(why:String)->bool:
 last_error=why;rows={};patches={};plan_sha="";program_sha="";return false
func _sha(v:Variant)->bool:
 return v is String and v.length()==64 and v.is_valid_hex_number(false)
func _whole(v:Variant)->bool:return v is int or (v is float and is_finite(v) and floor(v)==v)
func _site(a:Dictionary)->Dictionary:
 var v:Variant=a.get("origin",{}).get("site",{})
 return v if v is Dictionary else {}
func _visual(a:Dictionary)->bool:
 if opening and a.get("id")=="chapter01.visual:s01_02a.sob:2024" and a.get("command")=="stage.wait" and a.get("origin",{}).get("system")=="original_source" and _site(a).get("offset")==2024 and _site(a).get("callee")==116536:return true
 if a.get("command") not in OLD_STAGE or a.get("origin",{}).get("system")!="original_source":return false
 return a.command!="ot.stage_approx" or int(_site(a).get("callee",-1)) not in [29824,30496,32968,33216]
func _unique_strings(v:Variant)->bool:
 if not v is Array:return false
 var seen:Dictionary={}
 for x:Variant in v:
  if not x is String or x.is_empty() or seen.has(x):return false
  seen[x]=true
 return true
func _same_set(a:Array,b:Array)->bool:
 if a.size()!=b.size():return false
 for x:Variant in a:
  if not x in b:return false
 return true
func configure(directory:String,manifest:Dictionary,defaults:Dictionary, scene_inputs:Callable=Callable())->bool:
 last_error="";rows={};patches={};plan_sha="";program_sha=""
 _packed=scene_inputs.is_valid()
 var path=directory.path_join("presentation-ot-opening-owner-upgrades-v1.json" if opening else ("presentation-ot-inherited-owner-upgrades-v1.json" if inherited else FILE))
 if not FastArchive.file_exists(path):return true
 var p:Variant=FastTables.document(path)
 if not p is Dictionary or p.get("schema")!=("wingless-ot-chapter01-visible-owner-upgrade-candidate/1" if opening else SCHEMA) or p.get("scene_tree_sha256")!=manifest.get("scene_tree_sha256") or not p.get("rows") is Array or not p.get("default_overlay_pins") is Dictionary:return _fail("whole_upgrade_manifest_unbound")
 if not _sha(p.get("default_r14_program_sha256")) or FastArchive.get_sha256(directory.path_join("presentation-ot-source-visual-program-v1.json"))!=p.default_r14_program_sha256:return _fail("whole_upgrade_default_program_changed")
 if not _sha(p.get("alternate_program_file_sha256")) or FastArchive.get_sha256(directory.path_join("presentation-ot-opening-owner-program-v1.json" if opening else ("presentation-ot-inherited-owner-program-v1.json" if inherited else PROGRAM)))!=p.alternate_program_file_sha256:return _fail("whole_upgrade_alternate_program_changed")
 for leaf:Variant in p.default_overlay_pins:
  if not leaf is String or "/" in leaf or ".." in leaf or not _sha(p.default_overlay_pins[leaf]) or FastArchive.get_sha256(directory.path_join(leaf))!=p.default_overlay_pins[leaf]:return _fail("whole_upgrade_default_overlay_changed:"+str(leaf))
 plan_sha=FastArchive.get_sha256(path);program_sha=p.alternate_program_file_sha256
 var scene_hash:Dictionary={}
 for pin:Dictionary in manifest.scenes:
  if pin.get("source")=="OT":scene_hash[pin.scene]=pin.sha256
 for index:int in p.rows.size():
  var row:Variant=p.rows[index]
  if not row is Dictionary or row.get("source")!="OT" or not row.get("scene") is String or rows.has(row.scene) or row.get("scene_sha256")!=scene_hash.get(row.scene) or not _sha(row.get("source_sha256")) or not row.get("entry_step") is String:return _fail("whole_upgrade_scene_pin_invalid")
  if inherited and row.get("initial_source_route",{}).get("mode")!="inherited_actual_source_tail":return _fail("inherited_route_mode_invalid")
  if opening and row.get("initial_source_route",{}).get("mode")!="chapter01_visible_only_inherited":return _fail("opening_route_mode_invalid")
  var key:String="OT:"+row.scene
  # SessionCues key separator is provided by caller; never search arbitrary scenes.
  if not defaults.has(key):return _fail("whole_upgrade_old_scene_unbound:"+row.scene)
  var inputs:Array=scene_inputs.call(key) if scene_inputs.is_valid() else defaults[key]
  var alternate:Array=_alternate(row,inputs,p.default_overlay_pins)
  if alternate.is_empty():return _fail("whole_upgrade_alternate_invalid:"+row.scene+":"+last_error)
  if _packed:
   var pin_block:=CuePacks.pack(row)
   var overlay_block:=CuePacks.pack(alternate)
   if pin_block.bytes.is_empty() or overlay_block.bytes.is_empty():return _fail("whole_upgrade_alternate_invalid:"+row.scene)
   rows[row.scene]=pin_block
   patches[key]=overlay_block
   p.rows[index]=null
  else:
   rows[row.scene]=row.duplicate(false);patches[key]=alternate
 return true
func _alternate(r:Dictionary,inputs:Array,pins:Dictionary)->Array:
 if r.get("old_default_table_pins")!=pins or not _unique_strings(r.get("retire_cue_ids")) or not _unique_strings(r.get("preserve_nonvisual_source_cue_ids")) or not _unique_strings(r.get("alternate_program_action_ids")) or not r.get("retire_legacy_ids") is Array or not r.get("retire_reanchors") is Array or not r.get("old_default_owner_tables") is Dictionary:return []
 var alt:Variant=r.get("alternate_overlay")
 if not alt is Dictionary or alt.get("source")!="OT" or alt.get("scene")!=r.scene or alt.get("scene_sha256")!=r.scene_sha256 or not alt.get("before") is Array or alt.get("suppress")!=[] or not alt.get("approx_suppress") is Array:return []
 var new_ids:Array=[];var new_pcs:Dictionary={}
 for b:Dictionary in alt.before:
  if not b.get("actions") is Array:return []
  for a:Dictionary in b.actions:
   if not _visual(a) or a.command!="ot.stage_approx" or not _site(a).get("coordinate")=="SOB_CODE" or not _whole(_site(a).get("offset")) or not a.get("id") is String or new_pcs.has(int(_site(a).offset)):return []
   new_ids.append(a.id);new_pcs[int(_site(a).offset)]=true
 if not _unique_strings(new_ids) or not _same_set(new_ids,r.alternate_program_action_ids):return []
 var old_pins:Dictionary={}
 for leaf:Variant in r.old_default_owner_tables:
  for item:Dictionary in r.old_default_owner_tables[leaf].get("removed_stage_cues",[]):
   if old_pins.has(item.get("id")):return []
   old_pins[item.id]={"leaf":leaf,"anchor":item.anchor,"action":item.action}
 if not _same_set(old_pins.keys(),r.retire_cue_ids):return []
 var old_ids:Array=[];var removed:Array=[];var kept:Array=[];var suppression_count:=0;var relocation_count:=0;var output:Array=[]
 for inp:Dictionary in inputs:
  var leaf:String=inp.leaf;var d:Dictionary=inp.data.duplicate(true)
  if inp.get("sha256")!=pins.get(leaf):return []
  var before:Array=[]
  for slot:Dictionary in d.before:
   var aa:Array=[]
   for a:Dictionary in slot.actions:
    if a.id in old_ids:return []
    old_ids.append(a.id)
    if a.id in r.retire_cue_ids:
     var q:Dictionary=old_pins[a.id]
     if q.leaf!=leaf or q.anchor!=slot.anchor or q.action!=a or not _visual(a) or not new_pcs.has(int(_site(a).get("offset",-1))):return []
     removed.append(a.id)
    else:
     # All old nonvisual owners, including direct gallery stores, remain byte-identical.
     if _visual(a):return []
     kept.append(a.id);aa.append(a)
   if not aa.is_empty():before.append({"anchor":slot.anchor,"actions":aa})
  d.before=before
  for typ:String in ["suppress","span_suppress","approx_suppress"]:
   var kept_supp:Array=[]
   for old:Variant in d.get(typ,[]):
    var id:Variant=old if typ=="suppress" else old.get("id")
    var value:Variant=("optional" if d.get("optional_stage_route",false)==true else "always") if typ=="suppress" else old.get("span_id")
    var matches:Array=r.retire_legacy_ids.filter(func(x):return x.get("id")==id and x.get("leaf")==leaf and x.get("owner_type")==typ and x.get("owner_value")==value)
    if matches.size()>1:return []
    if matches.size()==1:suppression_count+=1
    else:kept_supp.append(old)
   if d.has(typ):d[typ]=kept_supp
  if d.has("approx_reanchor"):
   var rr:Array=[]
   for old:Dictionary in d.approx_reanchor:
    var same:Array=r.retire_reanchors.filter(func(x):return x.get("leaf")==leaf and x.get("id")==old.id and x.get("from_anchor")==old.from_anchor and x.get("to_anchor")==old.to_anchor)
    if same.size()>1:return []
    if same.size()==1:relocation_count+=1
    else:rr.append(old)
   d.approx_reanchor=rr
  output.append({"leaf":leaf,"sha256":inp.sha256,"data":d})
 if not _same_set(removed,r.retire_cue_ids) or not _same_set(kept,r.preserve_nonvisual_source_cue_ids) or suppression_count!=r.retire_legacy_ids.size() or relocation_count!=r.retire_reanchors.size():return []
 if opening:
  var p:Variant=r.get("preserved_nonvisual_legacy_owner_pins")
  if not p is Array or p.size()!=1:return []
  var a:Dictionary=p[0]
  if a.get("leaf")!="presentation-visual-chapter01-v2.json" or a.get("id")!="g08:ot_s01_02a:stage[29]" or a.get("owner_type")!="suppress" or a.get("owner_value")!="always" or a.get("preserved_source_cue_id")!="chapter01.audio:s01_02a.sob:12956":return []
  var found:=false
  for inp:Dictionary in output:
   if inp.leaf!=a.leaf or not a.id in inp.data.get("suppress",[]):continue
   for slot:Dictionary in inp.data.before:
    for cue:Dictionary in slot.actions:
     if cue.id==a.preserved_source_cue_id and cue.get("command")=="audio.ot_source_se" and _site(cue).get("offset")==a.get("preserved_source_cue_pc") and cue.get("args",{}).get("asset_key")==a.get("source_audio_asset_key"):found=true
  if not found:return []
 var new_overlay:Dictionary=alt.duplicate(true)
 for b:Dictionary in new_overlay.before:
  for a:Dictionary in b.actions:a["whole_upgrade_source"]=true
 output.append({"leaf":"presentation-ot-approx-cues-v1.json","sha256":plan_sha,"data":new_overlay})
 return output
func scene_pin(scene:String)->Dictionary:
 var stored:Dictionary=rows.get(scene,{})
 return CuePacks.unpack(stored) if _packed and not stored.is_empty() else stored
func scene_patches(key:String)->Array:
 if not patches.has(key):return []
 return CuePacks.unpack(patches[key]) if _packed else patches[key]
func marker(scene:String,epoch:String,visit_id:String)->Dictionary:
 if not rows.has(scene) or epoch.is_empty() or visit_id.is_empty():return {}
 return {"schema":MARKER,"source":"OT","scene":scene,"epoch":epoch,"visit_id":visit_id,"plan_sha256":plan_sha,"program_sha256":program_sha}
func valid_marker(v:Variant,ref:Dictionary,epoch:String,visit_id:String)->bool:
 return v is Dictionary and not v.is_empty() and ref.get("source")=="OT" and v==marker(str(ref.get("scene","")),epoch,visit_id)
