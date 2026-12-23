extends RefCounted
## Inspect the exact, already-sampled foreground mesh. No new clock sample,
## redraw or image readback. Fold checks refer to this rendered phase only.

func inspect(stage: Control) -> Dictionary:
	if not stage.has_method("snapshot") or not stage.has_method("stage_at"):
		return {"ok": false, "error": "not_actor_stage"}
	var state: Dictionary = stage.call("snapshot")
	if not state.ready or state.get("pose_pending", false) or state.get("original", false):
		return {"ok": false, "error": "unsettled"}
	if state.mode == "static":
		return {"ok": state.error in ["static_profile", "unregistered_body"],
			"mode": "static", "error": state.error, "vertices": 0, "triangles": 0}
	var actor: Variant = stage.get("_slots")[0]
	var mesh: Variant = actor._rig
	if not mesh:
		return {"ok": false, "error": "missing_mesh"}
	var image: Vector2 = state.size
	var uv: PackedVector2Array = mesh.uv
	var points: PackedVector2Array = mesh.points
	var indices: PackedInt32Array = mesh.indices
	var count := points.size()
	if count < 4 or uv.size() != count or indices.size() < 6 or indices.size() % 3 != 0:
		return {"ok": false, "error": "array_lengths"}
	var rest := PackedVector2Array()
	rest.resize(count)
	var shift := 0.0
	for i in count:
		if not uv[i].is_finite() or not points[i].is_finite():
			return {"ok": false, "error": "nonfinite_vertex", "vertex": i}
		if uv[i].x < -0.00001 or uv[i].y < -0.00001 or uv[i].x > 1.00001 or uv[i].y > 1.00001:
			return {"ok": false, "error": "outside_texture", "vertex": i}
		rest[i] = uv[i] * image
		shift = maxf(shift, rest[i].distance_squared_to(points[i]))
	var low := INF
	var high := 0.0
	for i in range(0, indices.size(), 3):
		var a := indices[i]
		var b := indices[i+1]
		var c := indices[i+2]
		if a < 0 or b < 0 or c < 0 or a >= count or b >= count or c >= count:
			return {"ok": false, "error": "missing_vertex", "index": i}
		var before := (rest[b]-rest[a]).cross(rest[c]-rest[a])
		var after := (points[b]-points[a]).cross(points[c]-points[a])
		if before <= 0.0 or after <= 0.0 or not is_finite(after):
			return {"ok": false, "error": "folded_or_degenerate", "index": i}
		var ratio := after / before
		low = minf(low,ratio)
		high = maxf(high,ratio)
	var breathing := sqrt(shift) * float(state.scale)
	var pivot: Array = actor._shown.body.pivot
	var joint: Vector2 = stage.call("stage_at", Vector2(pivot[0],pivot[1]))
	var root_error := joint.distance_to(state.anchor)
	var ok := is_finite(breathing) and is_finite(root_error)
	return {"ok": ok, "mode": state.mode, "error": "" if ok else "nonfinite_anchor",
		"vertices": count, "triangles": indices.size() / 3, "area_min": low, "area_max": high,
		"shift_px": breathing, "anchor_delta_px": root_error}
