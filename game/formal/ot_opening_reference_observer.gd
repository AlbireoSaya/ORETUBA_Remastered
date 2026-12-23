extends RefCounted
## OP source control/timing reference observer. Native H668/H613 device return
## not supplied; actual accepted Godot play -> reference word zero; actual
## decoded selected stream length -> reference milliseconds. Never report native.
const LABEL="OP参考演出：原等待公式，目标端播放/音长观测，原设备返回未复刻"
var _provider:Variant
var _explicit:Dictionary={}
var _latched:Dictionary={}
func _init(provider:Variant=null,explicit_normal_settings:Dictionary={})->void:
 _provider=provider;_explicit=explicit_normal_settings.duplicate(true)
func _fail(status:String)->Dictionary:return {"ok":false,"status":status,"reference_label":LABEL}
func _ok(fields:Dictionary={}) -> Dictionary:return {"ok":true,"reference_mode":"reference_normal","reference_label":LABEL,"native_device_return_verified":false}.merged(fields,true)
func _context()->Dictionary:
 if _provider is Callable and _provider.is_valid():
  var value:Variant=_provider.call()
  return value if value is Dictionary else {}
 return {}
func _latch()->Dictionary:
 if not _latched.is_empty():return _ok(_latched)
 var ctx:=_context()
 if not ctx.is_empty():
  var opening:Variant=ctx.get("opening_reference")
  if ctx.has("opening_reference"):
   if not opening is Dictionary or opening.get("reference_mode")!="reference_normal" or not opening.get("H9_3_2") is int or opening.H9_3_2 not in [0,1] or not opening.get("sound_enabled") is bool or not opening.get("opening_voice_enabled") is bool:return _fail("op_source_opening_reference_context_invalid")
   _latched={"h9_3_2_nonzero":opening.H9_3_2!=0,"voice_enabled":opening.opening_voice_enabled,"settings_basis":"actual_Player_nested_opening_reference","modifier_provider":"live_Player"}
  else:
   if ctx.get("reference_mode") not in ["reference_approximate","reference_normal"] or not ctx.get("sound_enabled") is bool or (ctx.has("opening_voice_enabled") and not ctx.opening_voice_enabled is bool):return _fail("op_source_H9_3_2_context_unbound")
   _latched={"h9_3_2_nonzero":ctx.sound_enabled,"voice_enabled":ctx.get("opening_voice_enabled",ctx.sound_enabled),"settings_basis":"actual_Player_reference_audio_context","modifier_provider":"live_Player"}
  return _ok(_latched)
 # Missing live provider is never silently converted to a false key or guessed
 # setting; explicit reference normal/no-input configuration is required.
 if _provider is Callable and _provider.is_valid():return _fail("op_live_Player_context_missing")
 if _explicit.get("mode")!="reference_normal" or _explicit.get("H9_3_2") not in [0,1] or not _explicit.get("voice_enabled") is bool or _explicit.get("modifier_input_supported")!=false:return _fail("op_reference_normal_settings_unbound")
 _latched={"h9_3_2_nonzero":int(_explicit.H9_3_2)!=0,"voice_enabled":_explicit.voice_enabled,"settings_basis":"explicit_reference_normal_profile","modifier_provider":"explicit_no_native_input"}
 return _ok(_latched)
func observe(query:String,payload:Dictionary={}) -> Dictionary:
 match query:
  "settings":return _latch()
  "voice_policy":
   var config:=_latch()
   if not config.ok:return config
   return _ok({"enabled":config.voice_enabled,"policy_basis":"explicit_reference_audio_setting","source_H665_H668_not_directly_H9_gated_in_SOB":true})
  "voice":return _voice(payload)
  "modifier":
   var config:=_latch()
   if not config.ok:return config
   if config.modifier_provider=="explicit_no_native_input":return _ok({"held":false,"input_basis":"explicit_reference_normal_no_native_input"})
   var ctx:=_context()
   if ctx.is_empty():return _fail("op_live_modifier_context_missing")
   var opening:Variant=ctx.get("opening_reference",{})
   if opening is Dictionary and opening.get("H564_held") is bool:return _ok({"held":opening.H564_held,"input_basis":"nested_opening_raw_H564_reference_modifier"})
   var effect:Variant=ctx.get("effects_reference",{})
   if effect is Dictionary and effect.get("H564_held") is bool:return _ok({"held":effect.H564_held,"input_basis":"raw_H564_reference_modifier_not_H9_0_0_filtered"})
   if ctx.get("skip_held") is bool:return _ok({"held":ctx.skip_held,"input_basis":"actual_Player_reference_audio_modifier"})
   return _fail("op_live_modifier_observation_missing")
 return _fail("op_reference_observer_query_unknown")
func _voice(payload:Dictionary)->Dictionary:
 var config:=_latch()
 if not config.ok:return config
 if not payload.get("attempted") is bool or not payload.get("disabled") is bool:return _fail("op_voice_attempt_receipt_missing")
 var player:Variant=payload.get("player")
 if not player is AudioStreamPlayer or not player.is_inside_tree():return _fail("op_actual_voice_player_missing")
 if payload.disabled:
  if config.voice_enabled or payload.attempted or player.playing:return _fail("op_voice_disabled_receipt_inconsistent")
  return _ok({"h668_word":1,"h668_nonzero":true,"reference_play_accepted":false,"voice_basis":"explicit_reference_voice_disabled_no_play"})
 if not config.voice_enabled or not payload.attempted:return _fail("op_voice_play_not_attempted")
 var expected:Variant=payload.get("expected_stream")
 if not expected is AudioStream or player.stream!=expected:return _fail("op_voice_selected_stream_mismatch")
 # H668 original native word not reproduced. The raw source branch polarity
 # IS exact: word==0 -> H675(7)/H613+200; nonzero -> text base+1500.
 if not player.playing:return _ok({"h668_word":1,"h668_nonzero":true,"reference_play_accepted":false,"voice_basis":"actual_Godot_play_request_not_active"})
 var sec:float=player.stream.get_length()
 if not is_finite(sec) or sec<=0.0:return _fail("op_accepted_play_length_unavailable")
 var ms:int=roundi(sec*1000.0)
 if ms<=0:return _fail("op_accepted_play_length_unavailable")
 # If compiler supplies actual verified Vorbis granule/rate reference,
 # cross-check decoded stream length. No substitution when decode disagrees.
 if payload.has("selected_duration_ms") and absf(float(payload.selected_duration_ms)-sec*1000.0)>1.1:return _fail("op_selected_audio_duration_mismatch")
 return _ok({"h668_word":0,"h668_nonzero":false,"h613_ms":ms,"reference_play_accepted":true,"voice_basis":"actual_Godot_playing_true_and_decoded_selected_stream_length","decoded_duration_seconds":sec,"duration_rounding":"round_to_millisecond_reference_not_native_H613_rounding"})
