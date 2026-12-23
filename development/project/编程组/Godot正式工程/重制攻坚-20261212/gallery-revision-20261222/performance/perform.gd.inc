# Each table consists of role weights and short source-coordinate vectors.
# It contains no drawable colour pixels. Validate before creating the lookup.
var _performance := ""
var _live_speed := 140. / 60.
var _live_tail := 0.
var _live_track := false
var _live_mono := false

func _bind_performance(card: Dictionary) -> bool:
	_performance = PERF_CARD.get(card.get("sha256",""),"")
	if _performance.is_empty():
		return true
	var entry: Array = PERF[_performance]
	var w := int(entry[1])
	var h := int(entry[2])
	var path := "res://motion/events/" + _performance + ".bin"
	var raw := FileAccess.get_file_as_bytes(path)
	if raw.size() != int(entry[4]) or raw.is_empty():
		return false
	var hash := HashingContext.new()
	if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(raw) != OK or hash.finish().hex_encode() != entry[3]:
		return false
	var expanded := raw.decompress(w*h*4,FileAccess.COMPRESSION_DEFLATE)
	if expanded.size() != w*h*4:
		return false
	var field := Image.create_from_data(w,h,false,Image.FORMAT_RGBA8,expanded)
	if field == null or field.is_empty():
		return false
	var lookup := ImageTexture.create_from_image(field)
	if lookup == null:
		return false
	_mat.set_shader_parameter(&"perf_map",lookup)
	_live_speed = (104.55 if card.get("performance_scene","") == "p02_01e.sob" else 140.) / 60.
	_live_tail = 0.
	_live_mono = _performance == "live" and bool(card.get("concert_mono",false))
	if _live_mono:
		var scene := str(card.get("performance_scene",""))
		_live_tail = preload("res://motion/events/beat.gd").continuation(self,scene,_live_speed)
	_live_track = false
	_detail.performance = _performance
	return true

func _perform(t: float, state: Dictionary) -> void:
	match _performance:
		"stance":
			# Upper body pivots around the weight-bearing leg. One transform
			# for the complete face, the phone and the hand holding it.
			var breath := _lift(t,4.95,.137)
			var follow := _lift(t-.29,4.95,.137)
			var rock := sin(1.042*t+.71)+.29*sin(.673*t-1.08)
			var loose := sin(1.574*t-.26)+.28*sin(2.70*t+.75)
			_mat.set_shader_parameter(&"perform_a",Vector4(breath,follow,rock,loose))
		"rise":
			var drive := t*4.56+.23*sin(t*1.64)
			var surge := sin(drive)+.22*sin(2.*drive-.53)
			var trail := sin(drive-.86)+.19*sin(2.*drive-1.2)
			var gust := sin(10.3*t)+.56*sin(15.47*t+1.03)
			var drift := 1.92*sin(2.71*t)+.83*sin(4.32*t+.15)
			var shake_x := .48*sin(18.2*t)+.29*sin(12.91*t+2.14)
			var shake_y := .54*sin(16.3*t+.68)+.21*sin(21.2*t+.37)
			_mat.set_shader_parameter(&"perform_a",Vector4(drift,surge,trail,gust))
			_mat.set_shader_parameter(&"perform_b",Vector4(shake_x,shake_y,fposmod(t,64.),sin(drive-.31)))
		"aloft":
			var wave := 1.37*t+.092*sin(.532*t)
			var back_left := 9.68*sin(wave+.52)
			var back_right := 9.53*sin(wave-.57)
			var left := Vector2(.78*sin(.80*t),back_left+.71*sin(2.12*t))
			var low := Vector2(.92*sin(1.18*t-1.),back_left-.92*sin(1.94*t+.4))
			var centre := Vector2(1.27*sin(1.12*t+2.),11.81*sin(wave-.11)+.72*sin(2.62*t))
			var right := Vector2(1.03*sin(.92*t+.2),back_right+.67*sin(2.47*t))
			var near := Vector2(.73*sin(.83*t+4.),back_right-.92*sin(1.73*t-.18))
			_mat.set_shader_parameter(&"perform_a",Vector4(left.x,left.y,right.x,right.y))
			_mat.set_shader_parameter(&"perform_b",Vector4(centre.x,centre.y,low.x,low.y))
			_mat.set_shader_parameter(&"perform_c",Vector4(near.x,near.y,0.,0.))
		"live":
			# Continue at the local reference tempo when playback stops,
			# never seek or start an audio stream to feed the animation.
			var beat := float(state.get("concert_beat",-1.))
			if beat >= 0.:
				_live_tail = beat-t*_live_speed
				_live_track = true
			else:
				beat = t*_live_speed+_live_tail
				_live_track = false
			_mat.set_shader_parameter(&"performance_beat",beat)
			var body := _jump(beat)
			var follow := _jump(beat-.114)
			var left := _jump(beat+.153)
			var right := _jump(beat-.189)
			var arm := _jump(beat+.087)
			var wave := sin(beat*PI*.5+.53)
			var flick := sin(beat*PI*.5-1.18)
			var power := 1.+.13*cos(beat*PI)+.095*wave
			_mat.set_shader_parameter(&"perform_a",Vector4(body*power,follow*power,left,right))
			_mat.set_shader_parameter(&"perform_b",Vector4(arm*power,wave,flick,cos(beat*TAU)))
			_detail.concert_beat = beat
			_detail.concert_player = _live_track

static func _jump(beat: float) -> float:
	# Compression at the downbeat, fast push-off, short airborne arc, landing.
	var x := fposmod(beat,1.)
	var arc := smoothstep(.02,.45,x)*(1.-smoothstep(.47,.96,x))
	return arc-.46
