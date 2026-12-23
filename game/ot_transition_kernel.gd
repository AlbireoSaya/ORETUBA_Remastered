extends RefCounted
## OT3131 RGB packed rule reference and OT3152 whole-row strips. The caller
## must give *already composed*, opaque ordinary pages. The primary linked
## text/UI queue is NOT part of either source image. Do not use a mask PNG
## with non-gray channels or resize an indexed mask in this exact reference.

static func rule_effective_width(word: int) -> int:
	return 32 if word == 0 else word

static func rule_pixel(old_rgb: Vector3i, new_rgb: Vector3i, mask: int, neighbor_mask: int, width: int, progress: int, has_pair: bool) -> Vector3i:
	# Independent source review OT3131:
	# paired hard edges only below width 512; otherwise PMULHW signed high word.
	if progress <= 0:
		return old_rgb
	if progress >= 255:
		return new_rgb
	var phase := floori(float((256 + width) * progress) / 256.0)
	if width < 512 and has_pair:
		if mask >= phase and neighbor_mask >= phase:
			return old_rgb
		if mask < phase - width and neighbor_mask < phase - width:
			return new_rgb
	if width <= 0:
		# Wrappers replace a zero width with 32. Native zero-width direct
		# test is outside this positive-width runtime path.
		return old_rgb if mask >= phase else new_rgb
	var weight := clampi(int(float((mask - (phase - width)) * 255) / float(width)), 0, 255)
	return Vector3i(
		_packed_channel(old_rgb.x, new_rgb.x, weight),
		_packed_channel(old_rgb.y, new_rgb.y, weight),
		_packed_channel(old_rgb.z, new_rgb.z, weight))

static func _packed_channel(a: int, b: int, w: int) -> int:
	return clampi(b + 2 * floori(float((a - b) * w) / 512.0), 0, 255)

static func valid_inputs(old_page: Image, new_page: Image, mask: Image = null) -> bool:
	if old_page == null or new_page == null or old_page.is_empty() or new_page.is_empty():
		return false
	if old_page.get_size() != new_page.get_size() or old_page.get_format() != Image.FORMAT_RGBA8 or new_page.get_format() != Image.FORMAT_RGBA8:
		return false
	if mask == null:
		return true
	return not mask.is_empty() and mask.get_size() == old_page.get_size() and mask.get_format() == Image.FORMAT_R8

static func rule_frame(old_page: Image, new_page: Image, mask: Image, width: int, progress: int) -> Image:
	if mask == null or width <= 0 or width > 65535 or not valid_inputs(old_page, new_page, mask):
		return null
	if progress <= 0:
		return old_page.duplicate()
	if progress >= 255:
		return new_page.duplicate()
	var w := old_page.get_width()
	var h := old_page.get_height()
	var old := old_page.get_data()
	var next := new_page.get_data()
	var indices := mask.get_data()
	var dst := PackedByteArray()
	dst.resize(w*h*4)
	var phase := floori(float((256 + width) * progress) / 256.0)
	# Compute old contribution for every mask index once, not per pixel.
	var weights := PackedInt32Array()
	weights.resize(256)
	for m in range(256):
		weights[m] = clampi(int(float((m - (phase - width)) * 255) / float(width)), 0, 255)
	for y in range(h):
		var row := y*w
		var x := 0
		while x < w:
			var i := row+x
			var p := i*4
			var paired := x+1 < w
			var m := indices[i]
			var n := indices[i+1] if paired else -1
			if paired and width < 512 and m >= phase and n >= phase:
				for k in range(8):
					dst[p+k] = old[p+k]
				x += 2
				continue
			if paired and width < 512 and m < phase-width and n < phase-width:
				for k in range(8):
					dst[p+k] = next[p+k]
				x += 2
				continue
			var count := 2 if paired else 1
			for dx in range(count):
				var j := p+dx*4
				var weight := weights[indices[i+dx]]
				dst[j] = _packed_channel(old[j],next[j],weight)
				dst[j+1] = _packed_channel(old[j+1],next[j+1],weight)
				dst[j+2] = _packed_channel(old[j+2],next[j+2],weight)
				dst[j+3] = 255
			x += count
	return Image.create_from_data(w,h,false,Image.FORMAT_RGBA8,dst)

static func strips_frame(old_page: Image, new_page: Image, edge_rows: int, from_center: bool) -> Image:
	# Exact row copy given a proven edge-row count, including both endpoints.
	# Arbitrary time→row rounding is separate: source review confirms quarter
	# and endpoints at even height; this does not infer unbundled native core.
	if not valid_inputs(old_page,new_page):
		return null
	var w := old_page.get_width()
	var h := old_page.get_height()
	if h % 2 != 0 or edge_rows < 0 or edge_rows > h/2:
		return null
	var out: Image = old_page.duplicate() if not from_center else new_page.duplicate()
	if edge_rows == 0:
		return out
	var half := (h>>1)
	var source := new_page if not from_center else old_page
	var upper := half-edge_rows
	var lower := half
	out.blit_rect(source,Rect2i(0,upper,w,edge_rows),Vector2i(0,0))
	out.blit_rect(source,Rect2i(0,lower,w,edge_rows),Vector2i(0,h-edge_rows))
	return out

static func strip_edge_rows_for_candidate(tick: int, height: int, from_center: bool) -> int:
	# Godot phase2 candidate clock; source OT3152 review verifies 24-high
	# quarters and endpoints, but arbitrary phase/height is not claimed exact.
	if height <= 0 or height % 2 != 0 or tick < 0 or tick > 256:
		return -1
	return floori(float((height>>1) * (256-tick if from_center else tick))/256.0)

static func scroll_frame(old_page: Image,new_page: Image,new_columns: int,direction: int) -> Image:
	# OT3148 direction 0 left, 2 right; exact row copies for specified columns.
	if not valid_inputs(old_page,new_page) or direction not in [0,2]:
		return null
	var w := old_page.get_width()
	var h := old_page.get_height()
	if new_columns < 0 or new_columns > w:
		return null
	var old_columns := w-new_columns
	var result := Image.create_empty(w,h,false,Image.FORMAT_RGBA8)
	if direction == 2:
		if old_columns > 0:
			result.blit_rect(old_page,Rect2i(new_columns,0,old_columns,h),Vector2i.ZERO)
		if new_columns > 0:
			result.blit_rect(new_page,Rect2i(0,0,new_columns,h),Vector2i(old_columns,0))
	else:
		if new_columns > 0:
			result.blit_rect(new_page,Rect2i(old_columns,0,new_columns,h),Vector2i.ZERO)
		if old_columns > 0:
			result.blit_rect(old_page,Rect2i(0,0,old_columns,h),Vector2i(new_columns,0))
	return result

static func cross_frame_candidate(old_page: Image,new_page: Image,progress: int) -> Image:
	# Bounded: OT3148 old RGB102030 at midpoint 127 gives 081018 to black,
	# 868E96 to white, both match this scalar formula. Full native OT3118
	# cross pixel receipt isn't in this package; do not label all pixels exact.
	if not valid_inputs(old_page,new_page):
		return null
	if progress<=0:
		return old_page.duplicate()
	if progress>=255:
		return new_page.duplicate()
	var old:=old_page.get_data()
	var nxt:=new_page.get_data()
	var out:=PackedByteArray()
	out.resize(old.size())
	for j in range(0,old.size(),4):
		out[j]=clampi(old[j]+floori(float((nxt[j]-old[j])*progress)/256.0),0,255)
		out[j+1]=clampi(old[j+1]+floori(float((nxt[j+1]-old[j+1])*progress)/256.0),0,255)
		out[j+2]=clampi(old[j+2]+floori(float((nxt[j+2]-old[j+2])*progress)/256.0),0,255)
		out[j+3]=255
	return Image.create_from_data(old_page.get_width(),old_page.get_height(),false,Image.FORMAT_RGBA8,out)

static func flip_index_mask(mask: Image, horizontal: bool, vertical: bool) -> Image:
	# H391/H390 mode 0xFFFF operates on all 8-bit indices, not color.
	if mask==null or mask.is_empty() or mask.get_format()!=Image.FORMAT_R8:
		return null
	var copy:Image=mask.duplicate()
	if horizontal:
		copy.flip_x()
	if vertical:
		copy.flip_y()
	return copy
