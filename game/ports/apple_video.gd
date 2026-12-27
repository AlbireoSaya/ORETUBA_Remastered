extends VideoStream
## Local MP4 playback through Apple's AVFoundation, using Godot for mixing and display.


func _instantiate_playback() -> VideoStreamPlayback:
	var playback := ApplePlayback.new()
	playback.source = self
	playback.path = file
	return playback


class ApplePlayback extends VideoStreamPlayback:
	const RATE := 48000
	var source: VideoStream
	var path := ""
	var _reader: RefCounted
	# VideoStreamPlayer retains this same texture throughout the playback.
	var _texture := ImageTexture.create_from_image(Image.create_empty(1, 1, false, Image.FORMAT_RGBA8))
	var _duration := 0.0
	var _time := 0.0
	var _paused := false
	var _playing := false
	var _pcm := PackedFloat32Array()
	var _offset := 0
	var _mixed := 0
	var _silent := false

	func _play() -> void:
		_start(0.0)

	func _start(from: float) -> void:
		_stop()
		source.set_meta(&"wingless_decode_failed", false)
		if not is_finite(from) or from < 0.0 or not ClassDB.can_instantiate(&"WinglessAppleVideo"):
			_fail()
			return
		_reader = ClassDB.instantiate(&"WinglessAppleVideo") as RefCounted
		if not _reader:
			_fail()
			return
		var duration: Variant = _reader.call(&"open_movie", path, from)
		if not duration is float or not is_finite(duration) or duration <= from or duration > 86400.0:
			_fail()
			return
		_duration = duration
		_time = from
		_mixed = roundi(from * RATE)
		_silent = false
		_playing = true
		_update(0.0)

	func _stop() -> void:
		_playing = false
		_reader = null
		_pcm.clear()
		_offset = 0
		_time = 0.0

	func _fail() -> void:
		# VideoStreamPlayer also emits finished after a failed update. Keep
		# that distinguishable from a natural end until the next play.
		source.set_meta(&"wingless_decode_failed", true)
		_duration = 0.0
		_stop()

	func _is_playing() -> bool:
		return _playing

	func _set_paused(value: bool) -> void:
		_paused = value

	func _is_paused() -> bool:
		return _paused

	func _get_length() -> float:
		return _duration

	func _get_playback_position() -> float:
		return _time

	func _seek(seconds: float) -> void:
		if _playing:
			if not is_finite(seconds):
				_fail()
				return
			_start(clampf(seconds, 0.0, maxf(0.0, _duration - 0.001)))

	func _set_audio_track(_idx: int) -> void:
		pass # The game uses the first audio track.

	func _get_texture() -> Texture2D:
		return _texture

	func _get_channels() -> int:
		return 2

	func _get_mix_rate() -> int:
		return RATE

	func _supply_pcm() -> bool:
		# Keep at most one unconsumed block if the Godot resampler is full.
		var goal := roundi(minf(_time + 0.10, _duration) * RATE)
		while not _silent and _mixed < goal:
			if _offset == _pcm.size():
				var block: Variant = _reader.call(&"next_audio")
				if not block is PackedByteArray or block.size() % 8 != 0:
					return false
				if block.is_empty():
					_silent = true
					break
				_pcm = block.to_float32_array()
				_offset = 0
			var frames := mini((_pcm.size() - _offset) >> 1, goal - _mixed)
			var written := mix_audio(frames, _pcm, _offset)
			if written < 0 or written > frames:
				return false
			if written == 0:
				break
			_mixed += written
			_offset += written * 2
		return true

	func _update(delta: float) -> void:
		if not _playing or _paused:
			return
		if not is_finite(delta) or delta < 0.0:
			_fail()
			return
		# Leave the final image on screen for at least one render tick.
		if _time >= _duration:
			_playing = false
			_reader = null
			return
		_time = minf(_duration, _time + delta)
		var pixels: Variant = _reader.call(&"next_frame", _time)
		if not pixels is PackedByteArray or not _supply_pcm():
			_fail()
			return
		if pixels.is_empty():
			return
		if pixels.size() < 8:
			_fail()
			return
		var count: int = pixels.size() - 8
		var w: int = pixels.decode_u32(count)
		var h: int = pixels.decode_u32(count + 4)
		# Drop the dimensions in place instead of slicing a full-frame copy.
		if w <= 0 or h <= 0 or w > 4096 or h > 4096 or count != w * h * 4 or pixels.resize(count) != OK:
			_fail()
			return
		var image := Image.create_from_data(w, h, false, Image.FORMAT_RGBA8, pixels)
		if not image or image.is_empty():
			_fail()
			return
		if _texture.get_width() != w or _texture.get_height() != h:
			_texture.set_image(image)
		else:
			_texture.update(image)
