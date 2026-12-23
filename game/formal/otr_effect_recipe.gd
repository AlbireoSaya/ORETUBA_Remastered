extends RefCounted
## OTR TOB op96 renderer recipe. No OT helper ID or OT VM flag assumption.
## Caller must prove exact source cursor, actual settings and page ownership.
const KINDS := ["zoomflip","wave","mosaic","rotaxis","rotcenter","addsub","horizontal_blur","scroll"]
static func integer(v:Variant)->bool:
 return v is int or (v is float and is_finite(v) and floor(v)==v)
static func from_source(raw:Array)->Dictionary:
 if raw.size()!=8 or raw.slice(5)!=[null,null,null] or not integer(raw[0]) or not integer(raw[1]) or not integer(raw[2]):return {}
 var kind:=int(raw[0]);var duration:=int(raw[1]);var subtype:=int(raw[2]);var a:Variant=raw[3];var b:Variant=raw[4]
 if kind<0 or kind>=KINDS.size()or duration<0 or duration>60000 or (a!=null and not integer(a))or (b!=null and not integer(b)):return {}
 # Supported original families, not unknown arbitrary user combinations.
 if (kind==0 and not subtype in [0,2,5])or (kind==1 and not subtype in [0,1,3])or (kind==2 and subtype!=0)or (kind==3 and not subtype in [0,1,2,3])or (kind==4 and not subtype in [0,1,2])or (kind in [5,6] and not subtype in [0,1])or (kind==7 and not subtype in [0,2,3]):return {}
 return {"source_native":"op96","raw_stack":raw.duplicate(true),"kind":KINDS[kind],"type":kind,"subtype":subtype,"duration_ms":duration if duration>0 else 1000,"parameter_a":a,"parameter_b":b,"fidelity":"source_family_operands_duration_exact; GPU sampling approximate"}
static func shader_parameters(recipe:Dictionary)->Dictionary:
 # The shader's physical interpolation is deliberately approximate. Keep
 # source words and avoid reinterpreting them as an OT helper's operands.
 var a:Variant=recipe.get("parameter_a");var b:Variant=recipe.get("parameter_b")
 return {"effect_type":recipe.type,"effect_subtype":recipe.subtype,"source_a":float(a) if a!=null else 0.0,"source_b":float(b) if b!=null else 0.0,"phase":0.0}
static func phase_at(recipe:Dictionary,elapsed_ms:int)->float:
 return clampf(float(maxi(0,elapsed_ms))/float(recipe.duration_ms),0.0,1.0)
