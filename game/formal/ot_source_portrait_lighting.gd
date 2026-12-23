extends RefCounted
## Original source lighting state helper. This is not a Session controller.
## Caller must provide actual source G787/G788 state and accepted source
## background-bind receipts; never manufacture defaults from absent old saves.
const SCHEMA:="ot-source-portrait-lighting/1"
var pages:Array=[{},{}]
func _bad(reason:String)->Dictionary:return {"ok":false,"reason":reason}
func _int(v:Variant,lo:int,hi:int)->bool:
 return (v is int or v is float) and float(v)==floorf(float(v)) and v>=lo and v<=hi
func initialize_fresh_source_game()->void:
 # Exact SOB1 declarations. Never call for arbitrary scene entry or old bookmark.
 pages=[{"number":-1,"variant":0},{"number":-1,"variant":0}]
func bind_numbered(group:int,number:int,variant:int,same_source_reuse:bool=false)->Dictionary:
 if not group in [0,1] or not _int(number,0,999) or not _int(variant,0,4294967295):return _bad("source_number_variant_unbound")
 if same_source_reuse:
  return {"ok":true,"status":"source_same_name_reuse_retains_metadata"} if not pages[group].is_empty() else _bad("source_reuse_metadata_unavailable")
 if number==0:
  # Original zero prepares solid black; pure color clears number and retains variant.
  return bind_named_or_solid(group,false)
 pages[group]={"number":number,"variant":variant}
 return {"ok":true,"status":"source_numbered_metadata_registered"}
func bind_named_or_solid(group:int,same_source_reuse:bool=false)->Dictionary:
 if not group in [0,1]:return _bad("source_group_unbound")
 if same_source_reuse:
  return {"ok":true,"status":"source_same_name_reuse_retains_metadata"} if not pages[group].is_empty() else _bad("source_reuse_metadata_unavailable")
 # Named/solid clears original number; exact old variant is retained, not reset.
 if pages[group].is_empty():pages[group]={"number":-1}
 else:pages[group]["number"]=-1
 return {"ok":true,"status":"source_non_numbered_metadata_registered"}
func copy_front_to_back()->void:
 pages[1]=pages[0].duplicate(true)
func swap_logical_groups()->void:
 pages=[pages[1],pages[0]]
func default_effect_for_new_actor(group:int,actual_flags:Dictionary)->Dictionary:
 if not group in [0,1] or not _int(actual_flags.get("787"),0,2) or not _int(actual_flags.get("788"),-2147483648,4294967295):return _bad("actual_source_lighting_flags_unavailable")
 var g787:int=int(actual_flags["787"]);var g788:int=int(actual_flags["788"])
 if g787 in [1,2]:
  return {"ok":true,"effect_word":g787+4,"basis":"source_G787_priority"}
 if g788==0:return {"ok":true,"effect_word":0,"basis":"source_default_original_color"}
 var page:Dictionary=pages[group]
 if not _int(page.get("number"),-1,999):return _bad("actual_source_group_background_number_unavailable")
 if int(page.number)<0:return {"ok":true,"effect_word":0,"basis":"source_named_or_solid_no_auto_tint"}
 if not _int(page.get("variant"),0,4294967295):return _bad("actual_source_group_background_variant_unavailable")
 var variant:int=int(page.variant)
 return {"ok":true,"effect_word":variant+4 if variant in [1,2] else 0,"basis":"source_G788_numbered_variant"}
func snapshot()->Dictionary:return {"schema":SCHEMA,"pages":pages.duplicate(true)}
func restore(v:Dictionary)->bool:
 if v.get("schema")!=SCHEMA or not v.get("pages") is Array or v.pages.size()!=2:return false
 var pp:Array=[]
 for d:Variant in v.pages:
  if not d is Dictionary:return false
  if not d.is_empty() and (not _int(d.get("number"),-1,999) or (d.has("variant") and not _int(d.variant,0,4294967295))):return false
  pp.append(d.duplicate(true))
 pages=pp;return true
func invalidate_unknown_legacy_page(group:int)->void:
 if group in [0,1]:pages[group]={}
