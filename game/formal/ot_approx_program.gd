extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const Zz04 := preload("res://formal/ot_zz04_picture.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
## Explicit opt-in visual-only program. Approximate rendering does not confer
## authority to alter original Session state. Exact per-site scene and selected
## media pins remain required, and unresolved rows never become executable.
const UIEntry=preload("res://formal/ot_ui_entry_pin.gd")
const Entry=preload("res://formal/ot_stage_entry.gd")
const Caps=preload("res://formal/ot_stage_capabilities.gd")
const PortraitFX=preload("res://formal/ot_portrait_effects.gd")
const NamedCamera=preload("res://formal/ot_named_camera_preview.gd")
const DynamicSelector=preload("res://formal/ot_dynamic_background_selector.gd")
const FILE:="presentation-ot-source-visual-program-v1.json"
const SCHEMA:="wingless-ot-source-visual-program/1"
const FixedIndex=preload("res://formal/ot_approx_fixed_scene_index.gd")
const SceneCatalog=preload("res://formal/ot_approx_scene_catalog.gd")
const DECODED_SCENES_LIMIT:=3
const COMMAND:="ot.stage_approx"
const METHODS=["stage_visual","transition","transition_wait","actor","place","layer","motion","force_motion_end","wait_motion","copy_front_to_back","clear_group","background_effect","short_pause","ui_textbox","portrait_effect","portrait_zoom","dynamic_background_prepare","noop"]
var last_error:=""
var _entry=Entry.new()
var _caps=Caps.new()
var _scenes:Dictionary={}
var _scenes_packed:=false
var _scene_catalog:RefCounted
var _decoded_scenes:Dictionary={}
var _share_inputs:Dictionary={}
var _media:Dictionary={}
func configure(data_root:String,manifest_override:Dictionary={},leaf:String=FILE,use_catalog:=true) -> bool:
 last_error=""
 _scenes={}
 _scenes_packed=false
 _scene_catalog=null
 _decoded_scenes={}
 _share_inputs={}
 _media={}
 _entry=Entry.new();_entry._root=data_root.simplify_path()
 _caps=Caps.new()
 var path:String=_entry._root.path_join(leaf)
 if not FastArchive.file_exists(path):return true
 if use_catalog and leaf==FILE and manifest_override.is_empty():
  _scene_catalog=SceneCatalog.open_catalog(_entry._root)
  if _scene_catalog!=null:
   _share_inputs=_scene_catalog.inputs
   return true
 var stream:FileAccess=_open_fixed_program(path) if leaf==FILE else null
 var table:Variant={"schema":FixedIndex.SCHEMA,"scene_tree_sha256":FixedIndex.SCENE_TREE_SHA256,"scenes":[]} if stream!=null else _entry._read(path)
 var manifest_path:String=_entry._root.path_join("执行稿/r07/manifest.json")
 var disk_manifest:=manifest_override.is_empty()
 var manifest_hash:=FastArchive.get_sha256(manifest_path) if stream!=null and disk_manifest and FastArchive.file_exists(manifest_path) else ""
 var manifest:Variant=_entry._read(manifest_path) if disk_manifest else manifest_override
 var share_inputs:Dictionary={}
 if not manifest_hash.is_empty() and FastArchive.get_sha256(manifest_path)==manifest_hash:
  share_inputs={path:FixedIndex.SHA256,manifest_path:manifest_hash}
 if not table is Dictionary or not manifest is Dictionary or table.get("schema")!=SCHEMA or not table.get("scenes") is Array \
  or not manifest.get("scenes") is Array or not _entry._sha(table.get("scene_tree_sha256")) or table.get("scene_tree_sha256")!=manifest.get("scene_tree_sha256"):
  return _fail("ot_approx_manifest_mismatch")
 for pin:Variant in manifest.scenes:
  if pin is Dictionary and pin.get("source")=="OT":
   if _entry._pins.has(pin.get("scene")):return _fail("ot_approx_duplicate_manifest")
   _entry._pins[pin.scene]=pin
 var approved:Dictionary={}
 var scene_count:int=FixedIndex.RANGES.size()/2 if stream!=null else table.scenes.size()
 for scene_index:int in scene_count:
  var row:Variant=_read_fixed_scene(stream,scene_index) if stream!=null else table.scenes[scene_index]
  if not row is Dictionary or row.get("source")!="OT" or not row.get("scene") is String or approved.has(row.scene) \
   or not _entry._pinned_scene(row.scene,row.get("scene_sha256")) or not _entry._sha(row.get("source_sha256")) or not row.get("actions") is Array:
   return _fail("ot_approx_scene_invalid")
  if not share_inputs.is_empty():
   var scene_file:String=_entry._pins[row.scene].file
   share_inputs[_entry._root.path_join("执行稿/r07").path_join(scene_file)]=row.scene_sha256
  var actions:Dictionary={}
  var sites:Dictionary={}
  for a:Variant in row.actions:
   if not a is Dictionary or not _valid_row(a,row.scene) or actions.has(a.id):
    return _fail("ot_approx_action_invalid:"+row.scene+":"+str(a.get("id","") if a is Dictionary else ""))
   var site_key:String="%d:%d"%[int(a.origin_site.offset),int(a.origin_site.get("order",0))]
   if sites.has(site_key) or _entry._step(row.scene,a.anchor).is_empty():return _fail("ot_approx_duplicate_site_or_anchor:"+a.id)
   sites[site_key]=true
   # Runtime only needs exact dispatch contract, not bulky offline raw
   # evidence records. Keep immutable selected fields and drop evidence.
   var approved_row:Dictionary={}
   for key:String in ["id","origin_site","args","anchor","wait","raw_stack","operations","blockers","prior","paired_shot_id","approx_chain","approx_source_predecessor","approx_guard_skip","source_scope_required_flags","source_suffix_scope","source_ui_entry","fidelity"]:
    if a.has(key):approved_row[key]=a[key]
   if a.has("source_ui_entry"):
    if not UIEntry.program_matches(a,row.scene) or _entry._step(row.scene,a.source_ui_entry.first_line).get("kind")!="line" or not UIEntry._word(_entry._step(row.scene,a.source_ui_entry.first_line).get("origin",{}).get("site",{}).get("source_address"),int(a.source_ui_entry.first_line_pc)):
     return _fail("ot_approx_ui_entry_pin_invalid:"+a.id)
   if a.has("source_scope_required_flags"):
    var req:Variant=a.source_scope_required_flags
    if row.scene not in ["s01_02f2.sob","s01_12c1.sob","s01_13c1.sob","s03_21b.sob"] or not req is Dictionary or req.size()!=1 or req.get("892")!=0:
     return _fail("ot_approx_normal_scope_invalid:"+a.id)
   if a.has("prior"):
    if not _valid_prior(row.scene,a.prior):return _fail("ot_approx_prior_pin_invalid:"+a.id)
    if a.prior.has("legacy_step_id"):approved_row["_prior_action"]=_entry._step(row.scene,a.prior.legacy_step_id).duplicate(true)
   if a.has("approx_source_predecessor"):
    if not a.approx_source_predecessor is String or a.approx_source_predecessor!=_prior_line(row.scene,a.anchor):
     return _fail("ot_approx_predecessor_pin_invalid:"+a.id)
   if a.has("approx_guard_skip") and (not a.approx_guard_skip is bool or (a.approx_guard_skip and not a.args.has("source_gate") and not a.args.has("source_gates"))):
    return _fail("ot_approx_guard_skip_invalid:"+a.id)
   actions[a.id]=approved_row
  for a:Dictionary in actions.values():
   if not a.has("approx_chain"):continue
   if not a.approx_chain is Array:return _fail("ot_approx_chain_invalid:"+a.id)
   var chain_seen:Dictionary={}
   for prior_id:Variant in a.approx_chain:
    if not prior_id is String or chain_seen.has(prior_id) or not actions.has(prior_id) or int(actions[prior_id].origin_site.offset)>=int(a.origin_site.offset):
     return _fail("ot_approx_chain_unpinned:"+a.id)
    chain_seen[prior_id]=true
  # A mixed-owner suffix starts only at one exact independent replacement
  # and its same-anchor wait. Existing stage rows and control are unchanged.
  var suffix_rows:Array=actions.values().filter(func(a):return a.has("source_suffix_scope"))
  var by_seed:Dictionary={}
  for a:Dictionary in suffix_rows:
   var m:Variant=a.source_suffix_scope
   if not m is Dictionary or m.size()!=3 or not m.get("seed_id") is String or not m.get("seed_wait_id") is String or m.get("role") not in ["seed_prefix","seed","seed_wait","member"]:
    return _fail("ot_approx_suffix_scope_invalid:"+a.id)
   by_seed.get_or_add(m.seed_id,[]).append(a)
  var ranges:Array=[]
  for seed_id:String in by_seed:
   var seed:Dictionary={};var seed_wait:Dictionary={};var seed_prefix:Array=[];var first_pc:int=2147483647;var last_pc:int=-1
   for a:Dictionary in by_seed[seed_id]:
    var m:Dictionary=a.source_suffix_scope
    if m.role=="seed_prefix":seed_prefix.append(a)
    elif m.role=="seed":
     if not seed.is_empty() or a.id!=m.seed_id:return _fail("ot_approx_suffix_seed_duplicate:"+a.id)
     seed=a
    elif m.role=="seed_wait":
     if not seed_wait.is_empty() or a.id!=m.seed_wait_id:return _fail("ot_approx_suffix_wait_duplicate:"+a.id)
     seed_wait=a
    first_pc=mini(first_pc,int(a.origin_site.offset));last_pc=maxi(last_pc,int(a.origin_site.offset))
   if seed.is_empty() or seed_wait.is_empty() or not _valid_suffix_seed(seed,seed_wait,seed_prefix):
    return _fail("ot_approx_suffix_seed_unproved:"+row.scene)
   for a:Dictionary in by_seed[seed_id]:
    var m:Dictionary=a.source_suffix_scope
    if m.seed_id!=seed.id or m.seed_wait_id!=seed_wait.id or (m.role=="member" and int(a.origin_site.offset)<=int(seed_wait.origin_site.offset)) or (m.role=="seed_prefix" and int(a.origin_site.offset)>=int(seed.origin_site.offset)):
     return _fail("ot_approx_suffix_member_unproved:"+a.id)
   ranges.append({"start":first_pc,"end":last_pc,"seed_id":seed.id})
  ranges.sort_custom(func(a,b):return a.start<b.start)
  for i:int in range(1,ranges.size()):
   if ranges[i-1].end>=ranges[i].start:return _fail("ot_approx_suffix_scope_overlap:"+row.scene)
  # Bounded shot/wait pairs require actual preceding successful shot. No
  # fallback suppression is authorized by a stand-alone wait.
  var used:Dictionary={}
  for a:Dictionary in actions.values():
   if not a.has("paired_shot_id"):continue
   var shot:Dictionary=actions.get(a.paired_shot_id,{})
   if shot.is_empty() or used.has(shot.id) or not shot.has("prior") or shot.has("paired_shot_id") \
    or shot.anchor!=a.anchor or int(shot.origin_site.offset)>=int(a.origin_site.offset) \
    or shot.operations.size()!=1 or shot.operations[0].method!="transition" or a.operations.size()!=1 or a.operations[0].method!="transition_wait" \
    or shot.wait!="none" or a.wait!="complete" or shot.args.get("source_gate")!=a.args.get("source_gate") \
    or shot.args.get("source_gates")!=a.args.get("source_gates"):
    return _fail("ot_approx_pair_unproved:"+a.id)
   shot["_paired_wait_id"]=a.id
   used[shot.id]=true
  for a:Dictionary in actions.values():
   if a.has("prior") and not used.has(a.id):return _fail("ot_approx_prior_without_wait:"+a.id)
  if stream==null:
   approved[row.scene]=actions
   # The projected rows own the retained parser subtrees.
   table.scenes[scene_index]=null
  else:
   var raw:=var_to_bytes(actions)
   var packed:=raw.compress(FileAccess.COMPRESSION_ZSTD)
   if raw.is_empty() or packed.is_empty():return _fail("ot_approx_scene_pack_failed:"+row.scene)
   approved[row.scene]={"packed":packed,"size":raw.size()}
  _entry._docs.erase(row.scene)
 approved.make_read_only()
 _scenes=approved
 _scenes_packed=stream!=null
 share_inputs.make_read_only()
 _share_inputs=share_inputs
 # The baseline scene documents were used only for immutable pin/anchor
 # verification; discard those large copies after successful approval.
 _entry._docs.clear();_entry._pins.clear()
 return true
# Called only by a muted preview attached to the same configured player.
# Dispatch rows are immutable after approval. The media-validation cache is
# per instance, and resolve() still deep-copies each approved action it edits.
func share_validated_program(program: RefCounted, data_root: String) -> bool:
 var root:=data_root.simplify_path()
 if program==null or program==self or program.get_script()!=get_script() or not program.last_error.is_empty() or program._entry._root!=root or program._share_inputs.is_empty():
  return false
 # A new preview has always reopened the program. Verify the same inputs
 # without parsing them again. A miss lets the caller use normal configure().
 if not SceneCatalog.inputs_match(program._share_inputs):return false
 last_error=""
 _share_inputs={}
 _entry=Entry.new()
 _entry._root=root
 _caps=Caps.new()
 _scenes=program._scenes
 _scenes_packed=program._scenes_packed
 _scene_catalog=program._scene_catalog
 _decoded_scenes={}
 _media={}
 return true

# Bind offsets before parsing any scene. Both hashing and subsequent reads
# use this handle. Unrecognized or later table revisions use the old parser.
func _open_fixed_program(path:String) -> FileAccess:
 var file:=FastArchive.open_read(path)
 if file==null or file.get_length()!=FixedIndex.BYTE_COUNT:return null
 var hash:=HashingContext.new()
 if hash.start(HashingContext.HASH_SHA256)!=OK:return null
 var remaining:=FixedIndex.BYTE_COUNT
 while remaining>0:
  var count:=mini(remaining,1048576)
  var chunk:=file.get_buffer(count)
  if chunk.size()!=count or hash.update(chunk)!=OK:return null
  remaining-=count
 return file if hash.finish().hex_encode()==FixedIndex.SHA256 else null

func _read_fixed_scene(file:FileAccess,index:int) -> Variant:
 var at:=index*2
 var count:int=FixedIndex.RANGES[at+1]
 file.seek(FixedIndex.RANGES[at])
 var buffer:=file.get_buffer(count)
 return JSON.parse_string(buffer.get_string_from_utf8()) if buffer.size()==count else null

func _has_scene(scene:String) -> bool:
 if _scene_catalog!=null:return _scene_catalog.has_scene(scene)
 return _scenes.has(scene)

# Decode only the requested scene and retain a small cache per player or preview.
func _scene(scene:String) -> Dictionary:
 if not _has_scene(scene):return {}
 if _scene_catalog==null and not _scenes_packed:return _scenes[scene]
 if _decoded_scenes.has(scene):
  var previous:Dictionary=_decoded_scenes[scene]
  _decoded_scenes.erase(scene)
  _decoded_scenes[scene]=previous
  return previous
 var actions:Dictionary
 if _scene_catalog!=null:
  var indexed:Variant=_scene_catalog.read_scene(scene)
  if indexed==null:
   # Discard the index and return to the same verifier used by an older install.
   if not configure(_entry._root,{},FILE,false):return {}
   return _scene(scene)
  actions=indexed
 else:
  var stored:Dictionary=_scenes[scene]
  var bytes:PackedByteArray=stored.packed.decompress(stored.size,FileAccess.COMPRESSION_ZSTD)
  actions=bytes_to_var(bytes) as Dictionary
 if _decoded_scenes.size()>=DECODED_SCENES_LIMIT:_decoded_scenes.erase(_decoded_scenes.keys()[0])
 _decoded_scenes[scene]=actions
 return actions

func _valid_suffix_seed(seed:Dictionary,wait:Dictionary,prefix:Array)->bool:
 if seed.anchor!=wait.anchor or int(seed.origin_site.offset)>=int(wait.origin_site.offset) or seed.wait!="none" or wait.wait!="complete" or seed.get("approx_guard_skip")!=false or wait.get("approx_guard_skip")!=false:return false
 if seed.operations.size()!=1 or wait.operations.size()!=1 or seed.operations[0].method!="transition" or wait.operations[0].method!="transition_wait" or not wait.approx_chain.has(seed.id):return false
 var sg:Variant=seed.args.get("source_gate")
 if not sg is Dictionary or sg.size()!=2 or sg.get("flag")!=905 or sg.get("equals")!=0 or wait.args.get("source_gate")!=sg:return false
 var spec:Dictionary=seed.operations[0].args.spec
 var raw:Array=spec.raw_stack
 if not prefix.is_empty():
  # One witnessed original direct prepare/pan/clear/cross/wait sequence only.
  if seed.id!="ot-approx:s01_08e1.sob:7916" or wait.id!="ot-approx:s01_08e1.sob:7956" or prefix.size()!=3 or int(spec.helper)!=108908 or raw.size()!=3 or raw[0]!=500 or raw[1]!=40 or raw[2]!=500:return false
  prefix.sort_custom(func(a,b):return int(a.origin_site.offset)<int(b.origin_site.offset))
  var expected=["ot-approx:s01_08e1.sob:7796","ot-approx:s01_08e1.sob:7836","ot-approx:s01_08e1.sob:7868"]
  var chain:Array=[]
  for i:int in range(3):
   var a:Dictionary=prefix[i]
   if a.id!=expected[i] or a.anchor!=seed.anchor or a.get("approx_chain")!=chain or a.get("approx_guard_skip")!=false or a.args.get("source_gate")!=sg or a.operations.size()!=1:return false
   chain.append(a.id)
  if seed.approx_chain!=chain:return false
  var a:Dictionary=prefix[0].operations[0]
  var b:Dictionary=prefix[1].operations[0]
  var c:Dictionary=prefix[2].operations[0]
  if a.method!="stage_visual" or a.args.get("op")!="prepare" or a.args.get("group")!=1 or a.args.get("asset_key")!="OT:PIC.LPK/bg19b.elg" or a.args.get("clear")!=false or not a.get("bindings",{}).has("OT:PIC.LPK/bg19b.elg"):return false
  if b.method!="background_effect" or b.args.get("op")!="background_pan_symbol" or b.args.get("group")!=1 or b.args.get("symbol")!="d":return false
  if c.method!="clear_group" or c.args.get("group")!=1:return false
  var wp:Array=wait.operations[0].args.spec.raw_stack
  return int(wait.operations[0].args.spec.helper)==105816 and wp.size()==2 and wp[0]==0 and wp[1]==1
 if int(spec.helper) not in [108632,108336,109848,109552] or raw.size()<5 or raw[1]!=0 or spec.has("prepared_by_source") or spec.has("prepare_asset_key_from"):return false
 if not spec.get("prepare_asset_key") is String or spec.prepare_asset_key.is_empty():
  if int(spec.helper) not in [108336,109552] or raw.size()!=6 or raw[4]!=0 or raw[5]!=0:return false
 elif not seed.operations[0].get("bindings",{}).has(spec.prepare_asset_key):return false
 var wr:Array=wait.operations[0].args.spec.raw_stack
 return int(wait.operations[0].args.spec.helper)==105816 and wr.size()==2 and wr[0]==0 and wr[1]==1

func _valid_row(a:Dictionary,scene:String)->bool:
 if not a.get("id") is String or not a.id.begins_with("ot-approx:"+scene+":") or not a.get("origin_site") is Dictionary \
  or not a.get("args") is Dictionary or a.args.get("program_id")!=a.id or a.get("wait") not in ["none","complete"] or not a.get("anchor") is String \
  or not a.get("operations") is Array or a.operations.is_empty() or not a.get("blockers",[]) is Array or not a.get("blockers",[]).is_empty():
  return false
 var site:Dictionary=a.origin_site
 if site.get("coordinate")!="SOB_CODE" or not _entry._number(site.get("offset"),0,2147483647,true) or not _entry._number(site.get("order",0),0,2147483647,true):
  return false
 if a.id!="ot-approx:%s:%d"%[scene,int(site.offset)]:
  return false
 if not _valid_gates(a.args):return false
 # +100040 loads the boolean group selector at PC100112, branches on zero
 # at PC100124 and adds six to the local slot only on the nonzero path.
 # Preserve source raw group word (including unique raw 300) and validate
 # its normalized logical group; no generic motion argument coercion.
 if int(site.get("callee",-1))==100040:
  var raw:Variant=a.get("raw_stack")
  if not raw is Array or raw.size()!=3 or not _entry._number(raw[0],0,4294967295,true) or not raw[1] is Dictionary or not raw[1].get("literal") is String or not _entry._number(raw[2],0,5,true) or a.operations.size()!=1 or a.wait!="none":return false
  var m:Variant=a.operations[0]
  if not m is Dictionary or m.get("method")!="motion" or not m.get("args") is Dictionary or m.args.size()!=4:return false
  if not _entry._number(m.args.get("group"),0,1,true) or int(m.args.group)!=(0 if int(raw[0])==0 else 1) or not _entry._number(m.args.get("slot"),0,5,true) or int(m.args.slot)!=int(raw[2]) or m.args.get("source_text")!=raw[1].literal or not _entry._number(m.args.get("default_ms"),0,0,true):return false
 for op:Variant in a.operations:
  if not op is Dictionary or op.get("method") not in METHODS or not op.get("args") is Dictionary or not op.get("bindings",{}) is Dictionary:
   return false
  for key:Variant in op.get("bindings",{}):
   if not key is String or not _caps._descriptor(op.bindings[key]):return false
  if op.method=="background_effect" and op.args.get("op") in ["background_named_camera_path","background_ancillary_camera_path"]:
   if site.get("callee")!=76184 or a.operations.size()!=1 or a.wait!="complete" or not a.get("raw_stack") is Array or a.raw_stack.size()!=17 or not NamedCamera.valid(op.args):return false
   var flattened:Array=[]
   for raw:Variant in a.raw_stack:flattened.append(raw.get("literal") if raw is Dictionary else raw)
   for i:int in range(17):
    if flattened[i]!=op.args.source_raw[i]:return false
   if op.args.get("op")=="background_ancillary_camera_path":
    var idx:int=NamedCamera.advanced_index(flattened)
    if idx<0 or (idx==0 and (scene!="s01_02e.sob" or int(site.offset)!=18252)) or (idx==1 and (scene!="s01_02e.sob" or int(site.offset)!=18412)) or (idx==2 and (scene!="s01_04m2.sob" or int(site.offset)!=1428)):return false
   if op.args.get("source_kind","named")=="bound_base":
    if not op.get("bindings",{}).is_empty():return false
   else:
    if op.get("bindings",{}).size()!=1 or not op.bindings.has(op.args.named_asset_key):return false
    var desc:Dictionary=op.bindings[op.args.named_asset_key]
    if not NamedCamera.valid_descriptor(desc,op.args.named_asset_key):return false
   var gates:Array=a.args.get("source_gates",[a.args.source_gate] if a.args.has("source_gate") else [])
   if not gates.any(func(g):return g.get("flag")==905 and g.get("equals")==0):return false
  if op.method in ["portrait_effect","portrait_zoom"]:
   var raw:Variant=a.get("raw_stack")
   var gates:Array=a.args.get("source_gates",[a.args.source_gate] if a.args.has("source_gate") else [])
   if not gates.any(func(g):return g.get("flag")==905 and g.get("equals")==0):return false
   if a.operations.size()!=1 or not raw is Array or a.wait!="none" or not op.get("bindings",{}).is_empty():return false
   if op.method=="portrait_effect":
    if site.get("callee")!=88580 or raw.size()!=3 or not _entry._number(raw[0],0,1,true) or not _entry._number(raw[1],0,524288,true) or not _entry._number(raw[2],0,5,true) or int(raw[0]) not in [0,1] or int(raw[2]) not in range(6) or int(raw[1]) not in PortraitFX.SOURCE_INPUTS:return false
    if op.args.size()!=3 or op.args.get("group")!=raw[0] or op.args.get("slot")!=raw[2] or op.args.get("effect_word")!=raw[1]:return false
   else:
    if site.get("callee")!=103332 or raw.size()!=6 or not raw[2] is Dictionary or not raw[3] is Dictionary:return false
    if int(raw[1])==1 and (scene!="s03_05a.sob" or int(site.offset)!=9404):return false
    if op.args.size()!=6 or op.args.get("group")!=raw[0] or op.args.get("mode")!=raw[1] or op.args.get("source_pivot")!=raw[2].get("literal") or op.args.get("source_scale")!=raw[3].get("literal") or op.args.get("duration_ms")!=raw[4] or op.args.get("slot")!=raw[5] or not PortraitFX.zoom_spec(op.args):return false
  if op.method=="dynamic_background_prepare":
   if not DynamicSelector.new()._valid_args(op.args,op.get("bindings",{})):return false
   var raw:Variant=a.get("raw_stack")
   var helper:int=int(site.get("callee",-1))
   if not raw is Array:return false
   if helper==42448:
    if raw.size()!=3 or raw[0]!=op.args.group or raw[1]!=op.args.variant or raw[2]!=op.args.number:return false
   elif helper in [108336,109552]:
    if raw.size()!=6 or op.args.group!=1 or raw[4]!=op.args.variant or raw[5]!=op.args.number:return false
   else:return false
  if op.method in ["transition","transition_wait"]:
   var spec:Variant=op.args.get("spec")
   if not spec is Dictionary or spec.get("site")!=site or spec.get("helper")!=site.get("callee") or not spec.get("raw_stack") is Array or spec.get("verified_source_cue")!=true:
    return false
   if op.method=="transition" and spec.get("backend")!="approx_realtime":return false
   if spec.has("prepare_asset_key_from"):
    if spec.prepare_asset_key_from!="dynamic_background_prepare" or spec.get("prepared_by_source")!=true:return false
    var dyn:Array=a.operations.filter(func(o):return o.get("method")=="dynamic_background_prepare")
    if dyn.size()!=1 or a.operations.find(dyn[0])>=a.operations.find(op):return false
    for key:Variant in dyn[0].args.choices:
     if not op.get("bindings",{}).has(key) or op.bindings[key]!=dyn[0].bindings[key]:return false
 return true
func _prior_line(scene:String,anchor:String)->String:
 var result:String=""
 for id:String in _entry._docs.get(scene,{}):
  if id==anchor:return result
  if _entry._docs[scene][id].get("kind")=="line":result=id
 return result
func _valid_prior(scene:String,prior:Variant)->bool:
 if not prior is Dictionary or prior.get("no_visible_layers")!=true:return false
 for key:Variant in prior:
  if key not in ["no_visible_layers","source_descriptor","legacy_step_id","legacy_product_asset"]:return false
 if prior.has("source_descriptor") and not _caps._descriptor(prior.source_descriptor):return false
 if prior.has("legacy_step_id") or prior.has("legacy_product_asset"):
  if not prior.get("legacy_step_id") is String or not prior.get("legacy_product_asset") is String:return false
  var a:Dictionary=_entry._step(scene,prior.legacy_step_id)
  if a.get("kind")!="action" or a.get("command")!="stage.background" or a.get("origin",{}).get("system")!="legacy_production" \
   or a.get("priority")!="production_fallback" or a.get("fallback_domain")!="background" or a.get("media",{}).get("product_asset")!=prior.legacy_product_asset:return false
 return prior.has("source_descriptor") or prior.has("legacy_step_id")
func _valid_gates(args:Dictionary)->bool:
 for k:Variant in args:
  if k not in ["program_id","source_gate","source_gates"]:return false
 if args.has("source_gate") and args.has("source_gates"):return false
 var guards:Variant=args.get("source_gates",[args.source_gate] if args.has("source_gate") else [])
 if not guards is Array:return false
 if args.has("source_gates") and guards.is_empty():return false
 var seen:Dictionary={}
 for g:Variant in guards:
  if not g is Dictionary or g.size()!=2 or not _entry._number(g.get("flag"),0,2147483647,true) or (g.has("equals")==g.has("not_equals")):return false
  var n:int=int(g.flag)
  if seen.has(n) or not _entry._number(g.get("equals",g.get("not_equals")),-2147483648,4294967295,true):return false
  seen[n]=true
 return true
func gate_status(args:Dictionary,flags:Variant)->String:
 if not flags is Dictionary:return "unknown"
 var guards:Array=args.get("source_gates",[args.source_gate] if args.has("source_gate") else [])
 var result:String="enabled"
 for g:Dictionary in guards:
  var key:String=str(int(g.flag))
  if not flags.has(key) or not _entry._number(flags[key],-2147483648,4294967295,true):return "unknown"
  if g.has("equals") and flags[key]!=g.equals:result="disabled"
  if g.has("not_equals") and flags[key]==g.not_equals:result="disabled"
 return result
func enabled(args:Dictionary,flags:Variant)->bool:return gate_status(args,flags)=="enabled"
## Nonmutating Stage preflight: exact initial independent source recipe and
## all content-addressed bindings of the alternate scene must be available.
func _preflight_picture(catalog,desc:Dictionary,verified_paths:Dictionary)->bool:
 if catalog.has_method("preflight_ot_picture"):return catalog.preflight_ot_picture(desc,verified_paths)
 return catalog.texture(desc)!=null

func preflight_inherited(scene:String,pin:Dictionary,flags:Dictionary,catalog)->Dictionary:
 if not last_error.is_empty() or catalog==null or not _has_scene(scene):return {"ok":false}
 var route:Dictionary=pin.get("initial_source_route",{})
 if route.get("mode") not in ["inherited_actual_source_tail","chapter01_visible_only_inherited"] or flags.get("905")!=0 or not flags.get("864") is int:return {"ok":false}
 var ordered:Array=[];var ui_ids:Array=[]
 var actions:=_scene(scene)
 if not last_error.is_empty():return {"ok":false}
 for a:Dictionary in actions.values():
  if a.operations.size()==1 and a.operations[0].method=="ui_textbox":ui_ids.append(a.id)
  else:ordered.append(a)
 if ordered.size()!=pin.alternate_program_action_ids.size() or ui_ids.size()!=pin.preserve_default_program_UI_ids.size():return {"ok":false}
 ordered.sort_custom(func(a,b):return int(a.origin_site.offset)<int(b.origin_site.offset))
 var first:Variant=route.get("first_original_source_operations")
 if not first is Array or first.is_empty() or first.size()>ordered.size():return {"ok":false}
 for i:int in first.size():
  for k:String in ["id","origin_site","args","operations","wait"]:
   if first[i].get(k)!=ordered[i].get(k):return {"ok":false}
 var checked:Dictionary={}
 var verified_paths:Dictionary={}
 var action_ids:Variant=preload("res://fast/actions.gd").index(pin.alternate_program_action_ids)
 for row:Dictionary in ordered:
  if row.id not in action_ids:return {"ok":false}
  for op:Dictionary in row.operations:
   var approved := Pictures.bind_operation(catalog,scene,row.origin_site,op)
   if not approved.ok:return {"ok":false,"reason":approved.status,"picture":approved}
   for desc:Dictionary in approved.bindings.values():
    var key:String=JSON.stringify(desc)
    if checked.has(key):continue
    if desc.get(Pictures.MARKER)==true:
     if not _preflight_picture(catalog,desc,verified_paths):return {"ok":false,"reason":"ot_picture_rendition_unavailable","picture":desc.image_selection_request}
     checked[key]=true
     continue
    for res:String in desc.files.values():
     var path:String=_entry._root.path_join(res.trim_prefix("res://"))
     if not FastArchive.file_exists(path):path=res
     if not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=res.get_file().get_basename():return {"ok":false}
     _media[res]=true
    if catalog.texture(desc)==null:return {"ok":false}
    checked[key]=true
 var ui_set:Variant=preload("res://fast/actions.gd").index(pin.preserve_default_program_UI_ids) if not ui_ids.is_empty() else []
 for id:String in ui_ids:
  if id not in ui_set:return {"ok":false}
 return {"ok":true,"checked_bindings":checked.size()}

func preflight_whole(scene:String,pin:Dictionary,flags:Dictionary,catalog)->Dictionary:
 if not last_error.is_empty() or catalog==null or not _has_scene(scene):return {"ok":false,"reason":"whole_upgrade_program_unavailable"}
 var actions:Dictionary=_scene(scene);var route:Variant=pin.get("initial_source_route")
 if not last_error.is_empty():return {"ok":false,"reason":"whole_upgrade_program_unavailable"}
 if not route is Dictionary or route.get("required_actual_G905")!=0 or route.get("required_actual_G864_known")!=true or route.get("true_original_scene_entry_required")!=true or route.get("independent_target_clear_group1")!=true or not route.get("prelude") is Array:return {"ok":false,"reason":"whole_upgrade_initial_route_unproved"}
 if not flags.get("905") is int or flags["905"]!=0 or not flags.get("864") is int:return {"ok":false,"reason":"whole_upgrade_source_flags_unbound"}
 if flags["864"]==0 and route.has("disabled_prelude_actual_tail"):
  var proof:Variant=pin.get("actual_disabled_prelude_receipt")
  if not proof is Dictionary or proof.get("contract")!=route.disabled_prelude_actual_tail:return {"ok":false,"reason":"whole_upgrade_disabled_prelude_actual_tail_unbound"}
 var expected:Array=route.prelude.duplicate(true)
 expected.append(route.get("seed"));expected.append(route.get("seed_wait"))
 if route.prelude.size() not in [0,2] or not pin.get("alternate_program_action_ids") is Array or not pin.get("preserve_default_program_UI_ids") is Array:return {"ok":false,"reason":"whole_upgrade_route_shape_invalid"}
 var ordered:Array=[];var ui_ids:Array=[]
 for a:Dictionary in actions.values():
  if a.operations.size()==1 and a.operations[0].method=="ui_textbox":ui_ids.append(a.id)
  else:ordered.append(a)
 if ordered.size()!=pin.alternate_program_action_ids.size() or ui_ids.size()!=pin.preserve_default_program_UI_ids.size():return {"ok":false,"reason":"whole_upgrade_program_row_count_mismatch"}
 var action_ids:Variant=preload("res://fast/actions.gd").index(pin.alternate_program_action_ids)
 for a:Dictionary in ordered:
  if a.id not in action_ids:return {"ok":false,"reason":"whole_upgrade_program_id_unbound"}
 var ui_set:Variant=preload("res://fast/actions.gd").index(pin.preserve_default_program_UI_ids) if not ui_ids.is_empty() else []
 for id:Variant in ui_ids:
  if id not in ui_set:return {"ok":false,"reason":"whole_upgrade_preserved_UI_unbound"}
 ordered.sort_custom(func(a,b):return int(a.origin_site.offset)<int(b.origin_site.offset))
 if ordered.size()<expected.size():return {"ok":false,"reason":"whole_upgrade_initial_rows_missing"}
 for i:int in expected.size():
  var ep:Variant=expected[i];var row:Dictionary=ordered[i]
  if not ep is Dictionary:return {"ok":false,"reason":"whole_upgrade_initial_row_invalid"}
  for key:String in ["id","origin_site","args","operations","wait"]:
   if ep.get(key)!=row.get(key):return {"ok":false,"reason":"whole_upgrade_initial_row_pin_mismatch"}
  var gate:String=gate_status(row.args,flags)
  if gate!="enabled" and not (i<route.prelude.size() and gate=="disabled" and row.get("approx_guard_skip",false)==true):return {"ok":false,"reason":"whole_upgrade_initial_gate_unproved"}
 var seed:Dictionary=ordered[route.prelude.size()];var endpoint:Dictionary=ordered[route.prelude.size()+1]
 if seed.operations.size()!=1 or endpoint.operations.size()!=1 or seed.operations[0].method!="transition" or endpoint.operations[0].method!="transition_wait" or seed.wait!="none" or endpoint.wait!="complete":return {"ok":false,"reason":"whole_upgrade_seed_pair_invalid"}
 var spec:Dictionary=seed.operations[0].args.spec;var raw:Array=spec.raw_stack;var ws:Dictionary=endpoint.operations[0].args.spec
 if int(spec.helper) not in [108632,108336,109848,109552] or raw.size()<5 or raw[1]!=0 or spec.has("prepared_by_source") or spec.has("prepare_asset_key_from") or int(ws.helper)!=105816 or ws.raw_stack.size()!=2 or ws.raw_stack[0]!=0 or ws.raw_stack[1]!=1:return {"ok":false,"reason":"whole_upgrade_seed_not_independent"}
 if not spec.get("prepare_asset_key") is String or spec.prepare_asset_key.is_empty():
  if int(spec.helper) not in [108336,109552] or raw.size()!=6 or raw[4]!=0 or raw[5]!=0:return {"ok":false,"reason":"whole_upgrade_seed_target_unbound"}
 elif not seed.operations[0].get("bindings",{}).has(spec.prepare_asset_key):return {"ok":false,"reason":"whole_upgrade_seed_target_unbound"}
 var checked:Dictionary={}
 var verified_paths:Dictionary={}
 for row:Dictionary in ordered:
  for op:Dictionary in row.operations:
   var approved := Pictures.bind_operation(catalog,scene,row.origin_site,op)
   if not approved.ok:return {"ok":false,"reason":approved.status,"picture":approved}
   for desc:Dictionary in approved.bindings.values():
    var key:String=JSON.stringify(desc)
    if checked.has(key):continue
    if desc.get(Pictures.MARKER)==true:
     if not _preflight_picture(catalog,desc,verified_paths):return {"ok":false,"reason":"ot_picture_rendition_unavailable","picture":desc.image_selection_request}
     checked[key]=true
     continue
    for res:String in desc.files.values():
     var path:String=_entry._root.path_join(res.trim_prefix("res://"))
     if not FastArchive.file_exists(path):path=res
     if not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=res.get_file().get_basename():return {"ok":false,"reason":"whole_upgrade_media_unavailable:"+res}
     _media[res]=true
    if catalog.texture(desc)==null:return {"ok":false,"reason":"whole_upgrade_media_decode_failed"}
    checked[key]=true
 return {"ok":true,"seed_id":seed.id,"wait_id":endpoint.id,"checked_bindings":checked.size()}

func resolve(location:Dictionary,action:Dictionary,catalog)->Dictionary:
 if not last_error.is_empty():return _fallback(last_error)
 if location.get("source")!="OT" or not location.get("scene") is String or location.get("step")!=action.get("id") or not location.get("visit_id") is String \
  or not location.get("epoch") is String or action.get("command")!=COMMAND or action.get("kind")!="action" or action.get("verified_source_cue")!=true \
  or action.get("status","selected")!="selected" or action.get("origin",{}).get("system")!="original_source":
  return _fallback("ot_approx_source_action_unverified")
 var row:Dictionary=_scene(location.scene).get(action.id,{})
 if not last_error.is_empty():return _fallback(last_error)
 if row.is_empty() or row.args!=action.get("args") or row.origin_site!=action.get("origin",{}).get("site") or row.wait!=action.get("wait"):
  return _fallback("ot_approx_action_pin_mismatch")
 for key:String in ["approx_chain","approx_source_predecessor","approx_guard_skip","source_scope_required_flags","source_suffix_scope","source_ui_entry"]:
  if row.get(key)!=action.get(key):return _fallback("ot_approx_context_metadata_mismatch:"+key)
 if row.has("source_ui_entry"):
  if not UIEntry.receipt_matches(row,location,action.get("source_ui_entry_receipt")) or action.get("source_flags",{}).get("892")!=0:
   return _fallback("ot_approx_ui_entry_receipt_unproved")
 if row.has("source_scope_required_flags"):
  var receipt:Variant=action.get("source_scope_receipt")
  if not receipt is Dictionary or receipt.get("schema")!="ot-normal-G892-visit/1" or receipt.get("scene")!=location.scene or receipt.get("epoch")!=location.epoch or receipt.get("visit_id")!=location.visit_id or receipt.get("G892")!=0 or action.get("source_flags",{}).get("892")!=0:
   return _fallback("ot_approx_normal_G892_visit_unproved")
 var gate:String=gate_status(row.args,action.get("source_flags",{}))
 if gate=="disabled" and row.get("approx_guard_skip",false)==true:
  return {"ok":true,"status":"ot_stage_approx_guard_skipped","program_id":row.id}
 if gate!="enabled":return _fallback("ot_approx_source_gate_unverified")
 var chosen_row:Dictionary=row.duplicate(true)
 for op:Dictionary in chosen_row.operations:
  var approved := Pictures.bind_operation(catalog,location.scene,row.origin_site,op)
  if not approved.ok:return Pictures.load_failure(approved.status,approved)
  op.bindings=approved.bindings
  if row.id == "ot-approx:s03_23a.sob:864" and Pictures.enabled(catalog):
   var zz04: Dictionary = Zz04.ot_admitted(catalog, op.bindings.get(Zz04.OT_REQUEST.asset_key, {}))
   if zz04.is_empty():return Pictures.load_failure("ot_zz04_rendition_not_admitted", Zz04.OT_REQUEST)
   op.bindings[Zz04.OT_REQUEST.asset_key] = zz04
  if op.get("method")=="actor":
   for key: String in op.bindings:
    var asset: Dictionary=op.bindings[key]
    op.bindings[key]=catalog.admit_pc_portrait(asset,asset.get("image_selection_request",{}))
  for desc:Dictionary in op.bindings.values():
   if desc.get(Pictures.MARKER)==true:
    if catalog.texture(desc)==null:return Pictures.load_failure("ot_picture_rendition_unavailable",desc.image_selection_request)
    continue
   for res:String in desc.files.values():
    if not _media.has(res):
     var path:String=_entry._root.path_join(res.trim_prefix("res://"))
     if not FastArchive.file_exists(path):path=res
     if not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=res.get_file().get_basename():return _fallback("ot_approx_bound_media_unavailable:"+res)
     _media[res]=true
   if catalog.texture(desc)==null:return _fallback("ot_approx_bound_media_decode_failed")
 return {"ok":true,"status":"ot_approx_program_admitted","row":chosen_row}
func _fallback(reason:String)->Dictionary:return {"ok":true,"status":"ot_stage_approx_fallback","reason":reason}
func _fail(reason:String)->bool:
 last_error=reason;_scenes={};return false

