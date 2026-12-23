extends RefCounted

# This list defines the drawing order and filenames only. Admission belongs
# to the currently active progress domain, independently of saved preferences.
const IDS := [
	"asu21", "asu20", "miy01", "miy05", "hiy10a", "hiy09", "nar25", "nar13",
	"ai_36a", "ai_38", "kob28a", "kob27", "mis76", "mis74a", "tl2_bg1"
]
const EXTRA := {
	"miy05": ["miy05a"],
	"nar25": ["nar25a"],
	"nar13": ["nar13c", "nar13b"],
	"kob28a": ["kob28"],
	"kob27": ["kob27a"],
}
const ROUTES := "res://art/routes/"


static func paths(id: String) -> Array[String]:
	var result: Array[String] = []
	if id == "asu21":
		result.assign(["res://art/summer.png", "res://art/summer_a.png", "res://art/summer_b.png"])
	elif id == "asu20":
		result.append("res://art/asuka.png")
	elif id in IDS:
		result.append(ROUTES + id + ".png")
		for key: String in EXTRA.get(id, []):
			result.append(ROUTES + key + ".png")
	return result


static func complete(id: String, textures: Dictionary) -> bool:
	var files := paths(id)
	if files.is_empty() or textures.size() != files.size():
		return false
	var expected := Vector2(1600, 1200) if id == "tl2_bg1" else Vector2(1934, 1450)
	for path in files:
		var tex := textures.get(path) as Texture2D
		if tex == null or tex.get_size() != expected:
			return false
	return true
