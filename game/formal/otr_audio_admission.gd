extends RefCounted
## Actual target legacy-source audio owner retirement. Never fabricate a
## native previous track or physical lane from a legacy generic player.
static func _fallback(reason:String)->Dictionary:return {"ok":true,"status":"otr_source_audio_fallback","reason":reason}
static func run(bridge,host,location:Dictionary,action:Dictionary,provider:Variant)->Dictionary:
 var row:Dictionary=bridge.runtime.program.lookup(str(action.get("args",{}).get("program_id","")))
 if row.is_empty():return _fallback("otr_audio_source_program_unbound")
 var native:String=row.origin_site.native
 var values:Array=row.source_operand_values
 var runtime=bridge.runtime
 var context:Dictionary=action.get("otr_source_audio_context",{})
 var slot:=device_slot(runtime,native,values)
 if slot>=0:
  var current:=stock_lanes(host,context,slot)
  var result:Dictionary=await bridge.execute(host,location,action,provider)
  return complete_se(host,result,current)
 var q:Dictionary=await bridge.execute(host,location,action,provider)
 if not q.get("ok",false):return _fallback(str(q.get("status","otr_audio_source_receipt_missing")))
 return q

static func device_slot(runtime,native:String,values:Array)->int:
 match native:
  "op119":return runtime._slot(values[1])
  "op121":return 11
  "op122":return runtime._slot(values[0])
 return -1

static func stock_lanes(host,context:Dictionary,slot:int)->Dictionary:
 var live:Dictionary={}
 for channel:String in host._audio:
  if not channel.begins_with("se:"):continue
  var player:Variant=host._audio[channel]
  if not is_instance_valid(player) or not (player.playing or host._audio_suspended):continue
  var stock:Dictionary=player.get_meta("otr_original_legacy_sound",{})
  if stock.is_empty():continue
  if stock.get("source_owner")==context.get("source_owner") and stock.get("epoch")==context.get("epoch") and int(stock.get("lane",-1))==slot:
   live[channel]=stock
 return live

static func complete_se(host,result:Dictionary,legacy:Dictionary)->Dictionary:
 if not result.get("ok",false):return _fallback(str(result.get("status","otr_audio_source_receipt_missing")))
 if result.status in ["otr_se_playing","otr_se_manager_denied","otr_se_cleared_buffer_retained"]:
  for channel:String in legacy:host._stop_sound(channel)
  if not legacy.is_empty():result["retired_same_original_legacy_lane"]=legacy
 return result

static func run_stock(bridge,host,location:Dictionary,action:Dictionary,provider:Variant)->Dictionary:
 if action.get("command")=="audio.bgm_play":return retain_stock_bgm(bridge.runtime,host,location,action)
 return await bridge.stock.run(bridge.runtime,host,location,action,provider)

static func retain_stock_bgm(runtime,host,location:Dictionary,action:Dictionary)->Dictionary:
 var scope:Dictionary=action.get("otr_stock_audio_scope",{})
 var scene:String=location.get("scene","")
 if location.get("source")!="OTR" or not scene.begins_with("s03c_") or not scene.ends_with(".tob") or \
  scope.get("schema")!="otr-stock-audio-visit/1" or scope.get("scene")!=scene or \
  scope.get("epoch")!=location.get("epoch") or scope.get("visit_id")!=location.get("visit_id") or \
  scope.get("epoch")!=runtime.epoch or scope.get("source_owner")!=runtime.source_owner or \
  scope.get("previous_line")!="" or location.get("step")!="g08:otr_%s:bgm[0]"%scene.trim_suffix(".tob") or \
  action.get("id")!=location.get("step") or action.get("args",{}).get("basis")!="deployed_scene_default":
  return {}
 var request:Dictionary=runtime.program.lookup(str(runtime.bgm.get("source_row_id","")))
 if request.get("method")!="otr_bgm_request" or int(request.source_operand_values[0])!=runtime.track:
  return {}
 var phase:String=runtime.bgm.get("phase","")
 if runtime._owner_player(host,runtime.BG)==null and not phase in ["stopped","configuration_denied"]:
  return {}
 # Original BGM lives across TOB scene transitions. Only an original op116
 # may change a proven current track or end the inherited silence.
 if host._audio.has("bgm"):host._stop_sound("bgm")
 return {"ok":true,"status":"otr_bgm_original_state_carried","track":runtime.track,
  "original_request":request.id,"device_phase":phase}
static func legacy_handoff(bridge,host,group:String)->void:
 var runtime=bridge.runtime
 if runtime.epoch.is_empty():return
 if group=="bgm":
  runtime._stop(host,runtime.BG);runtime._stop(host,runtime.OUT);runtime.bgm.clear();runtime.track=-1;runtime.serial+=1
 elif group=="se":
  for slot:int in [8,9,11]:runtime._stop(host,runtime._se(slot))
  runtime.lanes.clear();runtime.retained_buffers.clear()
