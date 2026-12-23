extends RefCounted
const Archive := preload("res://fast/archive.gd")

## A store owns its cursor. Opening the manuscript once avoids re-reading its
## directory and the same data block on each advance. Callers still enforce
## the original offset, length, and individual line digest before parsing.
var name:=""
var current: FileAccess

func reset() -> void:
	if current:
		current.close()
	current=null
	name=""

func at(path: String) -> FileAccess:
	if current and path==name and current.is_open():
		return current
	reset()
	current=Archive.open_read(path)
	if current:
		name=path
	return current
