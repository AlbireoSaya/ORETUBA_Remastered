extends RefCounted
## Original body records of internal scenes. The directory and flow have no membership here.
static var SCENES:Dictionary = preload("res://fast/literals.gd").read(251508,3614,50048,"e840ec869abbec53c584cbc0f05eb247a317ae9faf7ed0d1e4c3c0e68b74de06",true)


static func label(node: String) -> String:
	return SCENES.get(node, {}).get("title", "")


static func admitted(node: String, step: String, proof: Variant) -> bool:
	if not proof is Dictionary:
		return false
	var scene: Dictionary = SCENES.get(node, {})
	if scene.is_empty() or proof.get("source_sha256") != scene.source_sha256:
		return false
	var native: Array = scene.steps.get(step, [])
	return (native.size() == 3 and proof.get("display_pc") == native[0]
		and proof.get("display_sha256") == native[1] and proof.get("wait_pc") == native[2])
