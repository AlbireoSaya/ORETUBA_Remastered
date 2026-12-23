extends RefCounted
## Exact literal source shape, with explicit approximate raster backend separate
## from declaration, owner and source timing semantics. JSON u32 words remain exact.
const Clock=preload("res://ot_transition_clock.gd")
static func whole(v:Variant)->bool:
 return (v is int or (v is float and is_finite(v) and v==floor(v))) and v>=0 and v<=4294967295
static func typed(raw:Array)->Array:
 var result:Array=[]
 for v:Variant in raw:
  if whole(v):result.append(int(v))
  elif v is Dictionary and v.get("literal") is String and whole(v.get("value")):
   var d:Dictionary=v.duplicate(true);d.value=int(v.value);result.append(d)
  else:return []
 return result
static func _cross_rule(helper:int,stack:Array,width:int,rule:int,duration:int,default_ms:int)->Dictionary:
 if width<0 or width>65535 or duration<0 or (rule!=4294967295 and (rule<0 or rule>999)):
  return {"ok":false,"reason":"unbound_source_present_words"}
 var r={"ok":true,"kind":"cross" if rule==4294967295 else "rule","duration_ms":default_ms if duration==0 else duration,"swap_at":"end","source_helper":helper,"raw_stack":stack}
 if r.kind=="rule":
  r.merge({"rule_number":rule,"rule_asset_key":"OT:SYS.LPK/rule%03d.elg"%rule,"extent":32 if width==0 else width})
 return r
static func resolve(helper:int,raw:Array)->Dictionary:
 var s:=typed(raw)
 if s.size()!=raw.size():return {"ok":false,"reason":"nonliteral_or_noninteger_stack"}
 if helper==108908 and s.size()==3 and whole(s[0]) and whole(s[1]) and whole(s[2]):
  return _cross_rule(helper,s,s[0],s[1],s[2],1000)
 if helper in [108632,108336] and s.size()==(5 if helper==108632 else 6):
  for n:int in range(4):
   if not whole(s[n]):return {"ok":false,"reason":"source_wrapper_arguments"}
  var r:=_cross_rule(helper,s,s[0],s[2],s[3],1000)
  if not r.ok:return r
  var prep:Dictionary={"appearance_word":s[1],"clear_group1":true}
  if helper==108632:
   if not s[4] is Dictionary:return {"ok":false,"reason":"source_name_unbound"}
   prep.merge({"kind":"named","path":s[4].literal})
  else:
   if not whole(s[4]) or not whole(s[5]):return {"ok":false,"reason":"source_background_number_unbound"}
   prep.merge({"kind":"numbered","variant":s[4],"number":s[5]})
  r.prepare=prep
  return r
 if helper==116144 and s.size()==3 and whole(s[0]) and whole(s[1]) and whole(s[2]):
  var r:=_cross_rule(helper,s,s[0],s[1],s[2],300)
  if r.ok:r.prepare={"kind":"copy_clear_portraits","clear_group1":true}
  return r
 if helper==115772 and s.size()==6 and s[4] is Dictionary and whole(s[0]) and whole(s[1]) and whole(s[2]) and whole(s[3]) and whole(s[5]):
  var r:=_cross_rule(helper,s,s[0],s[1],s[3],300)
  if r.ok:r.prepare={"kind":"externally_prepared_portrait","slot":s[5],"placement_word":s[2],"literal":s[4].literal}
  return r
 if helper==110656 and s.size()==5:
  for x:Variant in s:
   if not whole(x):return {"ok":false,"reason":"filter_nonliteral_source_word"}
  var family:int=int(s[4]);var mode:int=int(s[2])
  var modes:Dictionary={0:[0,2],1:[0,1,3],2:[0],3:[0,1,2,3],4:[0,1,2],5:[0,1],6:[0,1]}
  if not modes.has(family) or not mode in modes[family] or s[0]>65535 or s[1]>65535:
   return {"ok":false,"reason":"filter_source_mode_or_param_unbound"}
  return {"ok":true,"kind":"filter","filter_type":family,"mode":mode,"param_a":int(s[0]),"param_b":int(s[1]),"duration_ms":1000 if s[3]==0 else int(s[3]),"swap_at":"end","source_helper":helper,"raw_stack":s}
 var r:=Clock.resolve_recipe(helper,s)
 if r.get("ok",false) and r.has("prepare"):r.prepare.appearance_word=0
 return r
