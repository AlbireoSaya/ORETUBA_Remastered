extends RefCounted
## Bounded original OT transition owner. This component does not guess input
## mapping, global state, task clocks, or stage images. The caller supplies
## fresh native flags/input receipts and executes emitted page-exchange events.
## Logical exchange happens when source wrapper submits; physical exchange
## when its final frame completes, except reviewed strips flag nonzero.

var active: Dictionary = {}
var serial := 0
var logical_swaps := 0
var physical_swaps := 0
var wait_state := ""

static func _whole(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value) and value == floor(value))

static func resolve_recipe(helper: int, stack: Array) -> Dictionary:
	if helper == 108908 and stack.size() == 3:
		if not (_whole(stack[0]) and _whole(stack[1]) and _whole(stack[2])):
			return {"ok":false,"reason":"non_literal_source_args"}
		var width := int(stack[0])
		var rule := int(stack[1])
		var dur := int(stack[2])
		if width < 0 or dur < 0 or width > 65535:
			return {"ok":false,"reason":"unproved_source_args"}
		if rule == 4294967295 or rule == -1:
			return {"ok":true,"kind":"cross","duration_ms":1000 if dur == 0 else dur,"swap_at":"end","source_helper":helper,"raw_stack":stack}
		if rule < 0 or rule > 999:
			return {"ok":false,"reason":"mask_selection_unproved"}
		if dur == 0:
			# Shared cross zero→1000 is explicitly reviewed; two zero-duration
			# mask source sites remain pending until common width/clock branch
			# proof includes the zero named-rule case.
			return {"ok":false,"reason":"named_rule_duration_zero_unproved"}
		return {"ok":true,"kind":"rule","rule_number":rule,"rule_asset_key":"OT:SYS.LPK/rule%03d.elg"%rule,
			"extent":32 if width==0 else width,"duration_ms":dur,"swap_at":"end","source_helper":helper,"raw_stack":stack}
	if helper in [106396,106844] and stack.size()==1 and _whole(stack[0]) and stack[0]>=0:
		return {"ok":true,"kind":"cross","duration_ms":1000 if stack[0]==0 else stack[0],
			"solid_color":0 if helper==106396 else 16777215,"prepare_and_clear":true,"swap_at":"end","source_helper":helper,"raw_stack":stack}
	if helper==110124 and stack.size()==3 and _whole(stack[0]) and stack[1]==86 and _whole(stack[2]) and stack[2]>0:
		return {"ok":true,"kind":"strips86","from_center":stack[0]!=0,"duration_ms":stack[2],"swap_at":"start" if stack[0]!=0 else "end",
			"source_helper":helper,"raw_stack":stack,"timing_grade":"bounded_quarter_and_endpoints; tick mapping candidate"}
	if helper in [109848,109552] and stack.size()==(5 if helper==109848 else 6):
		if stack[0]!=0 or stack[2]!=86 or not _whole(stack[1]) or not _whole(stack[3]) or stack[3]<=0:
			return {"ok":false,"reason":"unproved_named_or_numbered_strip_flags"}
		var preparation: Dictionary
		if helper==109848:
			if not stack[4] is Dictionary or not stack[4].has("literal"):
				return {"ok":false,"reason":"strip_named_asset_unbound"}
			preparation={"kind":"named","path":stack[4]["literal"]}
		else:
			if not _whole(stack[4]) or not _whole(stack[5]):
				return {"ok":false,"reason":"strip_numbered_asset_unbound"}
			preparation={"kind":"numbered","variant":int(stack[4]),"number":int(stack[5])}
		return {"ok":true,"kind":"strips86","from_center":stack[1]!=0,"duration_ms":int(stack[3]),"swap_at":"start" if stack[1]!=0 else "end",
			"source_helper":helper,"raw_stack":stack,"prepare":preparation,"timing_grade":"bounded_quarter_and_endpoints; tick mapping candidate"}
	if helper==110240 and stack.size()==3 and stack[0]==2 and stack[1] in [0,2] and _whole(stack[2]) and stack[2]>0:
		return {"ok":true,"kind":"scroll","direction":stack[1],"duration_ms":stack[2],"swap_at":"end","source_helper":helper,"raw_stack":stack,
			"timing_grade":"bounded_half_and_endpoints; column mapping candidate"}
	if helper==105816 and stack in [[0,1],[1,1]]:
		return {"ok":true,"kind":"wait","wait_behavior_word":stack[0],"yield_flag":stack[1],"source_helper":helper,"raw_stack":stack}
	return {"ok":false,"reason":"source_wrapper_not_proven"}

static func permits_modifier(input: Dictionary) -> bool:
	# H564 uses selected App Ctrl versus Shift mode, both left and right.
	var mode: String = input.get("modifier_mode","")
	if mode=="ctrl":
		return input.get("left_ctrl",false) or input.get("right_ctrl",false)
	if mode=="shift":
		return input.get("left_shift",false) or input.get("right_shift",false)
	return false

func submit(recipe: Dictionary, gates: Dictionary, input: Dictionary) -> Dictionary:
	if not recipe.get("ok",false) or recipe.get("kind","")=="wait":
		return {"status":"blocked","events":[]}
	if not gates.has("g905"):
		return {"status":"blocked_unbound_input_or_flags","events":[]}
	if int(gates.g905)!=0:
		return {"status":"restore_early_return","events":[]}
	if not gates.has("g914") or not gates.has("g915") or input.get("modifier_mode","") not in ["ctrl","shift"]:
		return {"status":"blocked_unbound_input_or_flags","events":[]}
	var immediate_requested := int(gates.g914)!=0 or int(gates.g915)!=0 or permits_modifier(input)
	if recipe.get("kind")=="strips86" and immediate_requested:
		return {"status":"blocked_strips_immediate_unproved","events":[]}
	var events: Array = []
	if not active.is_empty():
		events.append_array(_finish("replacement_H252"))
	var recipe_copy:=recipe.duplicate(true)
	serial+=1
	if immediate_requested:
		# H250 immediate ordinary swap. No active H251 task remains.
		logical_swaps+=1
		physical_swaps+=1
		events.append({"event":"logical_swap","owner":serial})
		events.append({"event":"physical_swap","owner":serial,"reason":"immediate_H250"})
		return {"status":"immediate","events":events}
	logical_swaps+=1
	events.append({"event":"logical_swap","owner":serial})
	active={"owner":serial,"recipe":recipe_copy,"first_draw_ms":null,"physical_committed":false,"final_frame_ready":false}
	if recipe_copy.get("swap_at","end")=="start":
		physical_swaps+=1
		active.physical_committed=true
		events.append({"event":"physical_swap","owner":serial,"reason":"start_H250"})
	events.append({"event":"register_H251","owner":serial})
	return {"status":"submitted","events":events}

func draw_sample(now_ms: int) -> Dictionary:
	if active.is_empty():
		return {"status":"idle"}
	if active.first_draw_ms==null:
		active.first_draw_ms=now_ms
	var elapsed:=maxi(0,now_ms-int(active.first_draw_ms))
	var duration:=int(active.recipe.duration_ms)
	var progress:=255 if elapsed>=duration else clampi(floori(float(elapsed)*255.0/float(duration)),0,254)
	active.final_frame_ready=elapsed>=duration
	return {"status":"frame","owner":active.owner,"recipe":active.recipe,"elapsed_ms":elapsed,
		"duration_ms":duration,"progress":progress,
		"tick_candidate":clampi(floori(float(elapsed)*256.0/float(duration)),0,256),
		"final_frame_ready":active.final_frame_ready}

func after_draw(owner: int) -> Array:
	if active.is_empty() or owner!=int(active.owner) or not active.final_frame_ready:
		return []
	return _finish("natural_end")

func finish_active(reason: String) -> Array:
	# explicit native owner-end action (H252), not an arbitrary user cancel
	# or keyboard from a different source. The caller verifies source site.
	if reason not in ["replacement_H252","normal_dialogue_return","accepted_wait_modifier","accepted_eyecatch_input"]:
		return []
	return _finish(reason)

func _finish(reason: String) -> Array:
	if active.is_empty():
		return []
	var owner:=int(active.owner)
	var events: Array = []
	if not active.physical_committed:
		physical_swaps+=1
		events.append({"event":"physical_swap","owner":owner,"reason":reason})
	events.append({"event":"release_H251","owner":owner,"reason":reason})
	active={}
	return events

func dialogue_return(normal: bool) -> Array:
	# OT3136 normal return via +26772/+105384 ends own transition.
	# Nonzero return preserves owner; parent decides later.
	return finish_active("normal_dialogue_return") if normal else []

func begin_wait(recipe: Dictionary,g905: int) -> Dictionary:
	if not recipe.get("ok",false) or recipe.get("kind","")!="wait":
		return {"status":"blocked"}
	if g905!=0:
		return {"status":"restore_early_return"}
	wait_state="initial_yield"
	return {"status":"yield","reason":"105928_initial"}

func poll_wait(recipe: Dictionary,input: Dictionary) -> Dictionary:
	if wait_state=="post_end_yield":
		wait_state=""
		return {"status":"complete","events":[]}
	if wait_state not in ["initial_yield","active_yield"]:
		return {"status":"blocked_not_waiting","events":[]}
	if active.is_empty():
		wait_state=""
		return {"status":"complete","events":[]}
	if input.get("modifier_mode","") not in ["ctrl","shift"]:
		return {"status":"blocked_unbound_modifier_mode","events":[]}
	var accepted:=permits_modifier(input)
	var behavior:=int(recipe.get("wait_behavior_word",-1))
	var eye_input: bool = behavior==1 and (bool(input.get("confirm_pressed_edge",false)) or
		(bool(input.get("left_mouse_pressed_edge",false)) and bool(input.get("mouse_coordinates_valid",false))))
	if accepted or eye_input:
		var events:=finish_active("accepted_wait_modifier" if accepted else "accepted_eyecatch_input")
		wait_state="post_end_yield"
		return {"status":"yield","reason":"106248_after_H252","events":events}
	wait_state="active_yield"
	return {"status":"yield","reason":"105992_H253_active","events":[]}

func snapshot(now_ms: int) -> Dictionary:
	var saved := active.duplicate(true)
	if not saved.is_empty() and saved.first_draw_ms != null:
		saved["elapsed_ms"] = maxi(0, now_ms-int(saved.first_draw_ms))
		saved.erase("first_draw_ms")
	return {"active":saved,"serial":serial,"logical_swaps":logical_swaps,"physical_swaps":physical_swaps,"wait_state":wait_state}

func restore(data: Dictionary, now_ms: int) -> void:
	active=data.get("active",{}).duplicate(true)
	if active.has("elapsed_ms"):
		active["first_draw_ms"] = now_ms-int(active.elapsed_ms)
		active.erase("elapsed_ms")
	serial=int(data.get("serial",0))
	logical_swaps=int(data.get("logical_swaps",0))
	physical_swaps=int(data.get("physical_swaps",0))
	wait_state=data.get("wait_state","")
