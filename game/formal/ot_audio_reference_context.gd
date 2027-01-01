extends RefCounted
## Source configuration bridge for OT direct SE helpers.
## Empty until actual native/profile setting values and gain calibration are supplied.
## Does not synthesize source flags; Session provides witnessed live words.
const SECTION := "ot_reference_audio"
const LABEL := "参考试听，原音量未标定"
const SETTINGS_FIELDS := ["mode","H9_3_2","H9_3_6","H9_0_13","app_EB8"]
var _settings: Dictionary = {}
var _held: Dictionary = {}
var _focused := true

func configure_from_config(config: ConfigFile) -> bool:
	var source := {}
	for field: String in SETTINGS_FIELDS:
		if config.has_section_key(SECTION,field):
			source[field]=config.get_value(SECTION,field)
	return configure(source)

func configure(source: Dictionary) -> bool:
	_settings.clear()
	if not is_same(source.get("mode"),"reference_approximate") or not _word(source,"H9_3_2") or int(source.H9_3_2) not in [0,1] or not _word(source,"H9_3_6") or int(source.H9_3_6)<0 or int(source.H9_3_6)>256 or not _word(source,"H9_0_13") or int(source.H9_0_13)!=0 or not _word(source,"app_EB8") or int(source.app_EB8) not in [0,1]:
		return false
	# Engineering amplitude reference only (NOT source H647 law).
	# Volume word 256 is unity; no amplification; word 0 is explicit mute.
	var w:int=int(source.H9_3_6)
	_settings={"sound_enabled":int(source.H9_3_2)!=0,"app_EB8":int(source.app_EB8),"H9_0_13":0,"H9_3_6":w,
		"base_volume_db":-100.0 if w==0 else linear_to_db(float(w)/256.0),"reference_mode":"reference_approximate","reference_label":LABEL}
	return true

func configuration() -> Dictionary:
	return _settings.duplicate(true)

func configured() -> bool:
	return not _settings.is_empty()

func manual_no_scene_skip() -> bool:
	return _settings.get("H9_0_13",-1)==0

func observe(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key==null:return
	var code:=_modifier_code(key)
	if code==0:return
	# Side location matters: release of left Control must not clear right Control.
	var name: String="%d:%d:%d"%[key.device,code,key.location]
	if key.is_canceled() or not key.pressed:
		_held.erase(name)
	elif _focused:
		_held[name]=code

func clear_input() -> void:
	_held.clear()

func focus_lost() -> void:
	_focused=false
	clear_input()

func focus_gained() -> void:
	_focused=true
	clear_input()

func held(poll_actual: bool = true) -> bool:
	if not _focused or _settings.is_empty():
		return false
	var code:=KEY_CTRL if int(_settings.app_EB8)!=0 else KEY_SHIFT
	for value: int in _held.values():
		if value==code:return true
	# Handles a modifier already down before focus acquisition; never overwrite
	# individually observed left/right releases with a different configured key.
	return poll_actual and Input.is_physical_key_pressed(code)

## Produce SE runtime context only from currently source-authenticated words
## and current explicit configuration. The Session owns scope/identity proof.
func sample(words: Dictionary, poll_actual: bool = true) -> Dictionary:
	if not _word(words,"G905") or not _word(words,"G914") or not _word(words,"G915"):
		return {}
	if _settings.is_empty():
		return {}
	var result := {"G905":int(words.G905),"G914":int(words.G914),"G915":int(words.G915),
		"sound_enabled":bool(_settings.sound_enabled),"skip_held":held(poll_actual),"reference_mode":"reference_approximate","reference_label":LABEL}
	if _settings.has("base_volume_db"):
		result["base_volume_db"]=_settings.base_volume_db
	return result

func _modifier_code(key: InputEventKey) -> int:
	if key.keycode in [KEY_CTRL,KEY_SHIFT]:
		return key.keycode
	if key.physical_keycode in [KEY_CTRL,KEY_SHIFT]:
		return key.physical_keycode
	return 0

func _word(value: Dictionary, name: String) -> bool:
	var v:Variant=value.get(name)
	return v is int or (v is float and is_finite(v) and v==int(v))

func _sha(value: String) -> bool:
	if value.length()!=64:return false
	for ch in value:
		if not ch in "0123456789abcdefABCDEF":return false
	return true
