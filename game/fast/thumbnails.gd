extends RefCounted
## One page at a time. Workers only see JPEG bytes and their own Image.
## Texture creation and all access to the actual UI records stay on the
## calling thread. No result can be delivered to a later page.

var _data: Array[PackedByteArray] = []
var _images: Array[Image] = []


static func attach(records: Array[Dictionary]) -> void:
	var job := new()
	var slots: Array[Dictionary] = []
	for record in records:
		if record.get("preview_hidden") == true or record.has("texture"):
			continue
		var jpeg: Variant = record.get("thumbnail")
		if jpeg is PackedByteArray and not jpeg.is_empty():
			job._data.append(jpeg)
			slots.append(record)
	if slots.is_empty():
		return
	job._images.resize(slots.size())
	var workers := mini(slots.size(), mini(4, OS.get_processor_count()))
	var group := -1
	if workers > 1 and Thread.is_main_thread() and not OS.has_environment("WINGLESS_CAPTURE_MANAGED"):
		group = WorkerThreadPool.add_group_task(job._decode, slots.size(), workers, true, "Save previews")
	if group >= 0:
		WorkerThreadPool.wait_for_group_task_completion(group)
	else:
		for i in slots.size():
			job._decode(i)
	for i in slots.size():
		if job._images[i] != null:
			slots[i]["texture"] = ImageTexture.create_from_image(job._images[i])


func _decode(i: int) -> void:
	var image := Image.new()
	if image.load_jpg_from_buffer(_data[i]) == OK:
		_images[i] = image
