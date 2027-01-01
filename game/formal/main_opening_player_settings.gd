extends RefCounted

const RefAudioContext := preload("res://formal/ot_audio_reference_context.gd")
const RefEffectContext := preload("res://formal/ot_effect_reference_context.gd")
const PLAYBACK_DEFAULTS := {
	"h9_0_0": 0, "h9_0_6": 1, "h9_0_13": 1,
	"h9_1_0": 0, "h9_1_1": 30, "h9_1_2": 1, "h9_1_3": 30, "h9_1_7": 1000,
	"h9_3_2": 1, "h9_3_4": 1, "h9_4_0": 1, "h9_4_1": 0,
	"voice_group12_enabled": true, "voice_group12_volume": 256,
}
const REFERENCE_AUDIO_DEFAULTS := {
	"mode": "reference_approximate", "H9_3_2": 1, "H9_3_6": 256, "H9_0_13": 0, "app_EB8": 1,
}
const SOURCE_WORDS := ["H9_3_2", "H9_3_6", "H9_0_13", "app_EB8"]


static func load_playback(settings: ConfigFile, playback: Dictionary) -> void:
	for key: String in PLAYBACK_DEFAULTS:
		var fallback: Variant = PLAYBACK_DEFAULTS[key]
		var saved: Variant = settings.get_value("ot_playback", key, fallback)
		if typeof(saved) != typeof(fallback):
			continue
		if saved is int:
			var limit := 255
			if key == "voice_group12_volume":
				limit = 256
			elif key == "h9_1_7":
				limit = 0xFFFFFFFF
			if saved < 0 or saved > limit:
				continue
		playback[key] = saved


static func reference_audio(settings: ConfigFile, loaded: bool) -> Dictionary:
	var result := REFERENCE_AUDIO_DEFAULTS.duplicate()
	if loaded:
		for field: String in RefAudioContext.SETTINGS_FIELDS:
			if settings.has_section_key(RefAudioContext.SECTION, field):
				result[field] = settings.get_value(RefAudioContext.SECTION, field)
		for field: String in SOURCE_WORDS:
			if settings.has_section_key("ot_source_se", field):
				result[field] = settings.get_value("ot_source_se", field)
		# Invalid explicit values must still fail validation. Keep their types
		# safe for downstream comparisons, including the mixed audio path.
		if not result.mode is String:
			result.mode = "off"
		for field: String in SOURCE_WORDS:
			var value: Variant = result[field]
			if not (value is int or value is float) or not is_finite(float(value)):
				result[field] = -1
	return result


static func configure_reference_effects(context: RefEffectContext, settings: ConfigFile, modifier: Variant) -> bool:
	# Preserve an explicitly supplied native whole-scene skip mode.
	var skip: Variant = settings.get_value("ot_source_se", "H9_0_13", 0)
	if not settings.has_section_key(RefEffectContext.SECTION, "H9_0_13") \
			and (not (skip is int or skip is float) or skip != 0):
		context.configure({})
		return false
	return context.configure_from_config(settings, modifier)


static func animation_arguments(arguments: Dictionary, playback: Dictionary) -> Dictionary:
	return arguments.merged({"opening_settings": {"h9_3_2": playback["h9_3_2"], "h9_4_0": playback["h9_4_0"]}}, true)


static func append_audio(context: Dictionary, effects: Dictionary, settings: Dictionary) -> void:
	var sound: Variant = settings.get("H9_3_2")
	if not (sound is int or sound is float) or sound not in [0, 1]:
		return
	# H9(3,2) controls the opening independently of optional reference SE.
	var enabled := int(sound) != 0
	var opening := {"reference_mode": "reference_normal", "H9_3_2": int(sound),
		"sound_enabled": enabled, "opening_voice_enabled": enabled,
		"settings_basis": "Player source configuration independent of SE toggle"}
	if effects.get("H564_held") is bool:
		opening["H564_held"] = effects.H564_held
	context["opening_reference"] = opening
	var volume: Variant = settings.get("H9_3_6")
	if (volume is int or volume is float) and is_finite(float(volume)) and volume == int(volume) \
			and int(volume) >= 0 and int(volume) <= 256:
		context["source_service_audio"] = {"sound_enabled": enabled,
			"base_volume_db": -100.0 if int(volume) == 0 else linear_to_db(float(volume) / 256.0),
			"reference_label": "source-service noncalibrated audio"}
