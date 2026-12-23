extends SceneTree
const Player := preload("res://formal/player.tscn")
const Session := preload("res://formal/session.gd")
const Book := preload("res://formal/manuscript.gd")
const View := preload("res://formal/script_text_format.gd")
var player: Control
var waits := []
var receipts := {}
var voices := []
var bad := []
var old_save := {}
var tail := {}
var accepted := {}
func _initialize() -> void:
	run.call_deferred()

func prepare(s) -> Dictionary:
	if not s._prepare():
		return {}
	# The shipped R 01D2 chapter actually carries the three paired choices,
	# path, parent, OT handoff and the legacy 2140 event. Rewind only the
	# accepted menu writes and visit count to exercise both original rows.
	var bm: Dictionary=s.cleared_chapter_selection("OTR:s03c_01d2.tob","cleared").bookmark.runtime
	var old: Dictionary=s.restore(bm)
	if old.get("manuscript_id")!="otr/s03c_01d2#7":
		return old
	s._state.otr.erase("r_01d")
	s._state.otr.flags["752"]=0
	s._state.otr.flags["582"]=0
	s._visit_counter=int(s._state.otr.handoff.visit_id)
	s._visit_id=str(s._visit_counter)
	s._event={}
	s._resume={}
	var menu := {"source":"OTR","scene":"s03c_01d.tob","step":"host-otr.ai_choice_01d"}
	if not s._seek(menu):
		return s.current()
	return s._pump()

func verify_menu(s, saved: Dictionary) -> void:
	var original: Dictionary=s._store.step_at(s._store.load_scene("OTR","s03c_01d.tob"),saved.reference.step)
	var old: Dictionary = saved.duplicate(true)
	old.event.erase("prompt")
	old.event.erase("prompt_speaker")
	var native: Dictionary=s._ot_host._original_01d_menu(saved.reference,original,saved.state,saved.epoch,saved.visit_id)
	old.event.options=native.options
	if not s.validate_snapshot(saved) or not s.validate_snapshot(old):
		bad.append("menu formats")
		return
	var cases := ["label","text","ordered","enabled","prompt","speaker","row","ref","owner","epoch","kind",
		"dispatch","target","write","handoff","receipt","early","flags","previous","paired","result","invalid shape","missing_field"]
	for item: String in cases:
		var edit:=saved.duplicate(true)
		match item:
			"label":edit.event.options[0].label+="!"
			"text":edit.event.options[0].text+="!"
			"ordered":edit.event.options.reverse()
			"enabled":edit.event.options[0].enabled=false
			"prompt":edit.event.prompt+="!"
			"speaker":edit.event.prompt_speaker+="!"
			"row":edit.event.options[0].row=1
			"ref":edit.event.step="native-15209"
			"owner":edit.resume.owner="side"
			"epoch":edit.state.otr.handoff.epoch="different"
			"kind":edit.resume.origin="before"
			"dispatch":edit.resume.step.args.r_accepted_rows[1].origin_record=15438
			"target":edit.resume.step.args.r_accepted_rows[1].target="s03c_01d1.tob"
			"write":edit.resume.step.args.r_accepted_rows[1].write_766=1
			"handoff":edit.state.otr.handoff.released=false
			"receipt":edit.state.otr.handoff.prior_wait_pc=12441
			"early":edit.state.otr.early_path.pop_back()
			"flags":edit.state.ot.flags["794"]=0
			"previous":edit.state.otr.owner="otr-owner/0"
			"paired":edit.state.otr.common_choices["s03_03i.sob"].row=1
			"result":edit.resume.step.args.r_result_var=766
			"invalid shape":edit.state.otr.handoff=[]
			"missing_field":edit.state.otr.common_choices.erase("s03_05c.sob")
		if s.validate_snapshot(edit) or s.restore(edit).get("kind")!="blocked" or s.snapshot()!=saved:
			bad.append(["unsafe",item])
		if item=="write" and s._ot_host.choose(saved.reference,edit.resume.step,"row-1",saved.state,saved.epoch,saved.visit_id).get("kind")!="blocked":
			bad.append("raw dispatch")
	print("CHOICE ATTACKS ",cases.size()," errors=",bad)
	var scratch:=Session.new()
	for file:Dictionary in [old, saved]:
		if scratch.restore(file).get("kind")!="choice" or scratch.current().get("prompt")!=saved.event.prompt:
			bad.append("restore original menu")
		var next:Dictionary=scratch.choose("row-1")
		if next.get("scene")!="s03c_01d2.tob" or scratch._state.otr.flags["766"]!=0:
			bad.append("restore refusal")

func completed(receipt: Dictionary) -> void:
	var reference: Dictionary=player._reference(player.current_state())
	if reference.get("scene")!="s03c_01d2.tob":
		return
	var step: String = reference.step
	receipts[step]=receipt.get("status")
	if not receipt.get("ok") or receipt.get("status") in ["visual_unavailable","audio_unavailable"]:
		bad.append(["receipt",step,receipt.get("reason")])
	var expected := {"d2:1533":"d2:1475","d2:2042":"d2:1984","d2:2407":"d2:2350","d2:3903":"d2:3852"}
	if expected.has(step) or step in ["d2:2809","d2:3587"]:
		var asset: Dictionary = player._presentation._stage._background_data.get("asset",{}) if expected.has(step) else player._presentation._stage._sprite_data.get("0",{}).get("asset",{})
		var match_id: String = expected.get(step,step)
		var request: Dictionary=player._session._store.step_at(player._session._scene, match_id)
		var bound: String = asset.get("files",{}).get("main","")
		var actual=player._presentation._catalog.texture(asset) if not asset.is_empty() else null
		var wanted:=request.get("media",{}) as Dictionary
		var table: Array=JSON.parse_string(FileAccess.get_file_as_string(player._presentation._catalog.root.path_join("presentation-media/OTR-c2b8466e08ec5f140cb4535c.json")))
		if actual == null or not table.any(func(item): return item.reference.step_id == match_id and item.reference.asset_key == wanted.get("asset_key") and item.files.main == bound):
			bad.append(["texture",match_id,bound])
		else:
			print("TEXTURE ",match_id," ",wanted.asset_key," ",actual.get_size())
	print("ACTION ",step," ",receipt.get("status")," ",receipt.get("reason","")," sprites=",player._presentation._stage._sprite_data.keys()," bg=",player._presentation._stage._background_data.get("asset",{}).get("files",{}).get("main"))

func run() -> void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/runtime/light/"):
		quit(2)
		return
	player=Player.instantiate()
	root.add_child(player)
	var deadline:=Time.get_ticks_msec()+90000
	while not player._title_data_initialized and Time.get_ticks_msec()<deadline:
		await process_frame
	if not player._title_data_initialized or not player._available or not player._ensure_full_presentation():
		quit(3)
		return
	player._current_product="main"
	player._configure_reference_audio()
	player._presentation.clear_presentation()
	player._set_story_paused(false)
	player._playing=true
	player._title.hide()
	player._story.show()
	player.presentation_completed.connect(completed)
	var s=player._session
	var choice:=prepare(s)
	if choice.get("kind")!="choice":
		print("MENU ERROR ",choice.get("reason")," ",choice.get("kind")," ",choice.get("reference"))
		quit(4)
		return
	print("MENU ",choice.get("reference")," ",choice.get("prompt")," ",choice.get("options"))
	player._present(choice)
	var saved: Dictionary=s.snapshot()
	verify_menu(s,saved)
	Engine.time_scale=8.0
	Engine.max_fps=120
	deadline=Time.get_ticks_msec()+5000
	while not player._choice.visible and Time.get_ticks_msec()<deadline:
		player._advance()
		await process_frame
	player._choose("row-1")
	deadline=Time.get_ticks_msec()+60000
	while Time.get_ticks_msec()<deadline:
		await process_frame
		if player.get("_h12_chapter") != null and player._h12_chapter.visible:
			print("CHAPTER ",player._h12_chapter.heading)
			for pressed in [true,false]:
				var event:=InputEventKey.new()
				event.keycode=KEY_ENTER
				event.physical_keycode=KEY_ENTER
				event.pressed=pressed
				Input.parse_input_event(event)
				await process_frame
			continue
		var state: Dictionary=player.current_state()
		if state.get("scene")=="s03c_01e.sob":
			tail=state.reference
			break
		if state.get("kind") in ["blocked","choice","end","title"]:
			print("UNEXPECTED ",state.get("kind")," ",state.get("reference")," ",state.get("reason")," ",s._state.otr)
			bad.append("blocked")
			break
		if state.get("kind")!="line":
			continue
		if player._message.visible_characters >=0:
			player._reveal_line()
		var id: String=state.step
		if not waits.has(id):
			waits.append(id)
			var ref: Dictionary=state.reference
			var row:=Book.lookup(ref)
			var visible_text:=View.visible_text(ref.source,row.text,row.speaker,ref.source+":"+ref.scene,id)
			if player._message.text!=visible_text or row.id!=state.get("manuscript_id"):
				bad.append(["display",id])
			if state.has("voice"):
				voices.append(state.get("voice_request"))
			var runtime: Dictionary=s.snapshot()
			if not s.validate_snapshot(runtime):
				bad.append(["invalid_save",id,s._store.last_error])
			print("WAIT ",id," ",row.get("id")," voice=",state.get("voice_request")," observed=",player._message.text==visible_text)
			if id=="site-line-2140":
				old_save=runtime.duplicate(true)
				var original: Dictionary=s._store._evidence_line(s._scene,old_save.resume.step)
				old_save.event.text=original.text
				old_save.event.speaker=original.speaker
				old_save.event.erase("manuscript_id")
		player._advance()
	var flags: Dictionary=s._state.otr.flags
	var profile: Dictionary=s.profile().get("otr_flags",{})
	print("R-TAIL ",tail," flags=",flags," profile=",profile)
	for word: String in ["180","179","577"]:
		if flags.get(word)!=1 or profile.get(word)!=1:
			bad.append(["write",word])
	if not old_save.is_empty():
		var scratch:=Session.new()
		var again: Dictionary=scratch.restore(old_save)
		var rejected:=old_save.duplicate(true)
		rejected.state.otr.r_01d.row=0
		print("LEGACY ",again.get("kind")," ",again.get("reference")," ",again.get("manuscript_id")," ",again.get("reason"))
		if again.get("manuscript_id")!="otr/s03c_01d2#7" or scratch.validate_snapshot(rejected):
			bad.append("restore")
		var follow: Dictionary=scratch.advance(true)
		if follow.get("step")!=waits[6]:
			bad.append(["old continuation",follow.get("step")])
	var branch:=Session.new()
	var alternate:=prepare(branch)
	if alternate.get("kind")=="choice":
		accepted=branch.choose("row-0")
	print("ALTERNATE ",accepted.get("reference")," ",accepted.get("reason")," g766=",branch._state.get("otr",{}).get("flags",{}).get("766"))
	if branch._state.get("otr",{}).get("flags",{}).get("766")!=1 or accepted.get("scene")!="s03c_01d.sob":
		bad.append("accept")
	print("RESULT ",JSON.stringify({"waits":waits,"voices":voices,"errors":bad,"receipts":receipts,"tail":tail,"original":not old_save.is_empty()}))
	var ok: bool=bad.is_empty() and waits.size()==22 and not old_save.is_empty() and tail.get("scene")=="s03c_01e.sob" and flags.get("577")==1 and flags.get("766")==0 and voices==["AI_5001","AI_1140","AI_1141","AI_1142"]
	quit(0 if ok else 5)
