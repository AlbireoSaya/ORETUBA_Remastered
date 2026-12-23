extends RefCounted
## Product reference configuration projection, explicitly NOT a claim about
## original hidden R App/manager settings or prior source save state.
const Settings=preload("res://formal/otr_audio_reference_context.gd")
static func from_product(audio:Dictionary,fx:Dictionary,actual_action:Dictionary,pump_alive:bool)->Dictionary:
 if audio.get("mode")!="reference_approximate"or audio.get("H9_0_13")!=0 or fx.get("reference_mode")!="reference_normal"or fx.get("H9_0_13")!=0 or not fx.get("H564_held")is bool:return {}
 for k:String in ["H9_3_2","app_EB8"]:
  if not Settings._word(audio.get(k),0,1):return {}
 if not Settings._word(audio.get("H9_3_6"),0,256)or audio.get("app_EB8")!=fx.get("app_EB8"):return {}
 var src:Dictionary=actual_action.get("otr_source_audio_context",{})
 if src.get("source_owner_admitted")!=true or src.get("schema")!="otr-source-audio-context/1"or src.get("source")!="OTR":return {}
 var gate:=int(audio.H9_3_2);var gain:=int(audio.H9_3_6);var mode:=int(audio.app_EB8)
 # The target exposes one explicit reference sound gate/gain, so this
 # reference projection maps that user setting to both original device
 # gates and both BGM/SE gains. It does not invent two hidden R values.
 var settings={"mode":"reference_approximate","App_F63":gate,"manager_20A":gate,"App_F70":gain,"manager_1FC":gain,"bgm_enabled":gate,"bgm_word":gain,"App_F92":mode,"fidelity":"explicit_product_single_audio_gate_gain_and_modifier_projection_not_native_R_settings"}
 var live={"epoch":src.epoch,"visit_id":src.visit_id,"source_owner":src.source_owner,"source_pc":src.source_pc,"pump_alive":pump_alive,"cancel_pressed":bool(fx.H564_held)}
 return {"otr_audio_settings":settings,"otr_source_audio_live":live}
