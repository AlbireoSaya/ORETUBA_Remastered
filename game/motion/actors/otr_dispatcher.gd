extends "res://formal/otr_visual_dispatcher.gd"
const PoseRenderer = preload("res://motion/actors/otr_renderer.gd")

func _init(host, actor_model, media_catalog) -> void:
	super(host, actor_model, media_catalog)
	render = PoseRenderer.new(stage, model)
