extends RefCounted
## Actual target legacy-source audio owner retirement. Never fabricate a
## native previous track or physical lane from a legacy generic player.
static func _active_product_group(host,group:String)->bool:
 for ch:String in host._audio.keys():
  if (group=="bgm"and ch=="bgm")or (group=="se"and ch.begins_with("se:")):
   var p:Variant=host._audio[ch]
   if is_instance_valid(p)and (p.playing or host._audio_suspended):return true
 return false
static func _fallback(reason:String)->Dictionary:return {"ok":true,"status":"otr_source_audio_fallback","reason":reason}
static func run(bridge,host,location:Dictionary,action:Dictionary,provider:Variant)->Dictionary:
 var row:Dictionary=bridge.runtime.program.lookup(str(action.get("args",{}).get("program_id","")))
 if row.is_empty():return _fallback("otr_audio_source_program_unbound")
 var native:String=row.origin_site.native;var v:Array=row.source_operand_values;var runtime=bridge.runtime
 # If the previous target sound is an unknown legacy lane or a prior BGM
 # would need a timed source crossfade, retain legacy behavior; do not
 # assert an original source previous track/slot identity.
 if native=="op119"and _active_product_group(host,"se"):return _fallback("otr_audio_legacy_physical_SE_lane_unproved")
 if native=="op116"and _active_product_group(host,"bgm")and v[1]!=null and int(v[1])>0:return _fallback("otr_audio_product_prior_BGM_fade_owner_unproved")
 if native in ["op121","op122"]:
  var slot:int=11 if native=="op121"else runtime._slot(v[0])
  if not runtime.lanes.has(slot):return _fallback("otr_audio_source_physical_lane_prior_unknown")
 var q:Dictionary=await bridge.execute(host,location,action,provider)
 if not q.get("ok",false):return _fallback(str(q.get("status","otr_audio_source_receipt_missing")))
 if native=="op116"and _active_product_group(host,"bgm"):
  # Only immediate source request has been admitted above. The old actual
  # generic device is now retired without claiming native track identity.
  host._stop_sound("bgm");q["prior_actual_product_BGM_retired"]=true
 return q
static func legacy_handoff(bridge,host,group:String)->void:
 var runtime=bridge.runtime
 if runtime.epoch.is_empty():return
 if group=="bgm":
  runtime._stop(host,runtime.BG);runtime._stop(host,runtime.OUT);runtime.bgm.clear();runtime.track=-1;runtime.serial+=1
 elif group=="se":
  for slot:int in [8,9,11]:runtime._stop(host,runtime._se(slot))
  runtime.lanes.clear();runtime.retained_buffers.clear()
