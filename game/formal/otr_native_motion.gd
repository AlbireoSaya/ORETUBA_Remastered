extends RefCounted
## Retail op81's non-zoom key interpolation on the verified native actor.

static func compile(rows: Array, period: int, loop: bool, position: Vector2i, origin: Vector2i) -> Dictionary:
	if rows.is_empty() or period <= 0:
		return {"ok":false,"status":"otr_motion_path_or_timing_unproved"}
	var segments: Array[Dictionary] = []
	var start := position
	for row: Dictionary in rows:
		var anchor: Variant = row.get("anchor")
		if anchor != null and (not anchor is Array or anchor.size() != 2):
			return {"ok":false,"status":"otr_native_motion_anchor_unverified"}
		var target := start if anchor == null else Vector2i(int(anchor[0])-400,int(anchor[1])-600)+origin
		target += Vector2i(int(row.dx),int(row.dy))
		segments.append({"start":start,"end":target,"x_wave":int(row.x_wave),"x_low":int(row.x_low),"y_wave":int(row.y_wave)})
		start = target
	if loop and start != position:
		return {"ok":false,"status":"otr_non_returning_loop_unproved"}
	return {"ok":true,"segments":segments,"end":start,"duration":period*segments.size()}

static func sample(segment: Dictionary, phase: int, period: int) -> Vector2i:
	var start: Vector2i = segment.start
	var target: Vector2i = segment.end
	# The base and per-axis waves truncate separately in the retail clock.
	var base := Vector2i(int(float(start.x*period+(target.x-start.x)*phase)/period),
		int(float(start.y*period+(target.y-start.y)*phase)/period))
	var width: int = segment.x_wave
	var low: int = segment.x_low
	var traverse := 2*width*phase
	var x: int
	if traverse <= -low*period:
		x = -int(float(traverse)/period)
	elif traverse <= (width-low)*period:
		x = low+int(float(traverse+low*period)/period)
	else:
		x = width+low-int(float(traverse-(width-low)*period)/period)
	var height: int = segment.y_wave
	var y := int(float(2*height*phase)/period) if phase*2 <= period else height+int(float(height*(period-2*phase))/period)
	return base+Vector2i(x,y)
