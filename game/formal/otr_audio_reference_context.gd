extends RefCounted
## Explicit source setting producer. No OT H9 or guessed OTR defaults.
## Caller must read real configured values; App F70 and manager default +1FC
## are distinct until the proven original configuration application boundary.
const SECTION="otr_source_audio_reference"
const LABEL="OTR reference audio (uncalibrated gain/device approximation)"
var settings:Dictionary={}
static func _word(v:Variant,lo:int,hi:int)->bool:
 return (v is int or v is float) and is_finite(float(v)) and v==int(v) and int(v)>=lo and int(v)<=hi
func configure(source:Dictionary)->bool:
 settings={}
 if source.get("mode")!="reference_approximate":return false
 for k:String in ["App_F63","manager_20A","bgm_enabled","App_F92"]:
  if not _word(source.get(k),0,1):return false
 for k:String in ["App_F70","manager_1FC","bgm_word"]:
  if not _word(source.get(k),0,256):return false
 settings=source.duplicate(true)
 return true
func configure_from_config(c:ConfigFile)->bool:
 var s={}
 for k:String in ["mode","App_F63","manager_20A","App_F70","manager_1FC","bgm_enabled","bgm_word","App_F92"]:
  if not c.has_section_key(SECTION,k):settings={};return false
  s[k]=c.get_value(SECTION,k)
 return configure(s)
func update_current_se_volume(word:int)->bool:
 if settings.is_empty() or not _word(word,0,256):return false
 settings.App_F70=word # current device only, manager default remains as before
 return true
func apply_source_configuration()->bool:
 if settings.is_empty():return false
 settings.manager_1FC=settings.App_F70
 return true
func sample(actual:Dictionary)->Dictionary:
 if settings.is_empty() or actual.get("schema")!="otr-source-audio-context/1":return {}
 var result=actual.duplicate(true)
 result["settings"]=settings.duplicate(true);result["fidelity"]=LABEL
 return result
static func db(word:int)->float:return -100.0 if word==0 else linear_to_db(float(word)/256.0)
