extends RefCounted

const StateOps := preload("res://formal/ota_state_ops.gd")


# The manifest has already verified this scene. A draft's dispatch marker can be
# upgraded only for the two state expressions the runtime can reproduce from bytes.
static func verified_unmarked_write(scene: String, step: Dictionary) -> bool:
	if step.get("native_dispatched") != false:
		return false
	var ref := {"source": "OTA", "scene": scene, "step": step.get("id", "")}
	var cursor := StateOps.cursor(ref, step)
	if cursor.is_empty():
		return false
	ref["native_cursor"] = {"source": "OTA", "scene": scene, "coordinate": "TOB_FILE",
		"site": cursor.site, "record_sha256": cursor.record_sha256}
	var result := StateOps.apply(ref, step, {"epoch": "original-state-admission", "flags": {}},
		"original-state-admission", "source")
	return result.get("kind") == "continue"
