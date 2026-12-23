extends RefCounted
const FastArt := preload("res://fast/art.gd")
## Old active slot-7 resume only, never creates a new source SE visit.
const SCENE="s01_02a.sob"
const ROWS={
 "line-320":{"address":14040,"write_pc":14012,"sha":"ed9a8959508afa6a1ff9e91aad5eefccc27be0c06aef67b8256d91e736c02611"},
 "line-833":{"address":36496,"write_pc":36468,"sha":"722a0fc805889e2ad5ed1a95af20d98434ff11abe8e09f89ffdf77b1adf2f2c9"}
}
static func _number(v:Variant)->bool:return (v is int or v is float) and is_finite(float(v))
static func _word(v:Variant)->bool:return _number(v) and v==int(v)
static func target(context:Dictionary)->bool:
 var ref:Variant=context.get("reference")
 if not ref is Dictionary or ref.get("source")!="OT" or ref.get("scene")!=SCENE or not ROWS.has(ref.get("step")) or not ref.get("epoch") is String or ref.epoch.is_empty() or not ref.get("visit_id") is String or ref.visit_id.is_empty():return false
 return context.get("schema")=="ot-legacy-active-g850-restore/1" and context.get("source_address")==ROWS[ref.step].address
static func descriptor_claimed(value:Dictionary)->bool:
 var d:Variant=value.get("ot_reference_g850",{})
 if not d is Dictionary:return true
 if d.is_empty():return false
 if d.get("schema")!="ot-reference-g850/1" or not d.get("owner") is Dictionary or not d.get("pending") is Dictionary:return true
 return not d.owner.is_empty() or not d.pending.is_empty()
static func admit(host,value:Dictionary,context:Dictionary)->Dictionary:
 if not target(context) or descriptor_claimed(value) or host._muted or host._catalog==null:return {}
 var flags:Variant=context.get("flags");var settings:Variant=context.get("settings")
 if not flags is Dictionary or not settings is Dictionary:return {}
 for key:String in ["905","914","915"]:
  if not _word(flags.get(key)) or flags[key]!=0:return {}
 if not _word(settings.get("H9_3_2")) or settings.H9_3_2!=1 or not _word(settings.get("H9_3_6")) or settings.H9_3_6<1 or settings.H9_3_6>256 or not _word(settings.get("H9_0_13")) or settings.H9_0_13!=0 or not _word(settings.get("app_EB8")) or settings.app_EB8 not in [0,1] or context.get("skip_held")!=false:return {}
 var s:Variant=value.get("sounds",{}).get("se:7",{})
 if not s is Dictionary or s.has("ot_se_descriptor") or not s.get("path") is String or s.get("loop")!=false or not _number(s.get("position")) or s.position<0 or not _number(s.get("volume_db")) or s.volume_db>0 or s.volume_db<-100:return {}
 var row:Dictionary=ROWS[context.reference.step]
 var path:String=s.path
 if not path.begins_with("res://media/") or path.contains("..") or path.contains("\\") or path.trim_prefix("res://").contains(":") or not path.ends_with(".ogg"):return {}
 var physical:String=host._catalog.physical_path(path)
 if physical.is_empty() or not FastArt.exists(physical) or FastArt.source_sha(physical)!=row.sha:return {}
 var stream:AudioStream=host._catalog.audio(path)
 if not stream is AudioStreamOggVorbis or stream.get_length()<=0.0 or float(s.position)>=stream.get_length():return {}
 # Preserve the actual old saved gain, but never exceed the current source
 # setting's bounded reference cap. No native H647 gain law claimed.
 var volume:float=minf(float(s.volume_db),linear_to_db(float(settings.H9_3_6)/256.0))
 return {"reference":context.reference.duplicate(true),"path":path,"position":float(s.position),"volume_db":volume,"source_sha256":row.sha,"source_write_pc":row.write_pc}
static func matches(owner:Dictionary,location:Dictionary)->bool:
 if owner.is_empty():return false
 for key:String in ["source","scene","step","epoch","visit_id"]:
  if owner.reference.get(key)!=location.get(key):return false
 return true
