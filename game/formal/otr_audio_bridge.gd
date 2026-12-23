extends RefCounted
## Presentation entry point for a source-admitted OTR audio action. Never
## creates an OTR controller or authors a source-gate/setting.
const Runtime=preload("res://formal/otr_audio_runtime.gd")
const Settings=preload("res://formal/otr_audio_reference_context.gd")
const Stock=preload("res://formal/otr_route_stock_audio.gd")
const COMMAND="otr.source_audio"
var runtime=Runtime.new()
var stock=Stock.new()
func configure(data_root:String,manifest:Dictionary)->bool:
 return runtime.configure(data_root,manifest)
func clear(host)->void:runtime.clear(host)
func _bad(reason:String)->Dictionary:return {"ok":false,"status":reason}
func _source_context(location:Dictionary,action:Dictionary,row:Dictionary)->Dictionary:
 var c:Variant=action.get("otr_source_audio_context")
 if not c is Dictionary or c.get("schema")!="otr-source-audio-context/1" or c.get("source_owner_admitted")!=true or not c.get("source_owner") is String or c.source_owner.is_empty():return {}
 for key:String in ["source","scene","epoch","visit_id"]:
  if c.get(key)!=location.get(key):return {}
 if c.get("source")!="OTR" or c.get("scene")!=row.scene or c.get("source_pc")!=row.origin_site.start or c.get("record_sha256")!=row.origin_site.sha256:return {}
 return c.duplicate(true)
func _provider(base:Dictionary,provider:Variant)->Dictionary:
 var x:Variant=provider.call() if provider is Callable and provider.is_valid() else provider
 if not x is Dictionary or x.is_empty():return {}
 # The Player token provider returns no values when superseded. Source
 # settings and dynamically sampled pump/cancel are distinct from the
 # Session-stamped actual source owner/cursor in the immutable action.
 var s:Variant=x.get("otr_audio_settings")
 var live:Variant=x.get("otr_source_audio_live")
 if not s is Dictionary or not live is Dictionary or live.get("epoch")!=base.epoch or live.get("visit_id")!=base.visit_id or live.get("source_owner")!=base.source_owner or live.get("source_pc")!=base.source_pc:return {}
 var c=base.duplicate(true);c["settings"]=s
 for k:String in ["pump_alive","cancel_pressed","ctx_64F2_slot8","ctx_755C","ctx_4F4"]:
  if live.has(k):c[k]=live[k]
 return c
func execute(host,location:Dictionary,action:Dictionary,provider:Variant)->Dictionary:
 if action.get("command")!=COMMAND or action.get("kind")!="action" or action.get("verified_source_cue")!=true or action.get("id")!=location.get("step") or action.get("origin",{}).get("system")!="original_source" or not action.get("args") is Dictionary or action.args.size()!=1:return _bad("otr_audio_source_action_unverified")
 var id:String=action.args.get("program_id","")
 var row:Dictionary=runtime.program.lookup(id)
 if row.is_empty() or id!=action.id or row.origin_site!=action.get("origin",{}).get("site") or location.get("source")!="OTR" or location.get("scene")!=row.scene:return _bad("otr_audio_source_record_unverified")
 var base=_source_context(location,action,row)
 if base.is_empty():return _bad("otr_audio_source_owner_unverified")
 var sample=_provider(base,provider)
 var conf=Settings.new()
 if sample.is_empty() or not conf.configure(sample.get("settings",{})):return _bad("otr_audio_source_settings_unverified")
 if not runtime.bind_owner(base.epoch,base.source_owner):return _bad("otr_audio_source_owner_conflict")
 return await runtime.run(host,location,id,Callable(self,"_provider").bind(base,provider))
