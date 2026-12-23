extends RefCounted

const DataPaths := preload("res://formal/data_paths.gd")
const Domain := preload("res://formal/progress_domain.gd")
const Storage := preload("res://formal/player_storage.gd")
const READ_KEY := "prelude-flow-read"
const READ_SCHEMA := "wingless-prelude-flow-read/1"
const PICTURE_KEY := "prelude-flow-picture"
const PICTURE_SCHEMA := "wingless-prelude-flow-picture/1"


static func load_frames(mode := "", validity := {}) -> Dictionary:
	if mode.is_empty():
		mode = Domain.active_mode()
	var read := Storage.read(READ_KEY, mode)
	var picture := Storage.read(PICTURE_KEY, mode)
	var reads_ok: bool = read.get("schema") == READ_SCHEMA and read.get("frames") is Dictionary
	var pictures_ok: bool = picture.get("schema") == PICTURE_SCHEMA and picture.get("images") is Dictionary
	validity.ok = (reads_ok or not Storage.has_revision(READ_KEY, mode)) and (pictures_ok or not Storage.has_revision(PICTURE_KEY, mode))
	if pictures_ok:
		for node: Variant in picture.images:
			var images: Variant = picture.images[node]
			if not node is String or not images is Dictionary:
				validity.ok = false
				continue
			for step: Variant in images:
				var image: Variant = images[step]
				if not step is String or not image is Dictionary or not image.get("reference") is Dictionary:
					validity.ok = false
					continue
				var ref: Dictionary = image.reference
				if ref.get("step") != step or "Prelude:" + str(ref.get("scene", "")) != node:
					validity.ok = false
	if not reads_ok:
		return {}
	var frames: Dictionary = read["frames"]
	if not pictures_ok:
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
static func save_frames(frames: Dictionary, mode := "") -> bool:
	return save_frames_outcome(frames, mode).pictures


static func save_frames_outcome(frames: Dictionary, mode := "") -> Dictionary:
	if mode.is_empty():
		mode = Domain.active_mode()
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
	if not Storage.write(READ_KEY, {"schema": READ_SCHEMA, "frames": frames}, {}, mode):
		return {"reads": false, "pictures": false}
	return {"reads": true, "pictures": Storage.write(PICTURE_KEY, {"schema": PICTURE_SCHEMA, "images": images}, {}, mode)}


# These saves belong to the chapter picker. Inspect them during an explicit
# mode switch so an unreadable target is never adopted as fresh progress.
static func chapter_saves_valid(mode: String) -> bool:
	const CHAPTER_READS := "prelude-chapter-reads"
	if Storage.has_revision(CHAPTER_READS, mode):
		var saved := Storage.read(CHAPTER_READS, mode)
		if saved.get("schema") != "prelude-chapter-lines/1" or not saved.get("reads") is Dictionary:
			return false
		for row: Variant in saved.reads:
			if row not in ["0", "1", "2", "3", "4", "5"] or not saved.reads[row] is Dictionary:
				return false
			for step: Variant in saved.reads[row]:
				if not step is String or step.is_empty() or saved.reads[row][step] != true:
					return false
	for row: int in range(6):
		var key := "prelude-chapter-%d" % row
		if Storage.has_revision(key, mode):
			var checkpoint := Storage.read(key, mode)
			if checkpoint.is_empty():
				return false
			var opening: Script = load("res://formal/prelude_opening.gd")
			if opening == null or not opening.preflight_read_checkpoint(DataPaths.root(), checkpoint, row):
				return false
	return true
