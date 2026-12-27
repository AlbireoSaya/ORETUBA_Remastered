extends RefCounted
## The offline Android packer fills the table in its private build only.
## Original SHA-256 -> [original length, packaged length, packaged SHA-256, width, height].
const Paths := preload("res://formal/data_paths.gd")
const ROOT := "res://wingless-data/formal_data"
const FILMS := {}


static func _bundled(original: String) -> bool:
	return (OS.has_feature("android") and OS.has_feature("wingless_apk")
		and Paths.root() == ROOT and FILMS.has(original))


## Prelude and the gallery check identity and availability. They never open
## a decoder here. Every playback attempt still needs a fresh digest below.
static func preflight(path: String, original: String, original_bytes: int = -1) -> bool:
	if not _bundled(original):
		return false
	var film: Array = FILMS[original]
	var expected := ROOT.path_join("media/%s/%s.mp4" % [original.left(2), original])
	return (path == expected and (original_bytes == -1 or original_bytes == film[0])
		and FileAccess.file_exists(path) and FileAccess.get_size(path) == film[1])


static func verified_file(path: String, original: String, original_bytes: int = -1) -> bool:
	return (preflight(path, original, original_bytes)
		and FileAccess.get_sha256(path) == FILMS[original][2])


static func matches_raster(original: String, width: Variant, height: Variant) -> bool:
	if not _bundled(original):
		return false
	var film: Array = FILMS[original]
	return width == film[3] and height == film[4]
