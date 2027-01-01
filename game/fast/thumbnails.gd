extends RefCounted
## One page at a time. Workers only see JPEG bytes and their own Image.
## Texture creation and all access to the actual UI records stay on the
## calling thread. No result can be delivered to a later page.

# Current screenshots are at most 480 x 640. Leave room for older
# previews but bound the decoded allocation, independently of file size.
const MAX_PIXELS := 2048 * 2048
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
	var jpeg := _data[i]
	if not _has_frame(jpeg):
		return
	var image := Image.new()
	if image.load_jpg_from_buffer(jpeg) == OK and not image.is_empty():
		_images[i] = image


# Check the JPEG envelope and frame size before asking Godot to
# allocate pixels. The decoder still checks the actual scan data.
static func _has_frame(jpeg: PackedByteArray) -> bool:
	if jpeg.size() < 12 or jpeg[0] != 0xff or jpeg[1] != 0xd8 or jpeg[-2] != 0xff or jpeg[-1] != 0xd9:
		return false
	var at := 2
	var framed := false
	while at + 4 <= jpeg.size() - 2 and jpeg[at] == 0xff:
		var marker := jpeg[at + 1]
		if marker == 0xff:
			at += 1
			continue
		var size := (jpeg[at + 2] << 8) | jpeg[at + 3]
		if size < 2 or at + 2 + size > jpeg.size() - 2:
			return false
		if marker in [0xc0, 0xc1, 0xc2]:
			if size < 8 or framed:
				return false
			var height := (jpeg[at + 5] << 8) | jpeg[at + 6]
			var width := (jpeg[at + 7] << 8) | jpeg[at + 8]
			if width == 0 or height == 0 or width * height > MAX_PIXELS:
				return false
			framed = true
		elif marker == 0xda:
			return framed and size >= 6 and at + 2 + size < jpeg.size() - 2
		at += size + 2
	return false
