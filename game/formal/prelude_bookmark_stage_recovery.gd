extends RefCounted
const FastIntegrity := preload("res://fast/integrity.gd")

const Shell := preload("res://prelude_full_flow_shell.gd")
const Bookmark := preload("res://formal/prelude_chapter_bookmark.gd")
const REGISTRY := "resource-review/full-flow-shell-next/registry.json"
const ADAPTERS := ["p01", "p020304", "02", "03", "03fill", "p04zoom", "p04trans69"]


static func prepare(active_shell, old_stage: Control, canvas: CanvasLayer,
		checkpoint: Dictionary, selection: Dictionary, gate, pictures, audio, access: Dictionary,
		initial_stage := false) -> Dictionary:
	if active_shell == null or not is_instance_valid(canvas) \
			or not checkpoint.get("reference") is Dictionary \
			or not checkpoint.get("stage") is Dictionary or not checkpoint.get("audio") is Dictionary:
		return {}
	if initial_stage:
		if is_instance_valid(old_stage) or not canvas.is_inside_tree():
			return {}
	elif not is_instance_valid(old_stage) or old_stage.get_parent() != canvas:
		return {}
	var reference: Dictionary = checkpoint.reference
	var scene: String = reference.get("scene", "")
	var profile: Dictionary = active_shell.scene_index.get(scene, {})
	if (profile.get("stage_adapter") not in ADAPTERS or selection.get("scene") != scene
			or selection.get("source_sha256") != profile.get("source_sha256")
			or selection.get("stage_program_sha256") != profile.get("stage_program", {}).get("sha256")):
		return {}
	var ready_shell: Shell = active_shell
	if active_shell.scene_name != scene:
		if initial_stage:
			# This shell belongs only to the scratch owner. Its registry can be reused
			# after rechecking the inputs that establish the target registration.
			if not _private_inputs_current(ready_shell, profile.stage_adapter):
				return {}
		else:
			# Registration clears scene tables. Keep a live owner's cursor isolated.
			ready_shell = Shell.new()
			if not ready_shell.configure(active_shell.base, active_shell.base.path_join(REGISTRY), active_shell.receipt_verifier):
				return {}
		if ready_shell.register(scene).get("ok") != true:
			return {}
	var line: Dictionary = ready_shell.steps.get(reference.get("step", ""), {})
	if not gate.validate_checkpoint(checkpoint, selection, line):
		return {}
	var replacement := ready_shell.new_checkpoint_stage() if initial_stage else ready_shell.new_candidate_stage()
	if not is_instance_valid(replacement):
		return {}
	if (replacement.get_script().resource_path != "res://candidate_stage_%s.gd" % profile.stage_adapter
			or replacement.get("SourceSha") != selection.source_sha256
			or not Bookmark.valid_wire(checkpoint.stage, checkpoint.audio, replacement)):
		replacement.free()
		return {}
	var pages := Bookmark.prepare_stage(checkpoint.stage, pictures, access)
	var sound := Bookmark.prepare_audio(checkpoint.audio, audio)
	if pages.is_empty() or sound.is_empty():
		replacement.free()
		return {}
	replacement.hide()
	replacement.process_mode = Node.PROCESS_MODE_DISABLED
	canvas.add_child(replacement)
	var frame := preload("res://formal/hd_frame.gd").bounds(canvas)
	replacement.position = frame.position if initial_stage else old_stage.position
	replacement.size = frame.size if initial_stage else old_stage.size
	if not Bookmark.apply_stage(checkpoint.stage, pages, replacement):
		replacement.free()
		return {}
	return {"stage":replacement, "shell":ready_shell, "line":line, "sound":sound}


static func _private_inputs_current(shell: Shell, target_adapter: String) -> bool:
	var registry := shell.registry
	var adapter: Dictionary = registry.adapter_groups.get(target_adapter, {})
	if (FastIntegrity.file(shell.base.path_join(REGISTRY)) != Shell.REG_SHA
			or not shell._pin(registry.execution_manifest) or not shell._pin(registry.mapping)
			or not shell._pin(adapter)):
		return false
	var file: String = String(adapter.file).get_file()
	var resource := "res://" + file
	if OS.has_feature("template"):
		var script := ResourceLoader.load(resource, "GDScript") as Script
		return script != null and script.can_instantiate()
	var digest := FastIntegrity.file(resource)
	return not digest.is_empty() and digest in [adapter.sha256, Shell.IMAGE_ADAPTER_SHA.get(file), Shell.PRODUCT_ADAPTER_SHA.get(file)]


static func publish(prepared: Dictionary, old_stage: Control, finish, dialogue: Control,
		audio: Node, paused: bool, initial_canvas: CanvasLayer = null) -> bool:
	var replacement: Control = prepared.get("stage")
	if not is_instance_valid(replacement) or replacement == old_stage:
		return false
	if is_instance_valid(initial_canvas):
		if is_instance_valid(old_stage) or not initial_canvas.is_inside_tree() \
				or replacement.get_parent() != initial_canvas:
			return false
	elif not is_instance_valid(old_stage) or replacement.get_parent() != old_stage.get_parent():
		return false
	# Adopt validates both real surfaces before mutating the finish owner.
	# The chapter, source flags and audio are committed by the caller only after this succeeds.
	if not is_instance_valid(finish) or not finish.adopt(replacement, dialogue, audio):
		replacement.free()
		return false
	if is_instance_valid(old_stage):
		old_stage.hide()
		old_stage.process_mode = Node.PROCESS_MODE_DISABLED
	replacement.process_mode = Node.PROCESS_MODE_DISABLED if paused else Node.PROCESS_MODE_INHERIT
	replacement.show()
	if is_instance_valid(old_stage):
		old_stage.queue_free()
	return true
