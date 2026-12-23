extends AudioStreamPlayer
## A single original acknowledgment for the hero selected in the wheel.

const Source := preload("res://flowchart/flow_guide_voice_source.gd")
var _root := ""


func configure(path: String) -> void:
	_root = path


func play_hero(hero_id: String) -> void:
	stop()
	stream = Source.stream(hero_id, _root)
	if stream != null:
		play()
