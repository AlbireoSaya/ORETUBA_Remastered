extends RefCounted
## Source-bounded original OT sp_move plan and logical task clock.
## Companion only; not a presentation command and not activated by itself.
## Source: source-reference/research/sol-3135-ot-sp-move/REPORT-r01.md.
## Exact default 512-entry native table and swing turning kernel are not in kit.
## An unresolved intermediate sample must never be passed off as a verified frame.
const SCREEN := Vector2i(800,600)
const ENDPOINT_ONLY := "endpoint_only"
const LINEAR := "linear"
const APPROXIMATION_ID := "ot-motion-cosine-sine-preview/1"

static func _fail(reason: String) -> Dictionary:
	return {"ok": false, "reason": reason}

static func _number(text: String, at: int, allow_sign: bool = false) -> Dictionary:
	var i:=at
	if allow_sign and i < text.length() and text[i]=="-":
		i+=1
	var first:=i
	while i < text.length() and text[i].is_valid_int():
		i+=1
	if i == first:
		return {"present":false,"next":at,"value":0}
	return {"present":true,"next":i,"value":text.substr(at,i-at).to_int()}

static func compile_motion(text: String, default_ms: int) -> Dictionary:
	if default_ms < 0:
		return _fail("negative_default_ms")
	var records:Array=[]
	var duration:=default_ms
	var easing:Variant=null
	var fade:Variant=null
	var final_fade:Variant=null
	var layer:Variant=null
	var count:=0
	var has_swing:=false
	for word: String in text.strip_edges().split(" ",false):
		var i:=0
		var controls:Array=[]
		var moves:Array=[]
		var swings:Array=[]
		while i<word.length():
			var c:=word[i]
			i+=1
			if c.is_valid_int():
				var n:=_number(word,i-1)
				i=n.next
				duration=n.value
				controls.append({"op":"duration","value":duration})
			elif c=="a":
				var n:=_number(word,i,true)
				if not n.present:
					return _fail("missing_easing_exponent")
				i=n.next
				easing=n.value
				controls.append({"op":"easing","value":easing})
			elif c in ["i","o"]:
				fade=c
				final_fade=c
				controls.append({"op":"fade","value":c})
			elif c in ["f","b"]:
				layer=c
				controls.append({"op":"layer","value":c})
			elif c in ["c","l","r"]:
				moves.append({"op":c,"magnitude":1})
			elif c=="!":
				if i>=word.length() or not word[i] in ["c","l","r"]:
					return _fail("unbound_offscreen_direction")
				moves.append({"op":"!"+word[i],"magnitude":1})
				i+=1
			elif c in ["<",">","+","-","[","]","$","_","^","%"]:
				var n:=_number(word,i)
				if n.present:
					i=n.next
				var term:Dictionary={"op":c,"magnitude":int(n.value) if n.present else 1}
				if c in ["<",">","+","-"]:
					moves.append(term)
				else:
					swings.append(term)
					has_swing=true
			else:
				return _fail("unknown_motion_token:"+c)
		# Original parser emits instantaneous controls first, then one combined timed
		# movement/swing record for the same whitespace-delimited group.
		var timed:=not moves.is_empty() or not swings.is_empty()
		if timed:
			records.append({"controls":controls,"timed":true,"duration_ms":maxi(duration,1),
				"moves":moves,"swings":swings,"easing":easing,"fade":fade})
			count+=1
			fade=null
		elif not controls.is_empty():
			records.append({"controls":controls,"timed":false})
	if records.is_empty():
		return _fail("empty_motion_string")
	return {"ok":true,"source_text":text,"default_ms":default_ms,"synchronous":default_ms==0,"records":records,
		"timed_count":count,"uses_swing":has_swing,"last_fade":final_fade,"last_layer":layer}

static func _geometry_valid(geometry: Dictionary) -> bool:
	return geometry.get("origin",null) is Vector2i and geometry.get("size",null) is Vector2i and geometry.size.x>0 and geometry.size.y>0

static func target_position(from: Vector2i, moves: Array, geometry: Dictionary) -> Vector2i:
	var p:=from
	var o:Vector2i=geometry.origin
	var s:Vector2i=geometry.size
	var screen:Vector2i=geometry.get("screen",SCREEN)
	for term:Dictionary in moves:
		var n:int=term.magnitude
		match term.op:
			"c": p=o
			"l": p=o-Vector2i(int(screen.x/4),0)
			"r": p=o+Vector2i(int(screen.x/4),0)
			"!l":p=Vector2i(-s.x,o.y)
			"!r":p=Vector2i(screen.x,o.y)
			"!c":p=Vector2i(o.x,screen.y)
			"<":p.x-=n*25
			">":p.x+=n*25
			"+":p.y+=n*25
			"-":p.y-=n*25
	return p

static func endpoint(plan: Dictionary, initial: Dictionary, geometry: Dictionary, forced: bool=false) -> Dictionary:
	if not plan.get("ok",false) or not _geometry_valid(geometry):
		return _fail("invalid_plan_or_geometry")
	var p:Vector2i=initial.position
	var alpha:int=initial.alpha
	var layer:Variant=initial.get("layer",null)
	for record:Dictionary in plan.records:
		for cmd:Dictionary in record.controls:
			if cmd.op=="layer":
				layer=cmd.value
		if not record.timed:
			continue
		p=target_position(p,record.moves,geometry)
		if record.fade!=null:
			alpha=255 if record.fade=="i" else 0
	# Natural control-only i/o leaves alpha unchanged. Native H208 or immediate
	# source H217 final-alpha output consumes last fade even without a timed record.
	if forced and plan.last_fade!=null:
		alpha=255 if plan.last_fade=="i" else 0
	if forced and plan.last_layer!=null:
		layer=plan.last_layer
	return {"ok":true,"position":p,"alpha":alpha,"layer":layer}

static func _remapped(ms: int,t: int,easing:Variant) -> int:
	if easing==null or int(easing)==0:
		return t
	var p:=float(t)/float(ms)
	if easing>0:
		return int(float(ms)*pow(p,float(easing)))
	return int(float(ms)*(1.0-pow(1.0-p,float(-easing))))

static func sample_segment(record:Dictionary, from:Vector2i, initial_alpha:int, elapsed_ms:int,
	geometry:Dictionary, native_table:PackedInt32Array=PackedInt32Array(), approximate_preview:bool=false) -> Dictionary:
	if not record.timed or not _geometry_valid(geometry):
		return _fail("invalid_timed_record_or_geometry")
	var ms:int=record.duration_ms
	var to:=target_position(from,record.moves,geometry)
	var finish:=elapsed_ms>=ms-1
	var t:=clampi(elapsed_ms,0,ms)
	var a0:=initial_alpha
	var a1:=initial_alpha
	if record.fade=="i":
		a0=0;a1=255
	elif record.fade=="o":
		a0=255;a1=0
	if finish:
		return {"ok":true,"numeric_complete":true,"finished":true,"position":to,"alpha":a1,"fidelity":"source_exact_endpoint","approximation_reasons":[]}
	var t_remap:=_remapped(ms,t,record.easing)
	var alpha:=a0+int((a1-a0)*float(t_remap)/float(ms))
	var approximate_reasons:Array=[]
	if not record.swings.is_empty() and t>0 and not approximate_preview:
		return {"ok":true,"numeric_complete":false,"finished":false,"position":from,
			"alpha":alpha,"reason":"native swing turning kernel not present in supplement"}
	var delta:=to-from
	var p:=from
	if t!=0 and delta!=Vector2i.ZERO:
		if record.easing==null:
			if native_table.size()!=512:
				if not approximate_preview:
					return {"ok":true,"numeric_complete":false,"finished":false,"position":from,
						"alpha":alpha,"reason":"native 512-entry default position table absent"}
				# Approximation only: smooth symmetric cosine ease. The original
				# table is absent; do not claim its 512 quantized values match.
				var weight:float=0.5-0.5*cos(PI*float(t)/float(ms))
				p+=Vector2i(int(float(delta.x)*weight),int(float(delta.y)*weight))
				approximate_reasons.append("native_default_position_table_approximated")
			else:
				var ix:= (256-int(t*256/ms)) & 511
				var coeff:=65536+native_table[ix]
				# Original signed right shift; not float interpolation.
				p+=Vector2i((delta.x*coeff)>>17,(delta.y*coeff)>>17)
		else:
			p+=Vector2i(int(float(delta.x*t_remap)/float(ms)),int(float(delta.y*t_remap)/float(ms)))
	if not record.swings.is_empty() and t>0:
		# Source-proven sign, axis, multiplier, single peak 50 px and double
		# lobes +/-25 px. Native turning threshold shape is unavailable:
		# smooth half/full sine lobes, return exactly to net movement endpoint.
		var phase:float=float(t_remap)/float(ms)
		var single:float=50.0*sin(PI*phase)
		var double:float=25.0*sin(TAU*phase)
		var wave:=Vector2.ZERO
		for term:Dictionary in record.swings:
			var n:int=term.magnitude
			match term.op:
				"[":wave.x-=single*n
				"]":wave.x+=single*n
				"$":wave.x-=double*n
				"_":wave.y+=single*n
				"^":wave.y-=single*n
				"%":wave.y-=double*n
		p+=Vector2i(int(round(wave.x)),int(round(wave.y)))
		approximate_reasons.append("native_swing_turning_kernel_approximated")
	return {"ok":true,"numeric_complete":true,"finished":false,"position":p,"alpha":alpha,
		"fidelity":"source_exact" if approximate_reasons.is_empty() else "approximate_preview",
		"approximation_id":APPROXIMATION_ID if not approximate_reasons.is_empty() else "",
		"approximation_reasons":approximate_reasons}

## Logical deterministic task, one timed record maximum completion per update.
## Initial tick starts first record at provided clock. Large elapsed values
## never consume multiple timed records. Boundary tests distinguish finish and retire.
