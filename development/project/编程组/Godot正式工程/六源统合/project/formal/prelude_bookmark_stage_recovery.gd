extends RefCounted

const Shell := preload("res://prelude_full_flow_shell.gd")
const Bookmark := preload("res://formal/prelude_chapter_bookmark.gd")
const REGISTRY := "resource-review/full-flow-shell-next/registry.json"
const ADAPTERS := ["p01", "p020304", "02", "03", "03fill", "p04zoom", "p04trans69"]


static func prepare(active_shell, old_stage: Control, canvas: CanvasLayer,
		checkpoint: Dictionary, selection: Dictionary, gate, pictures, audio, access: Dictionary) -> Dictionary:
	if active_shell == null or not is_instance_valid(old_stage) or not is_instance_valid(canvas) \
			or old_stage.get_parent() != canvas or not checkpoint.get("reference") is Dictionary \
			or not checkpoint.get("stage") is Dictionary or not checkpoint.get("audio") is Dictionary:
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
		# Registration can fail after clearing scene tables. Perform it on an
		# independent owner so cancellation leaves the live cursor usable.
		ready_shell = Shell.new()
		if not ready_shell.configure(active_shell.base, active_shell.base.path_join(REGISTRY), active_shell.receipt_verifier) \
				or ready_shell.register(scene).get("ok") != true:
			return {}
	var line: Dictionary = ready_shell.steps.get(reference.get("step", ""), {})
	if not gate.validate_checkpoint(checkpoint, selection, line):
		return {}
	var replacement := ready_shell.new_candidate_stage()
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
	replacement.position = old_stage.position
	replacement.size = old_stage.size
	if not Bookmark.apply_stage(checkpoint.stage, pages, replacement):
		replacement.free()
		return {}
	return {"stage":replacement, "shell":ready_shell, "line":line, "sound":sound}


static func publish(prepared: Dictionary, old_stage: Control, finish, dialogue: Control, audio: Node, paused: bool) -> bool:
	var replacement: Control = prepared.get("stage")
	if not is_instance_valid(replacement) or not is_instance_valid(old_stage) \
			or replacement == old_stage or replacement.get_parent() != old_stage.get_parent():
		return false
	# Adopt validates both real surfaces before mutating the finish owner.
	# The chapter, source flags and audio are committed by the caller only after this succeeds.
	if not is_instance_valid(finish) or not finish.adopt(replacement, dialogue, audio):
		replacement.free()
		return false
	old_stage.hide()
	old_stage.process_mode = Node.PROCESS_MODE_DISABLED
	replacement.process_mode = Node.PROCESS_MODE_DISABLED if paused else Node.PROCESS_MODE_INHERIT
	replacement.show()
	old_stage.queue_free()
	return true
