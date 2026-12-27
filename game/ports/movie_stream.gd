extends RefCounted
## The original MP4 is admitted by the story catalog (or the maker's hash).
## Apple platforms use the OS reader. Other native targets use EIRTeam.FFmpeg.
const Paths := preload("res://formal/data_paths.gd")
const FFMPEG := &"FFmpegVideoStream"
const EXTENSION := "res://addons/ffmpeg/ffmpeg.gdextension"
const APPLE := &"WinglessAppleVideo"
const APPLE_SCRIPT := "res://ports/apple_video.gd"
const COMPANIONS := "res://ports/portable_movies.json"


static func open(path: String) -> VideoStream:
	var local := ProjectSettings.globalize_path(path) if path.begins_with("res://") else path
	# Optional fallback distributions may include a publisher-verified Ogg
	# Theora stream. Never discover an arbitrary .ogv by its filename alone.
	if FileAccess.file_exists(COMPANIONS):
		var companion := _companion(local)
		if companion != null:
			return companion
	if ClassDB.class_exists(APPLE) and ClassDB.can_instantiate(APPLE):
		var native: VideoStream = load(APPLE_SCRIPT).new()
		native.file = local
		return native
	if not ClassDB.class_exists(FFMPEG) and FileAccess.file_exists(EXTENSION):
		GDExtensionManager.load_extension(EXTENSION)
	if ClassDB.class_exists(FFMPEG) and ClassDB.can_instantiate(FFMPEG):
		var stream := ClassDB.instantiate(FFMPEG) as VideoStream
		if stream != null:
			stream.file = local
			return stream
	return null


static func decoder(stream: VideoStream) -> String:
	if stream.get_script() != null and stream.get_script().resource_path == APPLE_SCRIPT:
		return "WinglessAppleVideo"
	return stream.get_class()


static func accepts(name: Variant) -> bool:
	return name == "FFmpegVideoStream" \
		or (name == "WinglessAppleVideo" and ClassDB.class_exists(APPLE)) \
		or (name == "VideoStreamTheora" and FileAccess.file_exists(COMPANIONS))


static func _companion(path: String) -> VideoStream:
	var base := Paths.content_dir().simplify_path().trim_suffix("/") + "/"
	if not path.begins_with(base) or path != path.simplify_path() or path.get_extension().to_lower() != "mp4":
		return null
	var companion := path.get_basename() + ".ogv"
	var table: Variant = JSON.parse_string(FileAccess.get_file_as_string(COMPANIONS))
	if not table is Dictionary:
		return null
	var entry: Variant = table.get(companion.trim_prefix(base))
	if not entry is Array or entry.size() != 2 or not FileAccess.file_exists(companion) \
			or FileAccess.get_size(companion) != int(entry[0]) or FileAccess.get_sha256(companion) != entry[1]:
		return null
	var stream := VideoStreamTheora.new()
	stream.file = companion
	return stream
