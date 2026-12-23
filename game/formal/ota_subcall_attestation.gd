extends RefCounted
## An op9 can only resume the same parent record that the original op7 saved.


static func matches(store, target: Dictionary, native: Dictionary, expected: String) -> bool:
	if target.get("source") != "OTA" or native.get("source") != "OTA" \
			or target.get("scene") != native.get("scene") or expected.length() != 64:
		return false
	var offset: Variant = native.get("original_offset")
	if not (offset is int or (offset is float and floorf(offset) == offset)) or offset < 0:
		return false
	var scene: String = target["scene"]
	var id := "ota:%s:%d" % [scene, int(offset)]
	if target.get("step") != id:
		return false
	var doc: Dictionary = store.load_scene("OTA", scene)
	var step: Dictionary = store.step_at(doc, id)
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	return site is Dictionary and origin.get("system") == "OTA" and site.get("coordinate") == "TOB_FILE" \
		and site.get("offset") == offset and site.get("record_sha256") == expected
