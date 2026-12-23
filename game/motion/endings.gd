extends RefCounted
## Inputs are the current, restored player profile and its committed domain.
## An empty result keeps the original title. No saved preference grants access.

const Ending := preload("res://formal/ui/ending/library.gd")

# Authored order in the fifteen-scene title. The final scene belongs to Kobato.
const IDS := [
	"asu21", "asu20", "miy01", "miy05", "hiy10a", "hiy09", "nar25", "nar13",
	"ai_36a", "ai_38", "kob28a", "kob27", "mis76", "mis74a", "tl2_bg1"
]
const _NAMES := [
	"夏日风信", "冬日回眸", "烟店窗口", "夕照微笑", "灯下围巾", "躲在身后",
	"清晨扎发", "低头浅笑", "肩后回望", "带泪的笑", "敲门重逢", "雪光心愿",
	"一怀传单", "天台午餐", "初晴 · 四人"
]


static func _owner(index: int) -> String:
	return "kobato" if index == 14 else Ending.PEOPLE[index >> 1]


static func _allowed(index: int, profile: Variant, mode: Variant) -> bool:
	if index < 0 or index >= IDS.size() or not profile is Dictionary or not mode is String:
		return false
	if mode != "personal" and mode != "cleared":
		return false
	return Ending.cleared(_owner(index), profile, mode)


static func unlocked(profile: Variant, mode: Variant) -> Array[String]:
	var result: Array[String] = []
	for index in IDS.size():
		if _allowed(index, profile, mode):
			result.append(IDS[index])
	return result


static func choices(profile: Variant, mode: Variant) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for index in IDS.size():
		if _allowed(index, profile, mode):
			var label: String = _NAMES[index]
			if index != 14:
				label = Ending.NAMES[_owner(index)] + " · " + label
			result.append({"id": IDS[index], "label": label})
	return result


static func resolve(requested: Variant, profile: Variant, mode: Variant) -> String:
	if not requested is String or requested == "auto" or requested == "":
		return ""
	return requested if _allowed(IDS.find(requested), profile, mode) else ""
