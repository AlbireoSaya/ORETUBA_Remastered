extends "res://formal/presentation_movie.gd"
const SourceWait=preload("res://formal/ot_opening_source_wait.gd")
var _op_mode:=false
var _op_layers:Array[TextureRect]=[]
var _op_layer_rects:Array[Rect2]=[]
var _op_layer_tweens:Array[Tween]=[]
var _op_frozen:Dictionary[TextureRect,Rect2]={}
var _op_wait_live:=false
var _op_any_wait:=false
var _op_wait_break:=false
var _op_input_breaks:Array=[]
var _op_pcs:Array[int]=[]
var _op_waits:Array[int]=[]
var _op_stages:Array[int]=[]
var _op_voice_receipts:Array[Dictionary]=[]
var _op_native:Callable
var _op_setting:=false
var _op_text_base:=-1
var _op_wait_value:=-1

func play_original_opening(plan:Dictionary,args:Dictionary,catalog,native_observer:Callable)->Dictionary:
	if active():
		return {"ok":false,"status":"movie_busy"}
	if args.get("source")!="OT" or args.get("scene")!="op.sob" or int(args.get("call",-1))!=668 or int(args.get("resume",-1))!=696:
		return {"ok":false,"status":"source_opening_gate_unavailable"}
	var media_receipt:=SourceWait.preflight(plan,catalog)
	if not media_receipt.ok:
		return media_receipt
	plan=media_receipt.plan
	if not native_observer.is_valid():
		return {"ok":false,"status":"source_opening_native_observer_missing"}
	var settings:Variant=native_observer.call("settings",{})
	if not settings is Dictionary or not settings.get("h9_3_2_nonzero") is bool or settings.get("ok",true)!=true:
		return {"ok":false,"status":"source_opening_h9_observation_missing"}
	var modifier_probe:Variant=native_observer.call("modifier",{})
	if not modifier_probe is Dictionary or not modifier_probe.get("held") is bool or modifier_probe.get("ok",true)!=true:
		return {"ok":false,"status":"source_opening_modifier_observation_missing"}
	_op_setting=settings.h9_3_2_nonzero
	_op_native=native_observer
	_op_pcs.clear()
	_op_input_breaks.clear()
	_op_waits.clear()
	_op_stages.clear()
	_op_voice_receipts.clear()
	_op_text_base=-1
	_op_wait_value=-1
	_opening_clips=media_receipt.get("opening_clips",{})
	_op_mode=true
	_begin(args,true)
	_canvas=Vector2(800,600)
	# Original first H0 child yield precedes music and image loading.
	var operation:=_operation
	await get_tree().process_frame
	var stages:Dictionary={}
	var fades:Dictionary={}
	for stage:Dictionary in plan.group_stages:
		stages[int(stage.before)]=stage
	for fade:Dictionary in plan.group_text_fade:
		fades[int(fade.after)]=fade
	for index:int in range(plan.steps.size()):
		if not _alive(operation):break
		var item:Dictionary=plan.steps[index]
		if stages.has(index):
			var result:bool=await _op_stage(stages[index],item,catalog,operation)
			if not result:
				if _alive(operation):_finish("sequence_media_unavailable")
				break
		if not _alive(operation):break
		if item.has("source_text_base_ms"):_op_text_base=int(item.source_text_base_ms)
		if not _op_text(item,catalog):
			_finish("sequence_media_unavailable")
			break
		_started=true
		_op_pcs.append(int(item.source_pc))
		var native:Dictionary={}
		if item.has("voice"):
			var stream:AudioStream=_clip_for(catalog,item.voice)
			var policy:Variant=_op_native.call("voice_policy",{"item":item,"stream":stream})
			if not policy is Dictionary or not policy.get("enabled") is bool or policy.get("ok",true)!=true:
				_finish("source_opening_voice_policy_missing")
				break
			_voice.stop()
			_voice.stream=null
			if policy.enabled:
				if stream==null:
					_finish("sequence_media_unavailable")
					break
				_voice.stream=stream
				_voice.play()
				_voice.stream_paused=_paused
			var voice_payload:Dictionary={"item":item,"player":_voice,"attempted":policy.enabled,"disabled":not policy.enabled,"expected_stream":stream}
			if item.has("selected_duration_ms"):voice_payload["selected_duration_ms"]=item.selected_duration_ms
			var observation:Variant=_op_native.call("voice",voice_payload)
			if not observation is Dictionary or observation.get("ok",true)!=true:
				_finish("source_opening_voice_observation_missing")
				break
			_op_voice_receipts.append(observation.duplicate())
			native=observation.duplicate()
			native["text_base_ms"]=_op_text_base
		var wait:Dictionary=SourceWait.resolve(item,_op_wait_value,native)
		if not wait.ok:
			_finish(wait.status)
			break
		_op_wait_value=wait.retained_local_ms
		_op_waits.append(wait.limit_ms)
		await _op_wait_ms(wait.limit_ms,operation,true,"text")
		if not _alive(operation):break
		if index==39:
			# Source +16620 begins fade, concurrently with source text fade and final cross.
			_audio_fader=_new_tween()
			_audio_fader.tween_property(_bgm,"volume_db",-80.0,2.05)
		if index in [16,21,26]:
			_voice.stop() # source H669 @10096/@11488/@12460 before text fade
		if fades.has(index):
			if index!=39:
				# Source H209(12003) precedes every non-final group exit.
				_op_force_text_endpoints()
			await _op_fade_layers(int(fades[index].fade_ms),operation)
			if not _alive(operation):break
		if index in [2,30,37]:
			_voice.stop() # source H669 after group fade, before replacement
		if index==39 and _alive(operation):
			_op_stages.append(16780)
			if not _apply_cue({"background_black":true,"transition_ms":1500},catalog):
				_finish("sequence_media_unavailable")
				break
			await _op_wait_ms(1500,operation,false,"transition")
	if operation!=_operation:
		return {"ok":false,"status":"superseded","state":"superseded","released":true}
	if _alive(operation):
		_finish("ended")
	elif active() and operation==_operation and not _sequence_skip.is_empty():
		_finish("cancelled",_sequence_skip)
	return _last_receipt

func _alive(operation:int)->bool:
	return operation==_operation and active() and _sequence_skip.is_empty()

func _op_stage(stage:Dictionary,item:Dictionary,catalog,operation:int)->bool:
	if item.has("bgm"):
		if not _apply_cue({"bgm":item.bgm,"bgm_transition_ms":1500,"retain_image":true},catalog):return false
	if stage.has("white_rule_pc"):
		_op_stages.append(int(stage.white_rule_pc))
		var white:=Image.create_empty(1,1,false,Image.FORMAT_RGBA8)
		white.fill(Color.WHITE)
		var rule_cue:Dictionary={"background_size":[800,600],"transition_kind":"rule","transition_mask":item.transition_mask,"transition_ms":500}
		if item.has("transition_mask_picture"):rule_cue.transition_mask_picture=item.transition_mask_picture
		if not _set_background(ImageTexture.create_from_image(white),rule_cue,catalog):return false
		# This path bypasses _apply_cue. Lay out the white rule at its own
		# canvas size before the first frame, not the outgoing panorama's.
		_layout()
		await _op_wait_ms(500,operation,false,"transition")
		if not _alive(operation):return false
		if int(stage.before)==9:_voice.stop() # H669 @8564 after white rule
	if not _alive(operation):return true
	if item.has("background"):
		var cue:Dictionary={"background":item.background,"background_size":item.background_size,"retain_image":true}
		if item.has("background_picture"):cue.background_picture=item.background_picture
		if stage.has("cross_ms"):cue.transition_ms=stage.cross_ms
		if stage.has("rule_ms"):
			cue.transition_ms=stage.rule_ms
			cue.transition_kind="rule"
			cue.transition_mask=item.transition_mask
			if item.has("transition_mask_picture"):cue.transition_mask_picture=item.transition_mask_picture
		if not _apply_cue(cue,catalog):return false
		_op_stages.append(int(stage.pc))
		if stage.has("offset_stack"):
			# Native viewport offset interpreted as crop displacement; display approximation.
			_background_offset=Vector2(-float(stage.offset_stack[1]),-float(stage.offset_stack[0]))
		else:_background_offset=Vector2.ZERO
	if stage.has("motion"):
		_op_stages.append(int(stage.motion_pc))
		var from:=_background_offset
		var to:=from
		var available:=(_background_native_size-_canvas).max(Vector2.ZERO)
		match stage.motion:
			"a0 r":from=Vector2(-available.x,from.y);to=Vector2(0,from.y)
			"a0 l":from=Vector2(0,from.y);to=Vector2(-available.x,from.y)
			"a0 u":from=Vector2(from.x,0);to=Vector2(from.x,-available.y)
			"a0 d":from=Vector2(from.x,-available.y);to=Vector2(from.x,0)
			_:return false
		if _background_motion!=null:_background_motion.kill()
		_background_motion=_new_tween()
		# A later same-background motion (PC 12736) explicitly starts a new pan.
		var pan_frozen:=_op_frozen.has(_background)
		_background_motion.tween_method(func(point:Vector2):
			_background_offset=point
			if pan_frozen:_op_frozen[_background]=Rect2(point,_background_native_size)
			_layout()
		,from,to,float(stage.duration_ms[1 if _op_setting else 0])/1000.0)
		_background_offset=from
	_layout()
	if stage.has("cross_pc"):
		_op_stages.append(int(stage.cross_pc))
		await _op_wait_ms(int(stage.cross_ms),operation,false,"transition")
	elif stage.has("incoming_rule_pc"):
		_op_stages.append(int(stage.incoming_rule_pc))
		await _op_wait_ms(int(stage.rule_ms),operation,false,"transition")
	return true

func _op_text(item:Dictionary,catalog)->bool:
	var tex: Texture2D = item.get("localized_caption_texture")
	if tex == null:
		tex = catalog.texture(item.image_picture) if item.has("image_picture") else _load_texture(catalog, item.image)
	if tex == null:
		return false
	var layer:=_texture(_surface)
	layer.texture=tex
	layer.modulate.a=0.0
	_op_layers.append(layer)
	if item.has("localized_caption_rect"):
		var box: Array = item.localized_caption_rect
		_op_layer_rects.append(Rect2(box[0], box[1], box[2], box[3]))
	else:
		# The op.sob table pair is serialized as top, left. Rect2 takes x, y.
		var raw: Array = item.rect
		_op_layer_rects.append(Rect2(raw[1], raw[0], raw[2], raw[3]))
	var tween:=_new_tween()
	_op_layer_tweens.append(tween)
	tween.tween_property(layer,"modulate:a",1.0,float(item.image_transition_ms)/1000.0)
	_layout()
	return true

func _op_fade_layers(ms:int,operation:int)->void:
	for tween:Tween in _op_layer_tweens:
		if tween!=null and tween.is_valid():tween.kill()
	_op_layer_tweens.clear()
	for layer:TextureRect in _op_layers:
		var tween:=_new_tween()
		_op_layer_tweens.append(tween)
		tween.tween_property(layer,"modulate:a",0.0,float(ms)/1000.0)
	await _op_wait_ms(ms,operation,false,"group_fade")
	if _alive(operation):_op_clear_layers()

func _op_force_text_endpoints()->void:
	for tween:Tween in _op_layer_tweens:
		if tween!=null and tween.is_valid():tween.kill()
	_op_layer_tweens.clear()
	for layer:TextureRect in _op_layers:layer.modulate.a=1.0

func _op_clear_layers()->void:
	for tween:Tween in _op_layer_tweens:
		if tween!=null and tween.is_valid():tween.kill()
	_op_layer_tweens.clear()
	for layer:TextureRect in _op_layers:
		layer.hide()
		layer.queue_free()
	_op_layers.clear()
	_op_layer_rects.clear()

func _op_wait_ms(limit:int,operation:int,normal_input:bool,phase:String)->void:
	_op_wait_live=normal_input
	_op_any_wait=true
	_op_wait_break=false
	var elapsed:=0.0
	while elapsed<=float(limit)/1000.0 and _alive(operation) and not _op_wait_break:
		await get_tree().process_frame
		if not _alive(operation):return
		if not _paused:
			elapsed+=get_process_delta_time()
			var modifier:Variant=_op_native.call("modifier",{})
			if not modifier is Dictionary or not modifier.get("held") is bool or modifier.get("ok",true)!=true:
				_finish("source_opening_modifier_observation_lost")
				break
			if modifier.held:
				_op_wait_break=true
	# Source LOCAL+3004 input exit forces type12003 text interpolators
	# to endpoints (H209 @3448), not the independent bg_move owner.
	if _op_wait_break and normal_input:
		_op_force_text_endpoints()
	# +3484/+4300 retain the in-flight composite. Stop the blend at its
	# actual alpha / rule sweep and pin both layers in logical coordinates.
	# The independent pan clock can keep running behind the frozen page.
	if _op_wait_break and phase=="transition" and _motion!=null and _motion.is_valid():
		_motion.kill()
		_motion=null
		_op_frozen[_previous]=Rect2(_prior_offset,_prior_native_size)
		_op_frozen[_background]=Rect2(_background_offset,_background_native_size)
	if _op_wait_break:_op_input_breaks.append({"phase":phase,"limit_ms":limit})
	_op_wait_live=false
	_op_any_wait=false
	_op_wait_break=false

func _set_background(texture:Texture2D,cue:Dictionary,catalog)->bool:
	# Keep interrupted pages underneath the next blend. Reusing the old
	# pair would silently replace a partial cross/rule by its endpoint.
	if _op_frozen.has(_background):
		_previous=_texture(_surface)
		_background=_texture(_surface)
		_surface.move_child(_previous,_overlay.get_index())
		_surface.move_child(_background,_overlay.get_index())
	if not super._set_background(texture,cue,catalog):return false
	if not _op_frozen.is_empty():
		if _motion!=null and _motion.is_valid():
			_motion.tween_callback(_op_clear_frozen)
		else:
			_op_clear_frozen()
	return true

func _op_clear_frozen()->void:
	for layer:TextureRect in _op_frozen:
		# The active pair stays owned by presentation_movie, including when
		# the last cross to black was interrupted immediately before exit.
		if layer!=_previous and layer!=_background:
			layer.hide()
			layer.queue_free()
	_op_frozen.clear()

func _layout()->void:
	super._layout()
	if _surface==null:return
	var ratio:=_surface.size/_canvas
	for layer:TextureRect in _op_frozen:
		layer.position=_op_frozen[layer].position*ratio
		layer.size=_op_frozen[layer].size*ratio
	for i:int in range(_op_layers.size()):
		_op_layers[i].position=_op_layer_rects[i].position*ratio
		_op_layers[i].size=_op_layer_rects[i].size*ratio

func confirmation_ready()->bool:
	if _op_mode:return active() and _op_wait_live and _args.get("seen",false) and _sequence_skip.is_empty()
	return super.confirmation_ready()

func skip(input_name:String)->bool:
	if not _op_mode:return super.skip(input_name)
	if input_name=="player_skip":return super.skip(input_name)
	if input_name in ["confirm","start_edge","cancel"] and confirmation_ready():
		_op_wait_break=true
		return true
	# Actual selected modifier input must be supplied by native-context bridge.
	if input_name=="source_modifier" and active() and _op_any_wait:
		_op_wait_break=true
		return true
	return false

func set_paused(paused:bool)->void:
	super.set_paused(paused)
	for tween:Tween in _op_layer_tweens:
		if tween!=null and tween.is_valid():
			if paused:tween.pause()
			else:tween.play()

func _finish(state:String,input_name:="",playback_stopped:=false)->void:
	if not _op_mode:
		super._finish(state,input_name,playback_stopped)
		return
	_op_clear_layers()
	_op_clear_frozen()
	_opening_clips={}
	_op_mode=false
	_op_wait_live=false
	_op_any_wait=false
	# Base emits finished synchronously; enriched receipt is returned from awaited play method.
	super._finish(state,input_name,playback_stopped)
	# This child acquired the player and entered its source program before
	# the first displayed text. An early player skip can release this phase.
	_last_receipt["source_opening_entered"] = true
	_last_receipt["source_opening_pcs"]=_op_pcs.duplicate()
	_last_receipt["source_opening_waits_ms"]=_op_waits.duplicate()
	_last_receipt["source_opening_stage_pcs"]=_op_stages.duplicate()
	_last_receipt["source_visual_grade"]="approximate"
	_last_receipt["source_timing_grade"]="source_formula_with_target_device_observations_not_native_H613"
	_last_receipt["source_opening_voice_receipts"]=_op_voice_receipts.duplicate(true)
	_last_receipt["source_opening_input_breaks"]=_op_input_breaks.duplicate(true)
	_last_receipt["source_opening_source_sha256"]="55deed6d868e0dc4064da2956e089b95fc76c0bfd9c1b3abe3ef0de6f07fd444"
