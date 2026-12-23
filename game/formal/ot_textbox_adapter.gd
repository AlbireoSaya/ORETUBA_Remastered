extends RefCounted
## Actual Player widget companion, source UI visibility and fade clock.
## Native textbox bitmap/glyph device is not the target Godot RichTextLabel;
## preserve current text/read state, mark widget projection separately.
var dialogue:Control
var nameplate:Control
var message:RichTextLabel
var choice:Control
var shortcuts:Control
var choice_active:=false
var shortcuts_enabled:=true
var enabled:=false
var logical_visible:=false
var nameplate_present:=false
var alpha_word:=255
var pending:Dictionary={}
var paused:=false
var generation:=0

func attach(d:Control,n:Control,m:RichTextLabel,c:Control,s:Control=null)->void:
	dialogue=d;nameplate=n;message=m;choice=c;shortcuts=s
	logical_visible=d.visible
	nameplate_present=n.visible
	alpha_word=clampi(roundi(d.modulate.a*255.0),0,255)

func attached()->bool:
	return is_instance_valid(dialogue) and is_instance_valid(nameplate) and is_instance_valid(message) and is_instance_valid(choice)

func _fail(reason:String)->Dictionary:return {"ok":false,"status":reason}
func _ok(status:String,extra:Dictionary={})->Dictionary:
	return {"ok":true,"status":status,"fidelity":"source_timing_approximate_widget_projection"}.merged(extra,true)

func _set_alpha(a:int)->void:
	alpha_word=clampi(a,0,255)
	dialogue.modulate.a=float(alpha_word)/255.0
	# Host shortcut projection is an analogue, not original G817 ten widgets.
	if is_instance_valid(shortcuts):shortcuts.modulate.a=float(alpha_word)/255.0

func _visibility(show:bool,with_shortcuts:bool)->void:
	logical_visible=show
	dialogue.visible=show
	nameplate.visible=show and nameplate_present
	if choice_active:choice.visible=show
	if with_shortcuts and is_instance_valid(shortcuts):
		shortcuts.visible=show and shortcuts_enabled

## Player should not automatically hide/reset at every unrelated stage action
## while a source textbox scope is active. A new ordinary line opens its box.
func normal_line(has_name:bool)->void:
	if not attached():return
	nameplate_present=has_name
	nameplate.visible=has_name
	if enabled:
		pending={}
		_set_alpha(255)
		_visibility(true,true)

func set_choice_active(active:bool)->void:choice_active=active
func set_paused(value:bool)->void:paused=value

func reset()->void:
	generation+=1
	pending={}
	enabled=false
	paused=false
	choice_active=false
	if attached():
		_set_alpha(255)
		logical_visible=dialogue.visible

func _valid_words(a:Array)->bool:
	for x in a:
		if not (x is int or (x is float and is_finite(x) and floor(x)==x)):return false
	return true

func _context(ctx:Dictionary,flags:Dictionary)->Dictionary:
	# G905/G914/G915 values must be real current Session words.
	for key in ["905","914","915"]:
		if not flags.has(key) or not _valid_words([flags[key]]):return {}
	return {"G905":int(flags["905"]),"G914":int(flags["914"]),"G915":int(flags["915"]),
		"skip_held":bool(ctx.get("skip_held",false)),"modifier_bound":ctx.has("skip_held"),
		"window_effect_disabled":bool(ctx.get("window_effect_disabled",false)),
		"window_effect_setting_bound":ctx.has("window_effect_disabled")}

func begin(helper:int,raw_stack:Array,flags:Dictionary,ctx:Dictionary={})->Dictionary:
	if not attached():return _fail("ot_ui_textbox_unattached")
	if not pending.is_empty():return _fail("ot_ui_textbox_prior_task_active")
	if not _valid_words(raw_stack) or not flags.has("905") or not _valid_words([flags["905"]]):return _fail("ot_ui_textbox_source_flags_unproved")
	if int(flags["905"])!=0:return _ok("source_restore_gate")
	match helper:
		29824,32968:
			if raw_stack.size()!=2 or (helper==32968 and (int(raw_stack[0])!=0 or int(raw_stack[1])!=0)) or (helper==29824 and (not int(raw_stack[0]) in [0,300] or not int(raw_stack[1]) in [0,1])):return _fail("ot_ui_textbox_invalid_visibility_args")
			enabled=true
			_visibility(int(raw_stack[1])!=0,helper==29824)
			# Source word is bool yield, not duration (300 yields only one).
			if int(raw_stack[0])!=0:
				pending={"kind":"yield_once"}
				return _ok("ot_ui_pending")
			return _ok("ot_ui_complete")
		33216:
			if not raw_stack.is_empty():return _fail("ot_ui_textbox_invalid_reset_args")
			enabled=true
			# Original H746 resets draw pen and hides nameplate, does not
			# clear current record/cursor/visibility. RichTextLabel does not
			# expose native glyph pen; this is a target-widget projection.
			nameplate_present=false
			nameplate.hide()
			message.set_meta("ot_native_draw_pen",Vector2i(28,13))
			message.scroll_to_line(0)
			return _ok("ot_ui_complete",{"native_draw_pen":[28,13],"record_preserved":true,"fidelity":"source_parameters_approximate_widget_projection"})
		30496:
			if raw_stack.size()!=3 or int(raw_stack[0])!=1 or int(raw_stack[1])<=0:return _fail("ot_ui_textbox_invalid_fade_args")
			var context:=_context(ctx,flags)
			if context.is_empty():return _fail("ot_ui_textbox_runtime_fast_flags_unproved")
			if not enabled:logical_visible=dialogue.visible
			enabled=true
			var show:=int(raw_stack[2])!=0
			# Source fast words or bound explicit UI-disable setting permit
			# immediate path. Optional actual modifier source receipt permits
			# source check on every loop. Unbound settings are not fabricated.
			if context.G914!=0 or context.G915!=0 or context.skip_held or context.window_effect_disabled:
				_set_alpha(255)
				_visibility(show,true)
				return _ok("ot_ui_complete",{"fast_path":true})
			# Source +30496 calls the normal show helper only on nonzero
			# show_word. A fade-out of an already hidden box must not reopen it.
			if show:_visibility(true,true)
			_set_alpha(0 if show else 255)
			pending={"kind":"fade","show":show,"duration_ms":int(raw_stack[1]),"check_fast":true,"elapsed_ms":0.0,"final_draw":false}
			return _ok("ot_ui_pending",{"modifier_bound":context.modifier_bound,"window_effect_setting_bound":context.window_effect_setting_bound})
	return _fail("ot_ui_textbox_helper_unmapped")

# Explicit source update. A fade-out endpoint alpha=0 remains logically shown
# for that update; only following resume hides and resets alpha255.
func tick(delta_ms:float,flags:Dictionary,ctx:Dictionary={})->Dictionary:
	if pending.is_empty():return _ok("ot_ui_complete")
	if paused:return _ok("ot_ui_pending")
	if pending.kind=="yield_once":
		pending={}
		return _ok("ot_ui_complete")
	var context:=_context(ctx,flags)
	if context.is_empty():return _fail("ot_ui_textbox_runtime_fast_flags_unproved")
	if pending.final_draw:
		var show:bool=pending.show
		pending={}
		_set_alpha(255)
		_visibility(show,true)
		return _ok("ot_ui_complete")
	if pending.check_fast and context.skip_held:
		pending.elapsed_ms=float(pending.duration_ms)
	else:
		pending.elapsed_ms=minf(float(pending.duration_ms),float(pending.elapsed_ms)+maxf(0.0,delta_ms))
	var t:float=pending.elapsed_ms
	var dur:float=pending.duration_ms
	var k:=int(255.0*t/dur)
	_set_alpha(k if pending.show else 255-k)
	if t>=dur:pending.final_draw=true
	return _ok("ot_ui_pending",{"alpha":alpha_word,"endpoint_draw":pending.final_draw,"fidelity":"source_parameters_approximate_sampling"})

func run(owner:Node,helper:int,raw_stack:Array,flags:Dictionary,context_provider:Variant={}) -> Dictionary:
	var ctx:Dictionary=context_provider.call() if context_provider is Callable and context_provider.is_valid() else (context_provider if context_provider is Dictionary else {})
	var r:=begin(helper,raw_stack,flags,ctx)
	var ticket:=generation
	while r.ok and r.status=="ot_ui_pending":
		await owner.get_tree().process_frame
		if ticket!=generation:return _fail("ot_ui_textbox_generation_retired")
		ctx=context_provider.call() if context_provider is Callable and context_provider.is_valid() else ctx
		var live_flags:=flags.duplicate(true)
		for k in ["905","914","915"]:
			if ctx.has("G"+k):live_flags[k]=ctx["G"+k]
		r=tick(owner.get_process_delta_time()*1000.0,live_flags,ctx)
	return r

func snapshot()->Dictionary:
	if not enabled:return {}
	return {"schema":"ot-ui-textbox/1","visible":logical_visible,"alpha":alpha_word,"nameplate_present":nameplate_present,"choice_active":choice_active,"shortcuts_enabled":shortcuts_enabled,"pending":pending.duplicate(true),"paused":paused}

func restore(value:Dictionary)->bool:
	if not attached():return false
	if value.is_empty():
		reset();return true
	if value.get("schema")!="ot-ui-textbox/1" or not value.get("visible") is bool or not _valid_words([value.get("alpha")]) or int(value.alpha)<0 or int(value.alpha)>255 or not value.get("pending") is Dictionary:return false
	# Session snapshots occur only at lines/choices, no pending source action
	# coroutine can be fabricated from a saved widget state.
	if not value.pending.is_empty():return false
	generation+=1
	enabled=true;pending={};nameplate_present=bool(value.get("nameplate_present",false));choice_active=bool(value.get("choice_active",false));shortcuts_enabled=bool(value.get("shortcuts_enabled",true));paused=bool(value.get("paused",false))
	_set_alpha(int(value.alpha));_visibility(value.visible,true)
	return true
