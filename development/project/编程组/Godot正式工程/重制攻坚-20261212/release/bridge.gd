extends Node

func _ready() -> void:
	call_deferred("_run")

func _run() -> void:
	var tree := get_tree()
	var scene := tree.current_scene
	if scene == null or scene != self:
		push_error("A1 bridge requires the isolated runner scene")
		tree.quit(5)
		return
	var probe = load("res://a1_probe.gd")
	if probe == null or not probe.can_instantiate():
		tree.quit(6)
		return
	ProjectSettings.set_setting("application/run/main_scene", "res://formal/title_startup.tscn")
	tree.current_scene = null
	tree.set_script(probe)
	if tree.get_script() != probe:
		tree.quit(7)
		return
	queue_free()
	tree.call_deferred("_initialize")
