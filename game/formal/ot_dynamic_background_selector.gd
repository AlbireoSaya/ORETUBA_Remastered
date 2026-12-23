extends RefCounted
## Visual-only source H82 choice companion. Never reads/writes plot flags or
## plot random generator. Host verifies source cue and actual Stage media bytes
## before calling. Exact H82 receipt preferred; deterministic approved reference
## sampling only if native result unavailable.
const SCHEMA:="ot-visual-bg-selector/1"
var _choices:Dictionary={}
func _bad(reason:String)->Dictionary:return {"ok":false,"reason":reason}
func _int(v:Variant,lo:int,hi:int)->bool:
 return (v is int or v is float) and float(v)==floorf(float(v)) and v>=lo and v<=hi
func _scope(location:Dictionary)->Dictionary:
 if location.get("source")!="OT" or not location.get("scene") is String or not location.get("epoch") is String or not location.get("visit_id") is String or location.epoch.is_empty() or location.visit_id.is_empty() or location.get("source_guard_verified")!=true:
  return {}
 var step:Variant=location.get("step")
 if not step is String or not step.begins_with("ot-approx:"+location.scene+":"):return {}
 var pc_text:String=step.get_slice(":",2)
 if not pc_text.is_valid_int() or int(pc_text)<0:return {}
 return {"source":"OT","scene":location.scene,"visit_id":location.visit_id,"program_id":step,"pc":int(pc_text)}
func _key(scope:Dictionary)->String:
 # Epoch changes when history is rebased; persisted visit+source site identity
 # remains stable within Stage snapshot. Reset selector on genuine new game.
 return "%s|%s|%s"%[scope.scene,scope.visit_id,scope.program_id]
func _valid_args(args:Dictionary,bindings:Dictionary)->bool:
 if args.get("selector")!="H82_mod_8" or not _int(args.get("number"),6,7) or not _int(args.get("variant"),0,2) or not _int(args.get("group"),0,1) or not args.get("choices") is Array or args.choices.size()!=8 or bindings.size()!=8:return false
 var stem:String="bg%02d"%int(args.number)+("" if args.variant==0 else "a" if args.variant==1 else "b")
 for i in range(8):
  var key:String="OT:PIC.LPK/%s_%d.elg"%[stem,i]
  if args.choices[i]!=key or not bindings.has(key):return false
  var d:Variant=bindings[key]
  if not d is Dictionary or d.get("asset_key")!=key or not d.get("geometry") is Dictionary or not d.get("files") is Dictionary or d.files.is_empty():return false
 return true
func _exact_native_index(scope:Dictionary,receipt:Dictionary)->int:
 if receipt.is_empty():return -2
 if receipt.get("source")!="OT" or receipt.get("scene")!=scope.scene or receipt.get("visit_id")!=scope.visit_id or receipt.get("program_id")!=scope.program_id or receipt.get("native")!="H82" or receipt.get("bound")!=8 or receipt.get("verified_native_receipt")!=true or not _int(receipt.get("index"),0,7):
  return -1
 return int(receipt.index)
func choose(args:Dictionary,bindings:Dictionary,location:Dictionary,native_receipt:Dictionary={}) -> Dictionary:
 var scope:=_scope(location)
 if scope.is_empty() or not _valid_args(args,bindings):return _bad("source_visual_selector_unverified")
 var native:=_exact_native_index(scope,native_receipt)
 if native==-1:return _bad("source_H82_receipt_invalid")
 var cache_key:=_key(scope)
 var prev:Dictionary=_choices.get(cache_key,{})
 if not prev.is_empty():
  if prev.get("number")!=args.number or prev.get("variant")!=args.variant or prev.get("group")!=args.group or prev.get("choices")!=args.choices or (native>=0 and native!=int(prev.index)):
   return _bad("persisted_visual_choice_conflicts")
  return {"ok":true,"status":"visual_selector_cached","asset_key":prev.asset_key,"index":prev.index,"fidelity":prev.fidelity}
 var chosen:int=native
 var fidelity:="source_H82_exact_receipt"
 if native<0:
  # This is an isolated visual reference draw, never source/plot RNG.
  var seed:String="%s|%s|%d|%d"%[location.epoch,cache_key,int(args.number),int(args.variant)]
  chosen=seed.sha256_text().substr(0,8).hex_to_int()%8
  fidelity="approved_approximate_visual_H82_sampling"
 var selected:String=args.choices[chosen]
 _choices[cache_key]={"scope":scope,"number":int(args.number),"variant":int(args.variant),"group":int(args.group),"choices":args.choices.duplicate(true),"index":chosen,"asset_key":selected,"fidelity":fidelity}
 return {"ok":true,"status":"visual_selector_new","asset_key":selected,"index":chosen,"fidelity":fidelity}
func snapshot()->Dictionary:
 return {"schema":SCHEMA,"choices":_choices.duplicate(true)}
func restore(v:Dictionary)->bool:
 if v.get("schema")!=SCHEMA or not v.get("choices") is Dictionary:return false
 var checked:Dictionary={}
 for k:Variant in v.choices:
  var d:Variant=v.choices[k]
  if not k is String or not d is Dictionary or not d.get("scope") is Dictionary:return false
  var s:Dictionary=d.scope
  if s.get("source")!="OT" or not s.get("scene") is String or not s.get("visit_id") is String or not s.get("program_id") is String or s.program_id!="ot-approx:%s:%d"%[s.scene,int(s.get("pc",-1))] or _key(s)!=k:return false
  if not _int(d.get("number"),6,7) or not _int(d.get("variant"),0,2) or not _int(d.get("group"),0,1) or not _int(d.get("index"),0,7) or not d.get("choices") is Array or d.choices.size()!=8 or d.get("fidelity") not in ["source_H82_exact_receipt","approved_approximate_visual_H82_sampling"]:return false
  var stem:String="bg%02d"%int(d.number)+("" if d.variant==0 else "a" if d.variant==1 else "b")
  for idx in range(8):
   if d.choices[idx]!="OT:PIC.LPK/%s_%d.elg"%[stem,idx]:return false
  if d.get("asset_key")!=d.choices[int(d.index)]:return false
  checked[k]=d.duplicate(true)
 _choices=checked
 return true
func reset()->void:_choices.clear()
