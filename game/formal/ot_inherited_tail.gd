extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const FILE="presentation-ot-inherited-owner-tail-seals-v1.json"
const PLAN="presentation-ot-inherited-owner-upgrades-v1.json"
const PROGRAM="presentation-ot-inherited-owner-program-v1.json"
const Catalog := preload("res://formal/session_cue_catalog.gd")
# This exact upgrade plan designates this seal. Other plans use the parsed field.
const VERIFIED_PLAN := "da1f4a012b8cdc8b29b517531faac0c3ebe78d10778df43c868f40a023815c01"
const VERIFIED_SEAL := "823a92c368f97c6a75cd5f11f0c11d1893fd9ea6e41d06cdff29eb7734292c55"
var rows:Dictionary={}
func configure(root:String,catalog:Catalog=null)->bool:
 rows={}
 var path:=root.path_join(FILE)
 if not FastArchive.file_exists(path):return true
 var seal:=FastArchive.get_file_as_bytes(path)
 var d:Variant=JSON.parse_string(seal.get_string_from_utf8())
 if not d is Dictionary or d.get("schema")!="ot-inherited-source-tail-runtime-candidate/1" or not d.get("rows") is Array:return false
 var expected_seal:Variant
 if catalog!=null and catalog.verified_input(root,PLAN)==VERIFIED_PLAN:
  expected_seal=VERIFIED_SEAL
 else:
  var p:Variant=JSON.parse_string(FastArchive.get_file_as_string(root.path_join(PLAN)))
  if not p is Dictionary:return false
  expected_seal=p.get("tail_seal_sha256")
 if expected_seal!=Catalog.digest(seal):return false
 var pins:Dictionary=d.get("program_file_pins",{})
 for k:String in ["default","alternate_independent","alternate_inherited"]:
  var leaf:String={"default":"presentation-ot-source-visual-program-v1.json","alternate_independent":"presentation-ot-whole-owner-program-v1.json","alternate_inherited":PROGRAM}[k]
  var actual:=catalog.verified_input(root,leaf) if catalog!=null else ""
  if actual.is_empty():actual=FastArchive.get_sha256(root.path_join(leaf))
  if pins.get(k)!=actual:return false
 var temp:Dictionary={}
 for r:Dictionary in d.rows:
  if r.get("source")!="OT" or not r.get("scene") is String or not r.get("previous_scene") is String or not r.get("entry_step") is String or r.get("allowed_guard_skip_ids")!=[] or r.get("required_actual_retained_legacy_noop_ids")!=[] or not r.get("required_actual_complete_ids") is Array or r.required_actual_complete_ids.is_empty() or not r.get("tail_program_pins") is Array or r.tail_program_pins.size()!=r.required_actual_complete_ids.size() or not r.get("actual_outgoing_candidates") is Array or not r.get("expected_source_end_state") is Dictionary or r.get("no_history_authority")!=true:return false
  temp.get_or_add(r.scene,[]).append(r)
 rows=temp
 return true
func match_edge(target:Dictionary,previous:Dictionary,edge:Dictionary,ledger:Array,mode:String,flags:Dictionary)->Dictionary:
 if target.get("source")!="OT" or previous.get("source")!="OT" or flags.get("905")!=0 or not flags.get("864") is int:return {}
 for r:Dictionary in rows.get(target.get("scene"),[]):
  if r.previous_scene!=previous.get("scene") or r.entry_step!=target.get("step") or r.required_predecessor_mode!=mode:continue
  if not r.get("live_main_owner_contract",{}).is_empty() and flags.get("864")!=0:continue
  var matched:=false
  for e:Dictionary in r.actual_outgoing_candidates:
   if e.step!=previous.get("step") or e.step!=edge.get("step") or e.kind!=edge.get("kind") or e.runtime_edge_id!=edge.get("edge_id"):continue
   if e.get("native_guard_exact_case_pc")!=null:
    if edge.get("native_h1")!=e.native_guard_exact_case_pc or not edge.get("native_ret") is int or edge.native_ret!=e.get("native_guard_exact_ret_pc"):continue
   if e.get("actual_choice_row")!=null:
    if edge.get("choice_row")!=e.actual_choice_row or edge.get("native_h1")!=e.original_H1_site or not edge.get("native_ret") is int or edge.native_ret!=e.get("actual_choice_ret_pc"):continue
   matched=true
  if not matched or ledger.size()<r.tail_program_pins.size():continue
  var offset:int=ledger.size()-r.tail_program_pins.size()
  for i:int in r.tail_program_pins.size():
   var pin:Dictionary=r.tail_program_pins[i];var receipt:Dictionary=ledger[offset+i]
   if receipt.get("id")!=pin.id or receipt.get("pc")!=pin.pc or receipt.get("callee")!=pin.callee or receipt.get("status")!="ot_stage_approx_complete":matched=false;break
   for g:Dictionary in pin.source_gate_predicates:
    var v:Variant=receipt.get("flags",{}).get(str(int(g.flag)))
    if not v is int or (g.has("equals") and v!=g.equals) or (g.has("not_equals") and v==g.not_equals):matched=false;break
  if matched:return r
 return {}
func frame_matches(actual:Dictionary,expected:Dictionary,model:Variant=null,group:int=-1)->bool:
 var asset:Dictionary=actual.get("background",{}).get("asset",{});var layers:Dictionary=actual.get("layers",{})
 if asset.is_empty() or not expected.get("actors") is Array or layers.size()!=expected.actors.size():return false
 if expected.has("solid_color"):
  if asset.get("solid_color")!=expected.solid_color:return false
 elif asset.get("asset_key")!=expected.get("asset_key") or not expected.get("descriptor") is Dictionary:return false
 else:
  for k:String in ["operation","geometry","files"]:
   if asset.get(k)!=expected.descriptor.get(k):return false
 # Actor-bearing seal is currently reviewed only for 14i→14j1.
 if expected.actors.is_empty():return true
 if expected.get("actor_source_seal")!="s01_14i:s01_14j1" or model==null or group not in [0,1] or expected.actors.size()!=1:return false
 if not _same_numeric_array(actual.get("background",{}).get("args",{}).get("ot_approx_bg_effects",{}).get("pan_origin"),expected.get("source_pan_origin")):return false
 var p:Dictionary=expected.actors[0]
 if p.get("slot")!=0 or p.get("key") not in ["KUR01A","KUR01H"]:return false
 var layer:Dictionary=layers.get("0",{})
 if layer.is_empty() or not p.get("binding") is Dictionary:return false
 var ad:Dictionary=layer.get("asset",{})
 for k:String in ["operation","geometry","files"]:
  if ad.get(k)!=p.binding.get(k):return false
 if ad.get("ot_portrait_effect_word")!=p.effect_word or not _same_numeric_array(layer.get("rect"),p.rect) or not _same_numeric_array(layer.get("canvas"),p.canvas) or layer.get("opacity")!=p.opacity or layer.get("clip_to_canvas")!=p.clip_to_canvas or layer.has("motion"):return false
 if not _same_numeric_array(actual.get("layouts",{}).get("0"),p.layout):return false
 var a:Dictionary=model.slot_state(group,0)
 if a.get("occupied")!=true or a.get("asset_key") not in [p.key,p.key+"@"+JSON.stringify(ad.files).sha256_text()] or a.get("layout")!=Vector2i(int(p.layout[0]),int(p.layout[1])) or a.get("position")!=Vector2i(int(p.rect[0]),int(p.rect[1])) or a.get("native_size")!=Vector2i(int(p.rect[2]),int(p.rect[3])) or a.get("alpha")!=p.alpha or a.get("effect_word")!=p.effect_word:return false
 if not a.get("rank") is int or a.rank<0 or a.rank>5 or layer.get("z")!=20-a.rank:return false
 var other:Dictionary=model.slot_state(1-group,0)
 if other.get("rank")!=a.rank:return false
 for slot:int in range(1,6):
  if model.slot_state(group,slot).get("occupied")!=false:return false
 return true

func _same_numeric_array(a:Variant,b:Variant)->bool:
 if not a is Array or not b is Array or a.size()!=b.size():return false
 for i:int in a.size():
  if not (a[i] is int or a[i] is float) or not (b[i] is int or b[i] is float) or a[i]!=b[i]:return false
 return true

# Exact 14i final cross. Check actual logical vs visible pages without
# committing either or demanding the prior physical page already changed.
func live_main_owner_matches(host,frames:Dictionary,contract:Dictionary,previous:Dictionary,serial:int)->bool:
 if previous.get("source")!="OT" or previous.get("scene")!="s01_14i.sob" or contract.get("mode")!="source_H251_cross_carry_14i_14j1" or host.scope!=previous or not host.effects.camera.is_empty() or not host.effects._pause_task.is_empty() or host.transition.port.clock.serial!=serial:return false
 for page:Dictionary in host.lighting.pages:
  if page.get("number")!=5 or page.get("variant")!=1:return false
 if not host.transition.is_active():
  return not host.model.publication_pending and host.model.visible_index==host.model.logical_to_physical[0] and frame_matches(host._chapter()._capture(),frames.front,host.model,0) and frame_matches(host._chapter()._pending,frames.spare,host.model,1)
 var a:Dictionary=host.transition.active
 var c:Dictionary=host.transition.port.clock.active
 if a.get("scope")!=previous or a.get("owner")!=serial or c.get("owner")!=serial or a.get("spec")!=contract.get("prior_transition_spec") or not host.transition.wait_context.is_empty() or c.get("physical_committed")!=false:return false
 var recipe:Dictionary=c.get("recipe",{})
 if recipe.get("kind")!="cross" or recipe.get("duration_ms")!=300 or recipe.get("swap_at")!="end" or recipe.get("source_helper")!=115772:return false
 if not host.model.publication_pending or host.model.visible_index!=host.model.logical_to_physical[1]:return false
 if not frame_matches(a.get("new_frame",{}),frames.front,host.model,0) or not frame_matches(a.get("old_frame",{}),frames.spare,host.model,1):return false
 return frame_matches(host._chapter()._capture(),frames.spare,host.model,1) and frame_matches(host._chapter()._pending,frames.spare,host.model,1)
