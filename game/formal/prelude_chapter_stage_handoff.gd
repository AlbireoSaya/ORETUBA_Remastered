extends RefCounted

const Edges := {
	"p04_01a.sob": ["p04_01b.sob", 30684, "p020304", "p04zoom"],
	"p04_01b.sob": ["p04_01c.sob", 54388, "p04zoom", "p04trans69"],
	"p04_01c.sob": ["p04_02a.sob", 39120, "p04trans69", "p020304"],
	"03_01a.sob": ["03_02a.sob", 5004, "03", "03fill"],
	"03_02a.sob": ["03_02b.sob", 57588, "03fill", "03"],
}


static func supports(context: Dictionary, target: Dictionary, original: Control, next_adapter: String) -> bool:
	var edge: Array = Edges.get(context.get("scene"), [])
	return (edge.size() == 4 and is_instance_valid(original)
		and context.get("pc") == edge[1] and context.get("source") == "Prelude"
		and target.get("source") == "Prelude" and target.get("scene") == edge[0]
		and original.get_script().resource_path == "res://candidate_stage_%s.gd" % edge[2]
		and next_adapter == edge[3] and stage_is_idle(original))


static func prepare(original: Control, replacement: Control, canvas: CanvasLayer) -> bool:
	if not is_instance_valid(replacement) or not is_instance_valid(canvas) or not stage_is_idle(original):
		return false
	var pages: Array = original.get("pages")
	var front: int = original.get("front")
	if pages.size() != 2 or front not in [0, 1]:
		return false
	if not replacement.has_method("rerender") or not replacement.has_method("_show_front"):
		return false
	replacement.hide()
	canvas.add_child(replacement)
	var before: Dictionary = original.snapshot()
	replacement.size = original.size
	replacement.set("pages", pages.duplicate(true))
	replacement.set("front", front)
	replacement.set("clock_ms", original.get("clock_ms"))
	if "actor_page_known" in original:
		var known: Variant = original.get("actor_page_known")
		if not known is Array or not "actor_page_known" in replacement:
			return false
		replacement.set("actor_page_known", known.duplicate())
	for index in range(2):
		replacement.call("rerender", index)
	replacement.call("_show_front")
	var after: Dictionary = replacement.snapshot()
	return (replacement.get("pages") == pages and before.get("front") == after.get("front")
		and before.get("spare") == after.get("spare"))


static func stage_is_idle(stage: Control) -> bool:
	if not is_instance_valid(stage):
		return false
	for field: String in ["transition", "quake", "motions", "actor_zooms", "background_tasks", "haze_tasks", "effect_tasks"]:
		if not field in stage:
			continue
		var state: Variant = stage.get(field)
		if state is Dictionary and not state.is_empty():
			return false
	return true
