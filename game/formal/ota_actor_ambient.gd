extends RefCounted
const Bitmap:=preload("res://fast/filters.gd")
## OTA background-linked foreground tinting. The VM setting is consumed on bitmap load.

const ELIGIBLE := [
	"ASU", "HIY", "NAR", "KOB", "MIS", "MIY", "MAS", "KIN", "ERI", "YUU",
	"AI_", "HAR", "ARI", "AKI", "TAK", "SYU", "HAY", "KAR", "YOU", "SIN",
	"KAZ", "KUR", "KAA", "KAB", "TEN", "LR2", "CHI", "BAN", "SAK", "Y03",
]
const TIME_MEMBERS := {
	"B": [5, 15, 18, 19, 29, 31, 32, 36, 37, 39, 44, 52],
	"D": [2, 25],
	"E": [82, 83, 84, 88, 89],
	"F": [88, 90],
}
const CACHE_LIMIT := 12
const AMBIENT_STYLE := "actor_ambient_style"
const BACKGROUND_CLASS := "actor_background_class"

static var _tone_textures: Dictionary = {}


static func set_follow(settings: Dictionary, pc: int, values: Array) -> Dictionary:
	if values.size() != 1 or not values[0] is int or values[0] not in [0, 1]:
		return {"ok": false, "site": pc, "status": "ota_actor_follow_arguments_unbound"}
	settings["follow"] = values[0] != 0
	return {"ok": true, "site": pc, "status": "actor_follow_background_set", "follow": settings["follow"]}


static func background_class(asset_key: String) -> int:
	if not asset_key.begins_with("ota:pic.lpk:"):
		return 0
	var token := asset_key.trim_prefix("ota:pic.lpk:").get_basename().to_upper()
	if not token.begins_with("BG"):
		return 0
	var after_number := 2
	while after_number < token.length() and token.unicode_at(after_number) in range(48, 58):
		after_number += 1
	if after_number <= 2 or after_number == token.length():
		return 0
	var number := token.substr(2, after_number - 2).to_int()
	if number <= 0:
		return 0
	var time := token.substr(after_number, 1)
	if time == "A":
		return 1
	if time == "C":
		return 2
	if number in TIME_MEMBERS.get(time, []):
		return 1 if time == "E" else 2
	return 0


static func shade_new(row: Dictionary, page: Dictionary, settings: Dictionary) -> void:
	row.erase(AMBIENT_STYLE)
	if String(row.get("name", "")).substr(0, 3).to_upper() not in ELIGIBLE:
		return
	var tint: int = settings.get("fallback", 0)
	if settings.get("follow", false):
		tint = page.get(BACKGROUND_CLASS,
			background_class(page.get("background", {}).get("asset_key", "")))
	if tint in [1, 2]:
		row[AMBIENT_STYLE] = tint + 4


static func texture_for_row(source: Texture2D, row: Dictionary) -> Texture2D:
	var tone: int = row.get(AMBIENT_STYLE, 0)
	if source == null or tone not in [5, 6]:
		return source
	var key := "%d/%d" % [source.get_instance_id(), tone]
	if _tone_textures.has(key):
		return _tone_textures[key]
	# Apply the integer LUT to the actual backing texture before its logical
	# source-region crop. AtlasTexture.get_image() can quantize a fractional region.
	var region := source as AtlasTexture
	var backing: Texture2D = region.atlas if region != null else source
	var image := Bitmap.Art.pixels(backing)
	if image == null or image.is_empty() or (image.is_compressed() and image.decompress() != OK):
		return null
	image.convert(Image.FORMAT_RGBA8)
	var result: Texture2D = ImageTexture.create_from_image(tint_rgba8(image, tone))
	if region != null:
		var tinted_view := AtlasTexture.new()
		tinted_view.atlas = result
		tinted_view.region = region.region
		tinted_view.margin = region.margin
		tinted_view.filter_clip = region.filter_clip
		result = tinted_view
	_tone_textures[key] = result
	if _tone_textures.size() > CACHE_LIMIT:
		_tone_textures.erase(_tone_textures.keys()[0])
	return result


static func tint_rgba8(source: Image, tone: int) -> Image:
	var accelerated:=Bitmap.render(source,5 if tone==5 else 6)
	if accelerated!=null:return accelerated
	var factors := Vector3i(129, 128, 120) if tone == 5 else Vector3i(126, 128, 115)
	var offsets := Vector3i(15, 0, 0) if tone == 5 else Vector3i(-7, -7, 25)
	var raw := source.get_data()
	for i in range(0, raw.size(), 4):
		raw[i] = clampi(((raw[i] * factors.x) >> 7) + offsets.x, 0, 255)
		raw[i + 1] = clampi(((raw[i + 1] * factors.y) >> 7) + offsets.y, 0, 255)
		raw[i + 2] = clampi(((raw[i + 2] * factors.z) >> 7) + offsets.z, 0, 255)
	return Image.create_from_data(source.get_width(), source.get_height(), false, Image.FORMAT_RGBA8, raw)
