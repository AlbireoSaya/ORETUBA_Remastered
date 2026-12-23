extends SceneTree


func _initialize() -> void:
	_launch.call_deferred()


func _launch() -> void:
	root.add_child(preload("res://formal/ota_continuous_probe.gd").new())
	change_scene_to_file("res://formal/player.tscn")
