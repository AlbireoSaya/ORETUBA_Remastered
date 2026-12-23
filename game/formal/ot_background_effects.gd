extends RefCounted
## OT background effect companion. Pure source-runtime state and bounded raster operations.
## No stage, transition, portrait, or input singleton is mutated. The caller owns draw contexts.
## Native sample phases without independent source evidence deliberately remain UNVERIFIED.

const SOURCE_CANVAS := Vector2i(800,600)
const CAMERA_SCOPE_WORLD := 1
const CAMERA_SCOPE_BACKGROUND := 2
const RECIPE_SCHEMA := "wingless-ot-effects-state/1"

var _clock_ms: int = 0
var _manager_generation: int = 0
var _next_handle: int = 1
var _tasks: Dictionary = {}
var _g820: Array[int] = [0,0] # logical source slots; handles move at script exchange
var _g836: int = 0 # independent camera/effect handle, never synonymous with G820
var _g781: int = 0
var _physical_contexts: Array[String] = ["front","spare"]
var _contexts: Dictionary = {"front":{"origin":[0,0],"base_color":0},"spare":{"origin":[0,0],"base_color":0}}

static func _receipt(ok: bool, status: String, extra: Dictionary = {}) -> Dictionary:
	return {"ok":ok,"status":status}.merged(extra,true)

static func signed_word(value: int) -> int:
	var word := value & 0xffffffff
	return word-0x100000000 if word>=0x80000000 else word

## H346 audited source color table uses rounded multiplication, not float gamma or truncation.
static func brightness_channel(channel: int, level: int) -> int:
	return clampi((clampi(channel,0,255)*clampi(level,0,255)+127)/255,0,255)

static func source_raster_effect(image: Image, op: String, args: Dictionary = {}) -> Dictionary:
	if image==null or image.is_empty():return _receipt(false,"source_raster_missing")
	var out: Image=image.duplicate() as Image
	out.convert(Image.FORMAT_RGBA8)
	var width:=out.get_width()
	var height:=out.get_height()
	var rgba:=out.get_data()
	var src:=rgba.duplicate()
	match op:
		"brightness":
			var level:=int(args.get("level",-1))
			# Only independently audited level 150 is promoted; caller may explicitly choose
			# generic rounded arithmetic for candidate experiments, not source equivalence.
			if level!=150 and not bool(args.get("candidate",false)):
				return _receipt(false,"brightness_level_not_source_audited")
			if level<0 or level>255:return _receipt(false,"brightness_invalid")
			for px in range(0,rgba.size(),4):
				for c in range(3):rgba[px+c]=brightness_channel(src[px+c],level)
		"negative":
			# Source H375 [image,0,65535]; do not invert alpha.
			if args.get("source_parameters",[0,65535])!=[0,65535]:
				return _receipt(false,"negative_unknown_parameters")
			for px in range(0,rgba.size(),4):
				for c in range(3):rgba[px+c]=255-src[px+c]
		"mirror":
			var horizontal:=bool(args.get("horizontal",false))
			var vertical:=bool(args.get("vertical",false))
			if not horizontal and not vertical:return _receipt(false,"mirror_no_axis")
			for y in range(height):
				for x in range(width):
					var xx:=width-1-x if horizontal else x
					var yy:=height-1-y if vertical else y
					var dst:=(y*width+x)*4
					var from:=(yy*width+xx)*4
					for c in range(4):rgba[dst+c]=src[from+c]
		"letterbox":
			# OT3160 verified x=0..799, y=0..74 and y=525..599; x=800 stays unchanged on wide BG63.
			# Do not use this for an arbitrary HD raster or altered crop. It needs native source coordinates.
			if height!=600 or width<800 or not bool(args.get("native_raster",false)):
				return _receipt(false,"letterbox_requires_native_600_height")
			for y in range(600):
				if y>=75 and y<525:continue
				for x in range(800):
					var at:=(y*width+x)*4
					rgba[at]=0
					rgba[at+1]=0
					rgba[at+2]=0
					# Source native opaque backgrounds are assumed; preserve existing alpha channel.
		_:
			return _receipt(false,"raster_effect_unbound",{"operation":op})
	var result:=Image.create_from_data(width,height,false,Image.FORMAT_RGBA8,rgba)
	return _receipt(true,"applied_bounded_raster_rule",{"image":result,"pixel_contract":"source raster; HD scaling not asserted"})

## Raw +119996: low word &7 selects tone; bits 8/16/32 gate H318 bars,
## H391 horizontal flip, H390 vertical flip. High word feeds H389 blur. This is the
## observed original branch order, not the old guessed "effect" enum.
static func decode_processing_word(word: int) -> Dictionary:
	if word<0 or word>0xffffffff:return _receipt(false,"processing_word_invalid")
	var low:=word&0xffff
	var tone:=low&7
	var high:=(word>>16)&0xffff
	var operations:Array=[]
	var blockers:Array=[]
	match tone:
		0:pass
		1:operations.append({"op":"grayscale","native":"H373"});blockers.append("grayscale_native_pixel_formula_unverified")
		2:operations.append({"op":"warm","native":"H373+H374"});blockers.append("warm_native_pixel_formula_unverified")
		3:operations.append({"op":"negative","native":"H375","source_parameters":[0,65535]})
		4:operations.append({"op":"brightness","native":"H346","level":150})
		_:blockers.append("unknown_tone_word")
	if high!=0:
		operations.append({"op":"blur","native":"H389","level":high})
		blockers.append("blur_kernel_and_repeat_G761_state_unverified")
	if (low&8)!=0:operations.append({"op":"letterbox","native":"H318","native_raster":true})
	if (low&16)!=0:operations.append({"op":"mirror","native":"H391","horizontal":true,"vertical":false})
	if (low&32)!=0:operations.append({"op":"mirror","native":"H390","horizontal":false,"vertical":true})
	if (low&0xffc0)!=0:blockers.append("other_low_word_bits_unverified")
	return _receipt(true,"source_parameter_decoded",{"processing_word":word,"low":low,"high":high,
		"operations":operations,"blockers":blockers,"bounded_raster_supported":blockers.is_empty()})

## Only use after a verified fresh original image bind with G761 reset. A repeated request
## must evaluate the original prior processing state, not destructively compound this pipeline.
static func process_newly_bound_raster(image: Image, word: int, fresh_bind: bool) -> Dictionary:
	if not fresh_bind:return _receipt(false,"previous_G761_and_bound_image_state_unverified")
	var recipe:=decode_processing_word(word)
	if not recipe.ok or not recipe.bounded_raster_supported:
		return _receipt(false,"processing_kernel_unbound",{"recipe":recipe})
	if image==null or image.is_empty():return _receipt(false,"source_raster_missing")
	var output:Image=image.duplicate() as Image
	for op:Dictionary in recipe.operations:
		var next:=source_raster_effect(output,str(op.op),op)
		if not next.ok:return next
		output=next.image
	return _receipt(true,"fresh_bound_source_raster_processed",{"image":output,"recipe":recipe,
		"pixel_contract":"source raster, no original video or HD sampling equivalence claim"})

## H415 changes DrawContext sample origin rather than the original bound image.
static func crop_pan(image: Image, origin: Vector2i, view: Vector2i = SOURCE_CANVAS) -> Dictionary:
	if image==null or image.is_empty() or view.x<=0 or view.y<=0:
		return _receipt(false,"pan_image_invalid")
	if origin.x<0 or origin.y<0 or origin.x+view.x>image.get_width() or origin.y+view.y>image.get_height():
		return _receipt(false,"pan_outside_audited_inbounds_region")
	return _receipt(true,"exact_inbounds_crop",{"image":image.get_region(Rect2i(origin,view)),"origin":[origin.x,origin.y]})

## Raw +60772 stack top-first: [group, y, x]. 3160 independent H415 witness.
static func normalize_absolute_pan(stack: Array) -> Dictionary:
	if stack.size()!=3 or int(stack[0]) not in [0,1]:
		return _receipt(false,"absolute_pan_stack_unbound")
	return _receipt(true,"exact_source_parameters",{"group":int(stack[0]),"origin":[signed_word(int(stack[2])),signed_word(int(stack[1]))],"requires_prior_task_stop":true})

## H414 mode 2 changes the stored base color only, not opaque bound image.
func set_base_color(group: int, packed_color: int, restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return")
	if group not in [0,1] or packed_color<0 or packed_color>0xffffff:return _receipt(false,"base_color_invalid")
	stop_background_slot(group,false)
	_contexts[_physical_contexts[group]]["base_color"]=packed_color
	return _receipt(true,"base_color_changed",{"opaque_bitmap_unchanged":true})

func set_pan(group: int, origin: Vector2i, restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return")
	if group not in [0,1]:return _receipt(false,"pan_group_invalid")
	stop_background_slot(group,false)
	_contexts[_physical_contexts[group]]["origin"]=[origin.x,origin.y]
	return _receipt(true,"source_origin_changed",{"bound_image_unchanged":true})

## A source filter modifies only the selected bound context. Host must apply a copy-on-write
## raster result from source_raster_effect; shared other context retains its original pixels.
func set_filter(group: int, op: String, recipe: Dictionary, restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return")
	if group not in [0,1] or op not in ["brightness","negative","mirror","letterbox"]:
		return _receipt(false,"filter_unbound")
	if not recipe.get("source_rule_audited",false):return _receipt(false,"filter_source_lowering_unverified")
	if op=="brightness" and recipe.get("level")!=150:return _receipt(false,"filter_brightness_level_unbound")
	var stop:=stop_background_slot(group,false)
	_contexts[_physical_contexts[group]]["filter"]={"op":op,"recipe":recipe.duplicate(true)}
	return _receipt(true,"selected_context_filter_registered",{"cancelled_background_task":stop,"requires_copy_on_write":true})

## Bounded vertical direction endpoint: OT3142 witnessed d→u. Other pan strings remain IR.
static func vertical_pan_endpoint(symbol: String, native_size: Vector2i, current: Vector2i, view: Vector2i=SOURCE_CANVAS) -> Dictionary:
	if symbol not in ["u","d"] or native_size.x<view.x or native_size.y<view.y or current.x<0 or current.x+view.x>native_size.x:
		return _receipt(false,"pan_symbol_or_geometry_unbound")
	var y:=0 if symbol=="u" else native_size.y-view.y
	return _receipt(true,"bounded_vertical_endpoint",{"origin":[current.x,y],"source_image_unchanged":true})

## Source +73376 raw scalar shape. Distinct actual span/rise/period variants allowed.
## This normalizes exact source parameters; it does not certify a shader/kernel or H9 configuration.
static func normalize_haze(stack: Array) -> Dictionary:
	if stack.size()!=9:return _receipt(false,"haze_stack_unbound")
	if int(stack[8]) not in [0,1] or stack[0]!=0 or stack[3]!=0 or stack[6]!=0 or stack[7]!=1:
		return _receipt(false,"haze_variant_unbound")
	var shapes: Array = [[0,1000,1000,0,3000,400,0,1,1],[0,1000,1000,0,3000,300,0,1,0],
		[0,1000,0,0,3000,300,0,1,1],[0,1000,1000,0,3000,300,0,1,1],[0,1000,1000,0,2000,400,0,1,1]]
	var matched:=false
	for shape in shapes:
		var same:=true
		for i in range(9):
			if int(stack[i])!=int(shape[i]):same=false
		if same:matched=true;break
	if not matched:return _receipt(false,"haze_variant_unbound")
	return _receipt(true,"exact_wrapper_parameters_native_kernel_unverified",{
		"recipe":{"group":int(stack[8]),"span":int(stack[5]),"period_ms":int(stack[4]),
			"hold_ms":int(stack[3]),"rise_ms":int(stack[2]),"fall_ms":int(stack[1]),"fill_edge":int(stack[0]),
			"wave_template":[1,0,10],"wave_template_witness":"OT s01_01a @724, wrapper +73376; other scalar variants not native pixel replayed","source_effect_option":[0,6]},
			"source_stack":stack.duplicate(true),"render_verified":false})

## +72460 noise source uses NOISE.ELG on its own overlay. Original randomness, blend and visibility
## field assignment are not inferred from old static approximations.
static func normalize_noise(stack: Array) -> Dictionary:
	if stack.size()!=4 or stack[0]!=1 or stack[1]!=1 or stack[2]!=0 or int(stack[3]) not in [8,16,32,64,96,128]:
		return _receipt(false,"noise_stack_unbound")
	return _receipt(true,"exact_source_texture_and_amount_native_random_phase_unverified",
		{"source_stack":stack.duplicate(),"texture_key":"OT:SYS.LPK/noise.elg","amount":int(stack[3]),
		"source_effect_option":[0,6],"render_verified":false,
		"logical_slot":1,"requires_explicit_context_and_visibility_binding":true})

## Exact source pixels at a supplied texture-sampling position. A recording/harness must provide
## this origin; no arbitrary PRNG seed or alpha model is presented as native.
static func noise_texture_sample(texture: Image, sample_origin: Vector2i, view: Vector2i, amount: int) -> Dictionary:
	if amount not in [8,16,32,64,96,128]:return _receipt(false,"noise_amount_unbound")
	var sample:=crop_pan(texture,sample_origin,view)
	if not sample.ok:return sample
	return _receipt(true,"sampled_original_noise_texture_not_composited",
		{"image":sample.image,"origin":sample.origin,"amount_word":amount,"original_blend_unverified":true})

## Explicit preview only: additive grain matches a design-oriented shader, NOT the original
## unknown H214 noise blend/random clock. Keep it out of exact candidate activation.
static func preview_noise_blend(background: Image, sampled: Image, amount: int) -> Dictionary:
	if background==null or sampled==null or background.get_size()!=sampled.get_size() or amount<0 or amount>255:
		return _receipt(false,"preview_noise_input_invalid")
	var a:Image=background.duplicate() as Image
	var b:Image=sampled.duplicate() as Image
	a.convert(Image.FORMAT_RGBA8);b.convert(Image.FORMAT_RGBA8)
	var aa:=a.get_data();var bb:=b.get_data()
	for px in range(0,aa.size(),4):
		for c in range(3):aa[px+c]=clampi(roundi(float(aa[px+c])+(float(bb[px+c])-127.5)*float(amount)/255.0),0,255)
	return _receipt(true,"preview_only_native_blend_unverified",{"image":Image.create_from_data(a.get_width(),a.get_height(),false,Image.FORMAT_RGBA8,aa),"render_verified":false})

## OT3142 source +112284 wrapper: duration word 0 defaults to 500ms; raw last mode word 1 means
## ordinary world, 0 maps to native mode2 background only, linked/text remains fixed.
static func normalize_shake(stack: Array) -> Dictionary:
	if stack.size()!=6 or int(stack[0]) not in [0,1]:return _receipt(false,"shake_stack_unbound")
	var duration:=signed_word(int(stack[5]))
	if duration==0:duration=500
	if duration<0:return _receipt(false,"shake_duration_invalid")
	var mode:=CAMERA_SCOPE_WORLD if stack[0]==1 else CAMERA_SCOPE_BACKGROUND
	return _receipt(true,"exact_duration_scope_native_sampling_unverified",{
		"recipe":{"mode":mode,"duration_ms":duration,"amplitude_x":signed_word(int(stack[4])),
			"amplitude_y":signed_word(int(stack[3])),"fill_word":int(stack[2]),"remaining_ratio":stack[1],
			"duration_word":stack[5]}, "source_stack":stack.duplicate(true),"render_verified":false})

static func shake_transform(mode: int, sampled_offset: Vector2i) -> Dictionary:
	if mode not in [CAMERA_SCOPE_WORLD,CAMERA_SCOPE_BACKGROUND]:
		return _receipt(false,"shake_scope_unbound")
	var person:=sampled_offset if mode==CAMERA_SCOPE_WORLD else Vector2i.ZERO
	return _receipt(true,"scope_applied_to_given_sample",{"background_delta":[sampled_offset.x,sampled_offset.y],
		"ordinary_portrait_delta":[person.x,person.y],"linked_delta":[0,0]})

## Native time series is not present in the supplied source receipt. An exact caller must feed
## sampled offsets; never treat this optional design-preview approximation as native.
static func preview_shake_offset(recipe: Dictionary, elapsed_ms: int) -> Vector2i:
	if elapsed_ms<0 or elapsed_ms>=int(recipe.get("duration_ms",0)):return Vector2i.ZERO
	var p:=float(elapsed_ms)/float(recipe.duration_ms)
	return Vector2i(roundi(sin(p*10.0*TAU)*float(recipe.amplitude_x)*(1.0-p)),
		roundi(sin(p*13.0*TAU)*float(recipe.amplitude_y)*(1.0-p)))

## H251 flash parameter split is exact, the display cadence and input completion are separate.
static func flash_clock(duration_word: int) -> Dictionary:
	if duration_word<0:return _receipt(false,"flash_duration_invalid")
	var units:=floori(float(duration_word)/6.0)
	return _receipt(true,"exact_nominal_split",{"enter_ms":units*4,"leave_ms":units*2,"render_verified":false})

func _register(kind: String, context: String, recipe: Dictionary, duration: int, keep_final: bool=false, finish_policy: String="restore_source") -> int:
	var id:=_next_handle
	_next_handle+=1
	_tasks[id]={"handle":id,"kind":kind,"context":context,"recipe":recipe.duplicate(true),"start_ms":_clock_ms,"duration_ms":duration,
		"elapsed_ms":0,"status":"active","remove_after_generation":-1,"keep_final":keep_final,"finish_policy":finish_policy}
	return id

## Ownership slot and context are separate: two tasks may draw the same context, one H208 cannot erase the other.
func register_background(slot: int, context: String, kind: String, recipe: Dictionary, duration: int=-1,
		keep_final: bool=false, finish_policy: String="restore_source", restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return")
	if slot not in [0,1] or not _contexts.has(context) or kind not in ["noise","haze","pan","zoom","camera","transform","overlay"]:
		return _receipt(false,"background_task_unbound")
	if duration < -1 or finish_policy not in ["restore_source","terminal_origin","direct_source_writes","preserve_derived"]:
		return _receipt(false,"background_task_policy_unbound")
	stop_background_slot(slot,false)
	var id:=_register(kind,context,recipe,duration,keep_final,finish_policy)
	_g820[slot]=id
	return _receipt(true,"background_task_registered",{"handle":id,"context":context,"slot":slot})

## +114060 independent H214 shake creates G836 (not +112284 main H251).
## Source wrapper writes returned handle at +115236; conditional G781=2 at +115288.
## For unreviewed duration_word==0 and G781 branch caller must supply exact effective duration/state.
func register_independent_camera(recipe: Dictionary, effective_duration_ms: int, g781_after: int, restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return")
	if int(recipe.get("source_callee",-1))!=114060 or effective_duration_ms==0 or effective_duration_ms < -1:
		return _receipt(false,"independent_camera_recipe_unbound")
	if g781_after < 0:return _receipt(false,"independent_camera_state_unbound")
	cancel_camera(false)
	_g836=_register("camera","independent",recipe,effective_duration_ms)
	_g781=g781_after
	return _receipt(true,"camera_registered",{"handle":_g836,"render_status":"await_native_samples_or_explicit_preview"})

## Raw +114060 top-first nine operands. Keep ambiguous mode words separate; never reuse main H251.
static func normalize_independent_camera(stack: Array) -> Dictionary:
	if stack.size()!=9:return _receipt(false,"independent_camera_stack_unbound")
	return _receipt(true,"exact_wrapper_shape_native_sampling_unverified",{"source_callee":114060,
		"source_stack":stack.duplicate(),"duration_word":stack[8],
		"raw_middle_operands":stack.slice(1,8),
		"source_effect_option":[0,6],
		"owner":"G836","requires_source_effective_duration_and_G781":true,"render_verified":false})

func _h208(id: int) -> Dictionary:
	if id==0 or not _tasks.has(id):return _receipt(true,"empty_or_retired")
	var t:Dictionary=_tasks[id]
	if t.get("status") in ["cancelled","finished"]:
		return _receipt(true,"already_stopped")
	var policy:String=t.get("finish_policy","restore_source")
	t["status"]="cancelled"
	t["remove_after_generation"]=_manager_generation+1 # H208 clears slot/surface now, task manager removes next update.
	var effect:={"handle":id,"context":t["context"],"kind":t["kind"],"render_action":"restore_bound_source"}
	match policy:
		"terminal_origin":
			effect["render_action"]="commit_terminal_origin"
			if _contexts.has(t.context) and t.recipe.has("terminal_origin"):
				_contexts[t.context]["origin"]=t.recipe.terminal_origin.duplicate()
		"direct_source_writes":effect["render_action"]="preserve_already_written_source_pixels"
		"preserve_derived":effect["render_action"]="restore_bound_source"
	_tasks[id]=t
	return _receipt(true,"cancelled_slot_surface_now",effect)

func stop_background_slot(slot: int, restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return")
	if slot not in [0,1]:return _receipt(false,"background_slot_invalid")
	var id:=_g820[slot]
	var r:=_h208(id)
	_g820[slot]=0
	return r

## +115648 clears G781 and the independent G836 slot; no other task slots are cancelled.
func cancel_camera(restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return")
	_g781=0
	var r:=_h208(_g836)
	_g836=0
	return r

## +71768 H215 vs H208: caller supplies actual original G781 state; don't collapse property into stop.
func release_background_slot(slot: int, property_word: int, source_g781: int, restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return")
	if slot not in [0,1]:return _receipt(false,"background_slot_invalid")
	_g781=0
	if _g820[slot]==0:return _receipt(true,"empty_slot")
	if source_g781<3:
		return stop_background_slot(slot,false)
	var id:=_g820[slot]
	if not _tasks.has(id):
		_g820[slot]=0
		return _receipt(true,"retired_slot")
	_tasks[id]["property_word"]=property_word
	_tasks[id]["property_requested_at_ms"]=_clock_ms
	return _receipt(true,"h215_property_requested_slot_retained",{"handle":id})

## Called by transition implementation, not scheduled by this helper.
func exchange_logical_slots() -> void:
	var h:=_g820[0]
	_g820[0]=_g820[1]
	_g820[1]=h

func exchange_physical_contexts() -> void:
	var p:=_physical_contexts[0]
	_physical_contexts[0]=_physical_contexts[1]
	_physical_contexts[1]=p

## A manager tick advances one frame. H208 cancellation row remains until next update.
func manager_update(delta_ms: int) -> Dictionary:
	if delta_ms<0:return _receipt(false,"negative_clock_delta")
	_clock_ms+=delta_ms
	_manager_generation+=1
	var removed:Array[int]=[]
	var natural:Array[Dictionary]=[]
	for key in _tasks.keys():
		var id:=int(key)
		var t:Dictionary=_tasks[key]
		if t.status=="cancelled":
			if int(t.remove_after_generation)<=_manager_generation:
				_tasks.erase(key)
				removed.append(id)
			continue
		if t.status=="retained_final":continue
		t.elapsed_ms=_clock_ms-int(t.start_ms)
		var dur:=int(t.duration_ms)
		if dur>=0 and int(t.elapsed_ms)>=dur:
			t.elapsed_ms=dur
			if bool(t.keep_final):
				t.status="retained_final"
				natural.append({"handle":id,"context":t.context,"render_action":"retain_derived_final"})
			else:
				var effect:={"handle":id,"context":t.context,"render_action":"restore_bound_source"}
				if t.finish_policy=="terminal_origin":
					effect.render_action="commit_terminal_origin"
					if _contexts.has(t.context) and t.recipe.has("terminal_origin"):
						_contexts[t.context]["origin"]=t.recipe.terminal_origin.duplicate()
				elif t.finish_policy=="direct_source_writes":effect.render_action="preserve_already_written_source_pixels"
				natural.append(effect)
				_tasks.erase(key)
				removed.append(id)
				continue
		_tasks[key]=t
	return _receipt(true,"manager_updated",{"natural":natural,"removed":removed,"clock_ms":_clock_ms})

static func _held_fast(input: Dictionary) -> bool:
	var mode:String=input.get("fast_key","ctrl")
	return (mode=="ctrl" and bool(input.get("ctrl_held",false))) or (mode=="shift" and bool(input.get("shift_held",false)))

static func _early_effect_end(input: Dictionary) -> bool:
	return bool(input.get("g914",false)) or bool(input.get("g915",false)) or _held_fast(input)

## +115504 [1] waits G836 only. Confirm, left click and unrelated tasks do not satisfy it.
func wait_camera(input: Dictionary={}, restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return",{"complete":true})
	if _g836==0:return _receipt(true,"no_camera_handle",{"complete":true})
	if not _tasks.has(_g836):
		_g836=0
		return _receipt(true,"camera_manager_retired",{"complete":true})
	if _early_effect_end(input):
		var r:=cancel_camera(false)
		r["complete"]=true
		r["early_end"]=true
		return r
	return _receipt(true,"camera_wait",{"complete":false,"handle":_g836})

## +71288 waits only configured G820 slot. Caller must select correct native logical group.
func wait_background_slot(slot: int, input: Dictionary={}, restoring: bool=false) -> Dictionary:
	if restoring:return _receipt(true,"restore_early_return",{"complete":true})
	if slot not in [0,1]:return _receipt(false,"background_slot_invalid")
	var id:=_g820[slot]
	if id==0:return _receipt(true,"empty_background_slot",{"complete":true})
	if not _tasks.has(id):
		_g820[slot]=0
		return _receipt(true,"background_manager_retired",{"complete":true})
	if _early_effect_end(input):
		var r:=stop_background_slot(slot,false);r["complete"]=true;r["early_end"]=true;return r
	return _receipt(true,"background_slot_wait",{"complete":false,"handle":id})

## +116536: precise threshold is strictly greater, system [duration,1] also admits NEW confirm/mouse edge.
## Waiting doesn't cancel G836, G820 or cross.
static func short_pause_complete(duration_ms: int, system_mode: bool, elapsed_ms: int, input: Dictionary={}, restoring: bool=false) -> Dictionary:
	if duration_ms<0 or elapsed_ms<0:return _receipt(false,"pause_clock_invalid")
	if restoring or bool(input.get("g914",false)) or bool(input.get("g915",false)):
		return _receipt(true,"original_early_branch",{"complete":true})
	if _held_fast(input) and not system_mode:
		return _receipt(true,"ordinary_fast_held",{"complete":true})
	if system_mode and (bool(input.get("confirm_new",false)) or bool(input.get("mouse_left_new",false))):
		return _receipt(true,"system_new_edge",{"complete":true})
	return _receipt(true,"strict_clock",{"complete":elapsed_ms>duration_ms})

func snapshot() -> Dictionary:
	# JSON serializable fields only; keep manager identities and property state separate from visual pixels.
	var tasks:Array=[]
	for id in _tasks.keys():tasks.append(_tasks[id].duplicate(true))
	return {"schema":RECIPE_SCHEMA,"clock_ms":_clock_ms,"manager_generation":_manager_generation,"next_handle":_next_handle,
		"g820":_g820.duplicate(),"g836":_g836,"g781":_g781,"physical_contexts":_physical_contexts.duplicate(),
		"contexts":_contexts.duplicate(true),"tasks":tasks}

func restore(s: Dictionary) -> Dictionary:
	if s.get("schema")!=RECIPE_SCHEMA or not s.get("g820") is Array or s.g820.size()!=2 or not s.get("tasks") is Array 		or not s.get("physical_contexts") is Array or s.physical_contexts.size()!=2 or not s.get("contexts") is Dictionary:
		return _receipt(false,"effects_snapshot_invalid")
	var old:Dictionary={}
	for t in s.tasks:
		if not t is Dictionary or int(t.get("handle",0))<=0 or old.has(int(t.handle)):
			return _receipt(false,"effects_task_invalid")
		old[int(t.handle)]=t.duplicate(true)
	# Existing owner handles may refer to a naturally retired manager task; source wait clears them later.
	if not s.contexts.has(s.physical_contexts[0]) or not s.contexts.has(s.physical_contexts[1]):
		return _receipt(false,"effects_context_invalid")
	_clock_ms=int(s.get("clock_ms",0));_manager_generation=int(s.get("manager_generation",0));_next_handle=int(s.get("next_handle",1))
	_g820.assign([int(s.g820[0]),int(s.g820[1])]);_g836=int(s.get("g836",0));_g781=int(s.get("g781",0));_tasks=old
	_physical_contexts.assign([str(s.physical_contexts[0]),str(s.physical_contexts[1])]);_contexts=s.contexts.duplicate(true)
	return _receipt(true,"effects_snapshot_restored_without_stage_mutation")
