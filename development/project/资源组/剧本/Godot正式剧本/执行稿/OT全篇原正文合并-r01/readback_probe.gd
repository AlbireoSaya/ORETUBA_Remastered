extends SceneTree

const ExecutionStore = preload("res://formal/vendor/execution_store.gd")
const SessionCues = preload("res://formal/session_cues.gd")


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1:
		printerr("Expected one formal reader probe plan")
		quit(2)
		return
	var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	var result := _verify(plan)
	if result.has("error"):
		printerr(str(result))
		quit(2)
		return
	var file := FileAccess.open(plan["result"], FileAccess.WRITE)
	file.store_string(JSON.stringify(result, "  ") + "\n")
	file.close()
	print("OT source body readback: ", result["totals"])
	quit()


func _verify(plan: Dictionary) -> Dictionary:
	var baseline := ExecutionStore.new()
	var candidate := ExecutionStore.new()
	var release_text := ExecutionStore.new()
	var preview := ExecutionStore.new()
	if not baseline.open_manifest(plan["base"], plan["workspace_text_root"]) \
			or not candidate.open_manifest(plan["candidate"], plan["workspace_text_root"]) \
			or not release_text.open_manifest(plan["release"], plan["packed_text_root"]) \
			or not preview.open_manifest(plan["preview"], plan["workspace_text_root"]):
		return {"error": "manifest open", "details": [baseline.last_error, candidate.last_error, release_text.last_error, preview.last_error]}
	var cue_overlay := SessionCues.new()
	var release_manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(plan["base"]))
	if not cue_overlay.configure(plan["cue_directory"], release_manifest):
		return {"error": cue_overlay.last_error}
	var seen := {}
	var totals := {"scenes": 0, "legacy_lines": 0, "supplements": 0, "normal_sequential_edges": 0, "verified_chapter_cues": 0}
	for case: Dictionary in plan["scenes"]:
		var scene: String = case["scene"]
		var old := baseline.load_scene("OT", scene)
		var updated := candidate.load_scene("OT", scene)
		var packed := release_text.load_scene("OT", scene)
		var trial := preview.load_scene("OT", scene)
		if old.is_empty() or updated.is_empty() or packed.is_empty() or trial.is_empty():
			return {"error": "scene load", "scene": scene}
		if old["steps"] != updated["steps"] or old["entry"] != updated["entry"]:
			return {"error": "old step sequence moved in production dispatch mode", "scene": scene}
		var old_native_ids: Array = old["native_lines"].map(func(x): return x["id"])
		var new_native_ids: Array = updated["native_lines"].map(func(x): return x["id"])
		if old_native_ids != new_native_ids:
			return {"error": "old native Store aliases moved or duplicated", "scene": scene}
		if case.get("cue_regression", false):
			var old_cues := cue_overlay.apply(old)
			var new_cues := cue_overlay.apply(updated)
			if old_cues.is_empty() or new_cues.is_empty() or old_cues["steps"] != new_cues["steps"]:
				return {"error": "first chapter cue regression", "scene": scene, "details": cue_overlay.last_error}
			totals["verified_chapter_cues"] += 1

		var counters := {"legacy_lines": 0, "supplements": 0, "normal_sequential_edges": 0}
		var lifted: Dictionary = updated["original_dialogue"]
		for step: Dictionary in old["steps"]:
			if step["kind"] != "line":
				continue
			var old_id: String = step["id"]
			var source_pc := str(int(lifted["by_old_step"][old_id]))
			var entry: Dictionary = lifted["by_h462"][source_pc]
			if entry["legacy_step"] != old_id or int(entry["operand_pc"]) != int(step["origin"]["site"]["source_address"]):
				return {"error": "old source identity", "scene": scene, "line": old_id}
			var a := baseline.read_line(old, step)
			var b := candidate.read_line(updated, step)
			if a.is_empty() or b.is_empty() or a != b:
				return {"error": "old text, speaker, or voice binding read changed", "scene": scene, "line": old_id,
						"details": [baseline.last_error, candidate.last_error]}
			counters["legacy_lines"] += 1

		for item: Dictionary in case["native"]:
			var id: String = item["step"]
			var source_pc := str(int(item["h462_pc"]))
			var op: Dictionary = lifted["by_h462"][source_pc]
			var native := candidate.read_native_line(updated, id)
			var released := release_text.read_native_line(packed, id)
			var wait := str(int(op["expected_wait_pc"]))
			if op["site_id"] != item["site_id"] or op["data_step_id"] != id or op["legacy_step"] != null \
					or int(lifted["by_old_native_step"][id]) != int(item["h462_pc"]) \
					or int(lifted["by_read_id"][str(int(op["read_id"]))]) != int(item["h462_pc"]) \
					or int(lifted["waits"][wait]["submitted_h462_pc"]) != int(item["h462_pc"]):
				return {"error": "native identity or wrapper", "scene": scene, "line": id}
			if native.is_empty() or native != released or native.get("speaker") != "" \
					or native.has("voice") or native.has("voice_request") or native.has("voice_gate") \
					or String(native.get("text", "")).sha256_text() != item["zh_sha256"]:
				return {"error": "supplement window/voice mismatch", "scene": scene, "line": id,
						"details": [candidate.last_error, release_text.last_error]}
			counters["supplements"] += 1

		for edge: Dictionary in case["preview_edges"]:
			var expected: Array = edge["steps"]
			var from: String = edge["from"]
			for next: String in expected:
				var observed := preview.next_reference(trial, from)
				if observed.get("step") != next:
					return {"error": "ordinary sequential edge not read", "scene": scene, "from": from, "want": next}
				if next != expected.back() and preview.read_line(trial, preview.step_at(trial, next)).is_empty():
					return {"error": "inserted line cannot be read through the default step interface", "scene": scene, "step": next}
				from = next
			if baseline.next_reference(old, edge["from"]).get("step") != expected.back():
				return {"error": "baseline ordinary edge differs", "scene": scene, "from": edge["from"]}
			counters["normal_sequential_edges"] += expected.size() - 1

		if counters["legacy_lines"] != int(case["legacy_count"]):
			return {"error": "reader denominator mismatch", "scene": scene, "counts": counters}
		seen[scene] = counters
		totals["scenes"] += 1
		for key: String in counters:
			totals[key] += counters[key]
	if totals["supplements"] != 95 or totals["normal_sequential_edges"] != 44:
		return {"error": "probe denominator mismatch", "counts": totals}
	return {"schema": "ot-r05-body-store-probe/1", "totals": totals, "scenes": seen}

