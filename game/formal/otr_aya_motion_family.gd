extends RefCounted
## Decode and sample the retail R actor-motion language for verified Aya source sites.
## The caller still owns source record, page, actor identity and clock admission.
const NativeMotion := preload("res://formal/otr_native_motion.gd")
const STAGE_CENTER := Vector2i(400,600)
const ANCHOR_X := {"l":200,"c":400,"r":600}
const FIRST_CARD := 163
const LAST_CARD := 190
static var _hex := RegEx.create_from_string("^[0-9a-f]{64}$")
static var _word := RegEx.create_from_string("[<>+\\-][0-9]+|O[0-9]+|[ZR][0-9]+\\.[0-9]+|[\\[\\]_\\$]")
static var _scene := RegEx.create_from_string("^s03c_[0-9]{2}[a-z0-9]*\\.tob$")

static func decode(op: String, words: Array, site: Dictionary) -> Dictionary:
	if op not in ["op81","op82","op85","op86"] or not _admissible(op,site):
		return _hold("motion_site_unbound")
	if words.is_empty() or not _integer(words[0]) or int(words[0]) < 0 or int(words[0]) > 4:
		return _hold("motion_slot_unproved")
	var pin := {"supported":true,"op":op,"source_words":words.duplicate(true),
		"bank":0,"slot":int(words[0]),"kind":0}
	match op:
		"op81":
			return _animate(words,pin)
		"op82":
			return _instant(words,pin)
		"op85":
			if words.size()!=4 or words[1]!=null or words[2]!=null or not _integer(words[3]) or int(words[3])!=1:
				return _hold("motion_wait_words_unproved")
			pin["fast_allowed"]=true
		"op86":
			if words.size()!=3 or words.slice(1)!=[null,null]:
				return _hold("motion_cancel_words_unproved")
	return pin

static func _admissible(op: String,site: Dictionary) -> bool:
	var start: Variant=site.get("start")
	var end: Variant=site.get("end")
	var identifier: Variant=site.get("scene")
	var sha: Variant=site.get("sha256")
	var chapter: Variant=site.get("card")
	return site.get("source")=="OTR" and site.get("native")==op and identifier is String and _scene.search(identifier)!=null \
		and _integer(chapter) and int(chapter) >= FIRST_CARD and int(chapter) <= LAST_CARD \
		and _integer(start) and _integer(end) and start>=0 and start<end and sha is String and _hex.search(sha)!=null

static func _integer(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value) and value == floor(value))

static func _hold(why: String) -> Dictionary:
	return {"supported":false,"reason":why}

static func _animate(words: Array,pin: Dictionary) -> Dictionary:
	if words.size()!=6 or not words[1] is String or (words[2]!=null and (not _integer(words[2]) or int(words[2])<=0)) \
		or words[3]!=null or words[4]!=null or (words[5]!=null and (not _integer(words[5]) or int(words[5])!=1)):
		return _hold("motion_clock_words_unproved")
	var period:=500 if words[2]==null else int(words[2])
	var duration:=period
	var path: String=words[1]
	var loop: bool=words[5]==1
	if loop and path.to_ascii_buffer().size()>=48:
		return _hold("motion_loop_persistence_unproved")
	var rows: Array[Dictionary]=[]
	var order_events: Array[Dictionary]=[]
	var elapsed:=0
	var uses_schedule:=words[2]==null
	var displacement:=Vector2i.ZERO
	for word: String in path.strip_edges().split(" ",false):
		if word.is_valid_int() and not word.begins_with("+") and not word.begins_with("-"):
			duration=int(word)
			if duration<0 or duration>5000:
				return _hold("motion_embedded_duration_unproved")
			uses_schedule=true
			continue
		var order:=_order(word)
		if not order.is_empty():
			order_events.append({"at_ms":elapsed,"order":order})
			uses_schedule=true
			word=word.substr(1)
			if word.is_empty():
				continue
		var row:=_segment(word)
		if row.is_empty():
			return _hold("motion_word_unproved")
		if row.offstage or row.alpha!=null or row.zoom!=null or row.rotation!=null:
			uses_schedule=true
		if loop and row.anchor!=null:
			uses_schedule=true
		displacement+=Vector2i(row.dx,row.dy)
		row["duration_ms"]=maxi(1,duration)
		rows.append(row)
		elapsed+=row.duration_ms
	if path.strip_edges().is_empty() or (rows.is_empty() and order_events.is_empty()):
		return _hold("motion_endpoint_unproved")
	if loop and (rows.is_empty() or elapsed<=0 or not order_events.is_empty()):
		return _hold("motion_loop_clock_unproved")
	uses_schedule=uses_schedule or (loop and displacement!=Vector2i.ZERO)
	pin.merge({"path":path,"period_ms":period,"loop":loop,"retail_motion_segments":rows,
		"retail_motion_clock_v2":uses_schedule,"retail_order_events":order_events})
	return pin

static func _instant(words: Array,pin: Dictionary) -> Dictionary:
	if words.size()!=4 or not words[1] is String or not _integer(words[2]) or int(words[2]) not in [0,1] or words[3]!=null:
		return _hold("motion_instant_words_unproved")
	var path: String=words[1]
	var text:=path.strip_edges()
	var order:=""
	var place:=_unit()
	for word: String in text.split(" ",false):
		var directive:=_order(word)
		if not directive.is_empty():
			if not order.is_empty():
				return _hold("motion_instant_multiple_reorders_unproved")
			order=directive
			word=word.substr(1)
			if word.is_empty():
				continue
		if place!=_unit():
			return _hold("motion_instant_multiple_positions_unproved")
		place=_segment(word)
		if place.is_empty() or place.x_wave!=0 or place.y_wave!=0 or place.zoom!=null or place.rotation!=null:
			return _hold("motion_instant_word_unproved")
	if text.is_empty():
		return _hold("motion_instant_word_unproved")
	pin.merge({"bank":int(words[2]),"path":path,"retail_stage_anchor":place.anchor,
		"instant_dx":place.dx,"instant_dy":place.dy,"instant_opacity":place.alpha,
		"instant_reorder":order,"instant_offstage_left":place.offstage,
		"retail_motion_clock_v2":place.offstage or not order.is_empty()},true)
	return pin

static func _unit() -> Dictionary:
	return {"anchor":null,"offstage":false,"dx":0,"dy":0,"x_wave":0,"x_low":0,"y_wave":0,
		"alpha":null,"zoom":null,"rotation":null}

static func _order(word: String) -> String:
	if word.begins_with("B"):
		return "back"
	if word.begins_with("F"):
		return "front"
	return ""

static func _segment(text: String) -> Dictionary:
	if text.is_empty():
		return {}
	var result:=_unit()
	if text.begins_with("<>"):
		text=text.substr(2)
	if text.begins_with("<l"):
		text=text.substr(1)
	var position:=0
	if text.begins_with("!l"):
		result.offstage=true
		position=2
	else:
		var prefix:=text.substr(0,1)
		if ANCHOR_X.has(prefix):
			result.anchor=[ANCHOR_X[prefix],600]
			position=1
	var offset_seen: Dictionary={}
	for term: RegExMatch in _word.search_all(text,position):
		if term.get_start()!=position:
			return {}
		position=term.get_end()
		var atom:=term.get_string()
		match atom:
			"$":
				result.x_wave+=50
				result.x_low-=25
			"[":
				result.x_wave+=50
				result.x_low-=50
			"]":
				result.x_wave+=50
			"_":
				if result.y_wave!=0:
					return {}
				result.y_wave=50
			_:
				var sign:=atom.substr(0,1)
				if sign in ["O","Z","R"]:
					if not _transform_term(result,sign,atom.substr(1)):
						return {}
					continue
				var axis:="dx" if sign in ["<",">"] else "dy"
				var units:=int(atom.substr(1))
				if offset_seen.has(axis) or units>80:
					return {}
				offset_seen[axis]=true
				result[axis]=units*25*(-1 if sign in ["<","-"] else 1)
	return result if position==text.length() else {}

static func _transform_term(result: Dictionary,kind: String,word: String) -> bool:
	if kind=="O":
		var alpha:=int(word)
		if result.alpha!=null or alpha<0 or alpha>255:
			return false
		result.alpha=alpha
		return true
	var value:=float(word)
	var field:="zoom" if kind=="Z" else "rotation"
	if result[field]!=null or not is_finite(value) or value>4.0 or (kind=="Z" and value<=0.0):
		return false
	result[field]=value
	return true

## Build a plan after the caller has verified the current actor and page.
## position and origin are native pixel top-left coordinates. origin is the actor's
## untransformed position at the center stage anchor, and size is the source raster size.
static func compile(pin: Dictionary,position: Vector2i,origin: Vector2i,size: Vector2i,
		alpha: int,zoom: float=1.0,rotation: float=0.0) -> Dictionary:
	if pin.get("supported")!=true or pin.get("op")!="op81" or size.x<=0 or size.y<=0 or not (alpha>=0 and alpha<=255):
		return {"ok":false,"status":"aya_motion_schedule_unproved"}
	var current:={"position":position,"alpha":alpha,"zoom":zoom,"rotation":rotation}
	var initial:=current.duplicate()
	var entries: Array[Dictionary]=[]
	var elapsed:=0
	for row: Dictionary in pin.retail_motion_segments:
		var target:=_target(row,current,origin,size)
		entries.append({"start":current.position,"end":target.position,"from_state":current,"to_state":target,
			"x_wave":int(row.x_wave),"x_low":int(row.x_low),"y_wave":int(row.y_wave),
			"at_ms":elapsed,"duration_ms":int(row.duration_ms)})
		elapsed+=int(row.duration_ms)
		current=target
	return {"ok":true,"duration":elapsed,"entries":entries,"initial":initial,"terminal":current,
		"loop":pin.loop,"order_events":pin.retail_order_events.duplicate(true)}

static func _target(row: Dictionary,current: Dictionary,origin: Vector2i,size: Vector2i) -> Dictionary:
	var target:=current.duplicate()
	if row.offstage:
		target.position=Vector2i(-size.x,origin.y)
	elif row.anchor!=null:
		target.position=Vector2i(int(row.anchor[0]),int(row.anchor[1]))-STAGE_CENTER+origin
	target.position+=Vector2i(int(row.dx),int(row.dy))
	for key: String in ["alpha","zoom","rotation"]:
		if row[key]!=null:
			target[key]=row[key]
	return target

static func sample(plan: Dictionary,elapsed_ms: int,finishing: bool=false) -> Dictionary:
	if not plan.get("ok",false):
		return {}
	var time:=maxi(0,elapsed_ms)
	var cycle:=false
	var duration: int=plan.duration
	if finishing or (not plan.loop and time>=duration):
		return _sample_state(plan.terminal,false)
	if plan.loop and time>=duration:
		cycle=true
		time%=duration
	var start_snapshot: Dictionary=plan.terminal if cycle else plan.initial
	for segment: Dictionary in plan.entries:
		var at: int=segment.at_ms
		var segment_duration: int=segment.duration_ms
		if time>=at+segment_duration:
			start_snapshot=segment.to_state
			continue
		var phase:=time-at
		var fraction:=float(phase)/float(segment_duration)
		var local:=segment.merged({"start":start_snapshot.position},true)
		var target: Dictionary=segment.to_state
		var state:={"position":NativeMotion.sample(local,phase,segment_duration),
			"alpha":int(lerpf(start_snapshot.alpha,target.alpha,fraction)),
			"zoom":lerpf(start_snapshot.zoom,target.zoom,fraction),
			"rotation":lerpf(start_snapshot.rotation,target.rotation,fraction),"busy":true}
		state["rotation_tick"]=int(float(state.rotation)*512.0)
		return state
	return _sample_state(plan.terminal,false)

static func _sample_state(snapshot: Dictionary,busy: bool) -> Dictionary:
	return snapshot.merged({"rotation_tick":int(float(snapshot.rotation)*512.0),"busy":busy},true)
