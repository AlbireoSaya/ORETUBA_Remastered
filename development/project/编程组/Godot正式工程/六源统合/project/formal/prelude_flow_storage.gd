extends RefCounted

const Storage := preload("res://formal/player_storage.gd")
const READ_KEY := "prelude-flow-read"
const READ_SCHEMA := "wingless-prelude-flow-read/1"
const PICTURE_KEY := "prelude-flow-picture"
const PICTURE_SCHEMA := "wingless-prelude-flow-picture/1"


static func load_frames() -> Dictionary:
	var read := Storage.read(READ_KEY)
	if read.get("schema") != READ_SCHEMA or not read.get("frames") is Dictionary:
		return {}
	var frames: Dictionary = read["frames"]
	var picture := Storage.read(PICTURE_KEY)
	if picture.get("schema") != PICTURE_SCHEMA or not picture.get("images") is Dictionary:
		return frames
	for node: Variant in frames:
		var rows: Variant = frames[node]
		var images: Variant = picture["images"].get(node)
		if not rows is Array or not images is Dictionary:
			continue
		for row: Variant in rows:
			if not row is Dictionary or not row.get("reference") is Dictionary:
				continue
			var step: Variant = row["reference"].get("step")
			var image: Variant = images.get(step)
			if image is Dictionary:
				row["picture"] = image
	return frames


# The caller hands over an owned copy of the archive.
static func save_frames(frames: Dictionary) -> bool:
	return save_frames_outcome(frames).pictures


static func save_frames_outcome(frames: Dictionary) -> Dictionary:
	var images := {}
	for node: String in frames:
		for row: Dictionary in frames[node]:
			if not row.has("picture"):
				continue
			if not images.has(node):
				images[node] = {}
			images[node][row["reference"]["step"]] = row["picture"]
			row.erase("picture")
	# Publish read evidence first. A second-write failure or corrupt picture
	# file leaves the actual read index and the common save custody intact.
	if not Storage.write(READ_KEY, {"schema": READ_SCHEMA, "frames": frames}):
		return {"reads": false, "pictures": false}
	return {"reads": true, "pictures": Storage.write(PICTURE_KEY, {"schema": PICTURE_SCHEMA, "images": images})}
