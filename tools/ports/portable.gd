extends Control

# Load after the original resources are visible in the exported pack.
func _ready() -> void:
	if not _bind_uids():
		push_error("Conflicting or damaged Wingless resource index.")
		get_tree().quit(2)
		return
	var startup := load("res://ports/start.gd") as Script
	if startup == null or not startup.can_instantiate():
		push_error("Wingless portable startup is missing.")
		get_tree().quit(2)
		return
	add_child(startup.new())


func _bind_uids() -> bool:
	var file := FileAccess.open("res://ports/base_uids.bin", FileAccess.READ)
	if not file or file.get_length() > 1024 * 1024:
		return false
	var count := file.get_32()
	if count < 1 or count > 8192:
		return false
	for i in count:
		var uid := file.get_64()
		var length := file.get_32()
		if length > 8192 or length + file.get_position() > file.get_length():
			return false
		var path := file.get_buffer(length).get_string_from_utf8()
		if not path.begins_with("res://"):
			return false
		if ResourceUID.has_id(uid):
			if ResourceUID.get_id_path(uid) != path:
				return false
		else:
			ResourceUID.add_id(uid, path)
	return file.get_position() == file.get_length()
