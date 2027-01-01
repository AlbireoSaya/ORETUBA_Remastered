extends RefCounted
## OT reference manual settings context. Source config reset/default fields and
## H564/+117168 predicates are audited; host keyboard mapping is reference.
## Never fabricate source G flags or original scene-skip lifecycle.
const SECTION="ot_reference_effects"
const LABEL="参考手动演出模式（未复刻原整章跳过）"
const FIELDS=["mode","H9_0_6","H9_0_0","H9_0_13","app_EB8"]
var _settings:Dictionary={}
var _held:Dictionary={}
var _focused:=true
var _confirm_frame:=-1
var _mouse_frame:=-1
static func defaults()->Dictionary:
 # CONFIG1 reset: H9_0_6=1, H9_0_0=0, H9_0_13=1. Reference manual
 # intentionally disables original whole-scene skip (13=0). Native EB8=1.
 return {"mode":"reference_normal","H9_0_6":1,"H9_0_0":0,"H9_0_13":0,"app_EB8":1}
func configure_from_config(config:ConfigFile, explicit_shared_modifier:Variant=null)->bool:
 var values:=defaults()
 if explicit_shared_modifier!=null:values.app_EB8=explicit_shared_modifier
 for field:String in FIELDS:
  if config.has_section_key(SECTION,field):values[field]=config.get_value(SECTION,field)
 return configure(values)
func configure(values:Dictionary)->bool:
 _settings.clear();_held.clear();_confirm_frame=-1;_mouse_frame=-1
 if not is_same(values.get("mode"),"reference_normal"):return false
 for field:String in ["H9_0_6","H9_0_0","H9_0_13","app_EB8"]:
  if not _word(values,field) or int(values[field]) not in [0,1]:return false
 if int(values.H9_0_13)!=0:return false # native SceneSkip control not implemented here
 _settings=values.duplicate(true);return true
func configured()->bool:return not _settings.is_empty()
func configuration()->Dictionary:return _settings.duplicate(true)
func observe(event:InputEvent)->void:
 if event is InputEventKey:
  var k:InputEventKey=event;var code:=_key_code(k)
  if code in [KEY_CTRL,KEY_SHIFT]:
   var id:String="%d:%d:%d"%[k.device,code,k.location]
   if not k.pressed or k.is_canceled():_held.erase(id)
   elif _focused:_held[id]={"key":code,"location":k.location}
  elif _focused and k.pressed and not k.echo and not k.is_canceled() and code in [KEY_ENTER,KEY_KP_ENTER,KEY_Z]:_confirm_frame=Engine.get_process_frames()
 elif event is InputEventMouseButton:
  var m:InputEventMouseButton=event
  if _focused and m.button_index==MOUSE_BUTTON_LEFT and m.pressed and not m.is_canceled() and m.position.x>=0 and m.position.y>=0:_mouse_frame=Engine.get_process_frames()
func focus_lost()->void:_focused=false;_held.clear();_confirm_frame=-1;_mouse_frame=-1
func focus_gained()->void:_focused=true;_held.clear();_confirm_frame=-1;_mouse_frame=-1
func _key_code(k:InputEventKey)->int:
 if k.physical_keycode!=0:return k.physical_keycode
 return k.keycode
func _modifier_bits(poll_actual:bool,suppress:bool)->Dictionary:
 var bits:Dictionary={"left_ctrl":false,"right_ctrl":false,"left_shift":false,"right_shift":false}
 if suppress or not _focused:return bits
 for value:Dictionary in _held.values():
  var prefix:String="ctrl" if int(value.key)==KEY_CTRL else "shift"
  # Godot KEY_LOCATION_LEFT=1, RIGHT=2, unspecified0. Preserve independent
  # releases; unspecified side still counts toward original OR.
  bits[("right_" if int(value.location)==2 else "left_")+prefix]=true
 if poll_actual:
  if Input.is_physical_key_pressed(KEY_CTRL) and not bits.left_ctrl and not bits.right_ctrl:bits.left_ctrl=true
  if Input.is_physical_key_pressed(KEY_SHIFT) and not bits.left_shift and not bits.right_shift:bits.left_shift=true
 return bits
func sample(poll_actual:bool=true,suppress_input:bool=false)->Dictionary:
 if not configured():return {}
 var bits:=_modifier_bits(poll_actual,suppress_input)
 var mode:String="ctrl" if int(_settings.app_EB8)!=0 else "shift"
 var held:bool=bits["left_"+mode] or bits["right_"+mode]
 var confirm:bool=not suppress_input and _focused and _confirm_frame==Engine.get_process_frames()
 var mouse:bool=not suppress_input and _focused and _mouse_frame==Engine.get_process_frames()
 var helper2:bool=int(_settings.H9_0_0)!=0 and held
 var trans:Dictionary=bits.duplicate(true);trans["modifier_mode"]=mode;trans["confirm_new"]=confirm;trans["mouse_left_new"]=mouse
 # +117168 bit2 is gated by H9(0,0); only transition input uses this
 # filtered modifier. Raw H564 remains independently available for pause/audio.
 if int(_settings.H9_0_0)==0:
  for key:String in ["left_ctrl","right_ctrl","left_shift","right_shift"]:trans[key]=false
 return {"reference_mode":"reference_normal","reference_label":LABEL,"H9_0_6":int(_settings.H9_0_6),"H9_0_0":int(_settings.H9_0_0),"H9_0_13":int(_settings.H9_0_13),"app_EB8":int(_settings.app_EB8),"effects_enabled":int(_settings.H9_0_6)!=0,"H564_held":held,"H551_new":confirm,"H578_new":mouse,"helper_117168_mask2":helper2,"transition_input":trans,"physical_input_fidelity":"reference_Godot_keyboard_mouse_mapping"}
static func helper_117168(context:Dictionary,mask:int)->Variant:
 if not valid_context(context):return null
 # Exact source +117168 checks bit1 first, bit2 only if allowed and H9_0_0.
 return ((mask&1)!=0 and (context.H551_new or context.H578_new)) or ((mask&2)!=0 and context.helper_117168_mask2)
static func valid_context(c:Dictionary)->bool:
 if c.get("reference_mode")!="reference_normal" or c.get("H9_0_13")!=0:return false
 for key:String in ["effects_enabled","H564_held","H551_new","H578_new","helper_117168_mask2"]:
  if not c.get(key) is bool:return false
 return c.get("transition_input") is Dictionary and c.get("H9_0_6") in [0,1] and c.get("H9_0_0") in [0,1] and c.get("app_EB8") in [0,1] and c.effects_enabled==(c.H9_0_6!=0) and c.helper_117168_mask2==(c.H9_0_0!=0 and c.H564_held)
static func source_flags_valid(flags:Dictionary)->bool:
 for key:String in ["905","914","915"]:
  if not flags.get(key) is int:return false
 return true
static func effect_fields(context:Dictionary,flags:Dictionary)->Dictionary:
 if not valid_context(context) or not source_flags_valid(flags):return {}
 return {"effects_enabled":context.effects_enabled,"source_fast_skip":int(flags["914"])!=0 or int(flags["915"])!=0 or context.helper_117168_mask2,"source_wait_fast_end":int(flags["914"])!=0 or int(flags["915"])!=0 or not context.effects_enabled or context.H564_held,"source_restore":int(flags["905"])!=0,"source_reference_label":LABEL}
static func pause_input(context:Dictionary,flags:Dictionary,system_mode:bool)->Variant:
 if not valid_context(context) or not source_flags_valid(flags):return null
 if int(flags["905"])!=0 or int(flags["914"])!=0 or int(flags["915"])!=0:return true
 return (context.H551_new or context.H578_new) if system_mode else context.H564_held
func _word(d:Dictionary,k:String)->bool:
 var v:Variant=d.get(k);return v is int or (v is float and is_finite(v) and v==int(v))
