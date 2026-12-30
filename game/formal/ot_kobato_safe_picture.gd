extends RefCounted
## Keep the script, its original page identities and the two neighbouring
## backgrounds. Only the all-ages view substitutes the displayed textures.
const SCENE := "OT:s04_08a.sob"
const ROOM := 8
const HALL := 16
const BACKGROUNDS := {
	# The same BG20 appears at 16184 and 19424, BG36 at 19880 and 20544.
	ROOM: "6f91a3f85cded6b1f39d7a7fa860e5cd0a2b141393ede85181c07f0357b0cba1",
	HALL: "b0de472969e520e398aca71483b9f4b02b3912704a81a9deb83a37efdfe631d8",
}
# Gallery IDs identify native pixels. Stage and old bookmark files have
# separate hashes for the admitted rendition, original and legacy cut.
const PICTURES := {
	"kob11": [ROOM,
		"picture:800x600:a475eab06e362fd42ccf47e53af92a01f6452485b9566db857d08b8dd3dc35bb",
		"30634ace80d3e3a01b10d0f00c6a906d95f47d2ee150f64fa9eb000b7db9614b",
		"9020fc7fc7be135fe366d66b4b1ef267f4df09a111956260da05df03cb7c59b0"],
	"kob11a": [ROOM,
		"picture:800x600:90ed18c354185032a720b9e84608390a9859a3fce0ae4e1164cd1ba4fe880e96",
		"3f4eebb3bb46d028e2404b4868ebee27f1af72376dc80517546c3a7db4bc3bf4",
		"fc51b51e120938c3a1341381933cabc8f8de4c27a9e53cfae0090a57eae4dd5e",
		"cbb942929289625eedd800fe9bd7d2753bedd640ce93ca86657a89a1f945a723"],
	"kob11b": [ROOM,
		"picture:800x600:d6f47e797676568877bbadf5acabfa0f956571699a1b6dc27dc64351c2df8b8d",
		"7b309aff91a93de9ecaa63b0220c3ffb6b2c9a8090642a710e9e2be563f1cdab",
		"6b41b27cfa8e7d25a1853196e09701e7d56a187c62961fbcc121694d76695318",
		"2fff376fa1fabcc03d3d9eb6bc7ed100ae162d173635ca4211bbd65f14a8be3a"],
	# Already restricted in the gallery and s04_05e. The short reuse at
	# s04_08a:20352 has no age interval and must not restore the raw page.
	"kob21c": [HALL,
		"picture:800x600:35022c53283be9554c61c1e196217c48c210832607ff4dba115572d45f3acbda",
		"c479a36c111456b9cd133095a7b478d5ce06044bf92eca65ebd3b4542e847751",
		"4c42714d1ad95a79cb6429eb8e55b6880c1d763aab972022eebb646ab3095b5b",
		"4531068ff840b0bf3ccf0545373ef06acd69b9dfbf9706f4e7f44510a8e206bb"],
}
static var _aliases := _index()
var _owner: WeakRef


static func _index() -> Dictionary:
	# The old system menu has its own small atlas per gallery group.
	var result := {
		"OT:SYS.LPK/kob11.elg": ROOM,
		"09d84aa81442311084caca5ff03398cd75592a9c88bb54bf5f6792f7b0d9a16b": ROOM,
		"OT:SYS.LPK/kob21.elg": HALL,
		"2c9bdf57729e95c70a87d750f37b79ad50d9bd0472cc8a2543acd536f099cbf9": HALL,
	}
	for stem: String in PICTURES:
		var rule: Array = PICTURES[stem]
		result["OT:PIC.LPK/%s.elg" % stem] = rule[0]
		result["legacy_game:story_assets/bg__%s.jpg" % stem] = rule[0]
		for digest: String in rule.slice(2):
			result[digest] = rule[0]
	return result


static func replacement(asset: Dictionary) -> int:
	for key in ["asset_key", "product_asset", "image_selection_request", "reference", "asset_path", "path", "resource"]:
		var value: Variant = asset.get(key)
		if value is Dictionary:
			value = value.get("asset_key", value.get("product_asset"))
		if value is String:
			if _aliases.has(value):
				return _aliases[value]
			if value.length() >= 64:
				var name: String = value.get_file().get_basename()
				if _aliases.has(name):
					return _aliases[name]
	var files: Variant = asset.get("files")
	if files is Dictionary:
		for path: Variant in files.values():
			if path is String:
				var digest: String = path.get_file().get_basename()
				if _aliases.has(digest):
					return _aliases[digest]
	return 0


func bind(stage: Control) -> void:
	# Bookmark previews borrow the live catalogue and inherit its setting.
	# A discarded preview must never become the owner of a live catalogue.
	if stage != null and (_owner == null or _owner.get_ref() == null):
		_owner = weakref(stage)


func resolve(asset: Dictionary, pictures: RefCounted) -> Texture2D:
	if _owner == null:
		return null
	var page := replacement(asset)
	if page == 0:
		return null
	var stage: Variant = _owner.get_ref()
	if stage == null or not stage.all_ages:
		return null
	return backdrop(pictures, page)


static func backdrop(pictures: RefCounted, page: int) -> Texture2D:
	if pictures != null and BACKGROUNDS.has(page):
		var part: Dictionary = pictures.canonical_part(BACKGROUNDS[page])
		if not part.is_empty() and part.get("sha256") == BACKGROUNDS[page]:
			var texture: Texture2D = pictures.part_texture({"main": part}, "file")
			if texture != null:
				return texture
	# A missing neutral picture must never fall through to the original.
	var image := Image.create_empty(800, 600, false, Image.FORMAT_RGB8)
	image.fill(Color("#273143"))
	return ImageTexture.create_from_image(image)
