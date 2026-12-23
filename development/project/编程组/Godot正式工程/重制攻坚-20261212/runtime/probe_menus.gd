extends SceneTree
const Session:=preload("res://formal/session.gd")
const Book:=preload("res://formal/manuscript.gd")
const Boundary:=preload("res://formal/ota_menu_boundary.gd")
const Route13 := preload("res://formal/side_ota_route13_choice.gd")
const Voiced:=preload("res://formal/ota_voiced_choice.gd")
const Data:=preload("res://formal/data_paths.gd")
const Pin:=preload("res://formal/manuscript_pin.gd")
var errors:=[]
var counts:={}
var session:=Session.new()

func _initialize() -> void:
	run.call_deferred()

func note(what: String, quantity:=1) -> void:
	counts[what]=counts.get(what,0)+quantity

func fail(scene: String, reason: String) -> void:
	errors.append(scene+"/"+reason)
	if errors.size()<=8:
		print("FAIL ",scene," ",reason)

func match_ota(scene: String, group: String, doc: Dictionary) -> void:
	var ref: Dictionary={"source":"OTA","scene":scene}
	var draft: Dictionary=Book.menu(group)
	var local: Dictionary={"epoch":"menu-test","flags":{},"selected":{}}
	var n:=0
	for step:Dictionary in doc.steps:
		ref.step=step.id
		var route13: bool=scene==Route13.SCENE and Route13.PHASES.has(Route13.source_position(ref,step))
		if not route13 and not Boundary.owns(ref,step):
			continue
		n+=1
		var cursor:=Boundary.cursor(ref,step).merged({"source":"OTA","scene":scene,"coordinate":"TOB_FILE"})
		if route13:
			var pc:=Route13.source_position(ref,step)
			cursor.merge({"site":pc,"record_sha256":Route13.RECORDS[pc]},true)
		var entry:=ref.merged({"native_cursor":cursor})
		var decision: Dictionary
		if route13:
			decision=session._side_host.ota.route13_choice.prepare(entry,step,local,"2",session._side_host.ota._read_label)
			decision.local=local
		else:
			decision=Boundary.phase(session._store,entry,step,local,"menu-test","2",session._side_host.ota._read_label)
		if decision.get("kind") not in ["continue","choice"]:
			fail(scene,str(decision.get("error",decision.get("reason","phase"))))
			return
		if Voiced.menu_bound(entry,step):
			var voiced: Dictionary=session._side_host.ota.resolve(entry,step,{"side":{"OTA":local},"profile":{}}, "menu-test","2")
			var args: Dictionary=voiced.get("action",{}).get("args",{})
			if args.get("prompt")!=draft.get("prompt") or args.get("prompt_speaker")!=draft.get("prompt_speaker") or args.get("source_menu_record")!=step:
				fail(scene,"voiced "+str(voiced.get("reason")))
			else:
				note("voiced")
		local=decision.local
		if decision.kind!="choice":
			continue
		var event:= {"kind":"choice","reference":ref,"options":decision.options.duplicate(true),"prompt":decision.prompt,"ota_choice_cancel":true}
		var saved := {"event":event,"state":{"side":{"OTA":local}},"epoch":"menu-test","visit_id":"2","resume":{"step":step},"native_cursor":cursor}
		if not Boundary.valid_bookmark(ref, step, saved):
			fail(scene,"old")
		else:
			note("old")
		if not Book.localize_menu(event) or event.prompt!=draft.prompt or event.options.size()!=draft.options.size():
			fail(scene,"menu")
			return
		if not Boundary.valid_bookmark(ref, step, saved):
			fail(scene,"current")
		else:
			note("current")
		for option:Dictionary in event.options:
			if option.text!=draft.options[option.id]:
				fail(scene,"label")
			var answer: Dictionary
			if route13:
				var selected: Dictionary=session._side_host.ota.route13_choice.accept(entry,step,option.id,local.duplicate(true),"2")
				answer = {"kind":"jump"} if not selected.is_empty() else {}
			else:
				answer=Boundary.confirm(session._store,entry,step,local,"menu-test","2",option.id)
			if answer.get("kind")!="jump":
				fail(scene,"target "+option.id)
			else:
				note("destinations")
		event.options[0].text+="!"
		if Boundary.valid_bookmark(ref,step,saved):
			fail(scene,"tampered")
		else:
			note("forgery")
	if n!=6:
		fail(scene,"phase count "+str(n))

func validate_ot(ref:Dictionary, step:Dictionary, doc:Dictionary)->void:
	var chapter: Dictionary=session.cleared_chapter_selection("OT:"+str(ref.scene),"cleared")
	var original: Dictionary=chapter.get("bookmark",{}).get("runtime",{})
	if original.is_empty():
		original=session.cleared_chapter_selection("OT:s01_02e.sob","cleared").bookmark.runtime
	var bm:=original.duplicate(true)
	var live_epoch:=str(session._flow._epoch)
	var live_epochs: Dictionary=session._flow._epochs.duplicate()
	var live_reached: Dictionary=session._flow._reached.duplicate(true)
	if not session._ot_host._choice_menu(ref,step,bm.state,bm.epoch).get("kind")=="blocked":
		fail(ref.scene,"live plan accepted cold epoch")
		return
	var rows := session._flow.recorded_ot_rows(session._store,doc,step.id,bm.state.ot.flags,bm.epoch)
	var plan:Dictionary={"kind":"choice","options":rows} if not rows.is_empty() else {}
	if plan.get("kind")!="choice":
		fail(ref.scene,"no available option")
		return
	bm.reference=ref
	bm.native_cursor={}
	bm.entry_pending=false
	bm.resume={"step":step,"origin":"step","owner":"ot"}
	bm.event={"kind":"choice","reference":ref,"scene":ref.scene,"source":"OT","step":ref.step,
		"epoch":bm.epoch,"visit_id":bm.visit_id,"options":plan.options}
	if bm.has("cue_revision"):
		bm.event.cue_revision=bm.cue_revision
	if not session._valid_main_menu(bm,step):
		fail(ref.scene,"old menu")
		return
	if not Book.localize_menu(bm.event) or not session._valid_main_menu(bm,step):
		fail(ref.scene,"translated menu")
		return
	note("OT both versions")
	for key: String in ["label","id","text","order","enable","step","dispatch","owner","prompt"]:
		var test:=bm.duplicate(true)
		match key:
			"label":test.event.options[0].label+="!"
			"id":test.event.options[0].id="row-99"
			"text":test.event.options[0].text+="!"
			"order":test.event.options.reverse()
			"enable":test.event.options[0].enabled=not test.event.options[0].enabled
			"step":test.event.step="invalid"
			"dispatch":test.resume.step.args.cases=[]
			"owner":test.resume.owner="side"
			"prompt":test.event.prompt="!"
		if session._valid_main_menu(test,step):
			fail(ref.scene,"tamper "+key)
		else:
			note("OT rejected")
	if live_epoch!=session._flow._epoch or live_epochs!=session._flow._epochs or live_reached!=session._flow._reached:
		fail(ref.scene,"changed live progress")

func run() -> void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/runtime/light/"):
		quit(2)
		return
	if not session._prepare() or not session._prepare_np_r10():
		quit(3)
		return
	var list:=Book._read("choices.json",Pin.CHOICES_SHA,"wingless-choices/1")
	var prelude: Dictionary=JSON.parse_string(FileAccess.get_file_as_string(Data.root().get_base_dir().path_join("prelude-source/integration/full-pack/manifest.json")))
	for group: String in list.groups:
		var source:=group.get_slice(":",0)
		var scene:=group.get_slice("@",0).trim_prefix(source+":")
		var id:=group.get_slice("@",1)
		var ref := {"source":source,"scene":scene,"step":id}
		note(source)
		var doc:Dictionary
		if source=="Prelude":
			var path:=Data.root().get_base_dir().path_join("prelude-source/integration/full-pack/scenes/"+scene+".json")
			doc=JSON.parse_string(FileAccess.get_file_as_string(path))
		else:
			doc=session._load_target_scene(ref,false,false,Session.NP_R10_SHA if source=="NP" else "")
		if source=="OTA":
			match_ota(scene, group, doc)
			continue
		var step: Dictionary={}
		for item:Dictionary in doc.get("steps",[]):
			if item.id==id:
				step=item
		if step.is_empty():
			fail(scene,"step "+id)
			continue
		if source=="OT":
			validate_ot(ref,step,doc)
		if source=="OTR":
			var bm: Dictionary=session.cleared_chapter_selection("OTR:s03c_01d2.tob","cleared").bookmark.runtime
			var state: Dictionary=bm.state.duplicate(true)
			state.otr.erase("r_01d")
			state.otr.flags["752"]=0
			state.otr.flags["582"]=0
			var plan: Dictionary=session._ot_host._original_01d_menu(ref,step,state,bm.epoch,str(bm.visit_counter-1))
			step={"options":plan.get("options",[])}
		var options: Array=step.get("options",step.get("np_choice_rows",step.get("args",{}).get("options",[]))).duplicate(true)
		var source_ids := options.map(func(row):return row.id)
		var event := {"reference":ref,"options":options}
		var menu:=Book.menu(group)
		if not Book.localize_menu(event):
			fail(scene,"identity "+id+" "+str(source_ids)+" "+str(step.keys()))
			continue
		if options.map(func(row):return row.id)!=source_ids:
			fail(scene,"id changed")
		for option:Dictionary in options:
			if menu.options.get(option.id)!=option.text:
				fail(scene,"text")
		event.options.pop_back()
		if Book.localize_menu(event):
			fail(scene,"missing row")
			continue
		note("other guards")
	print("RESULT ",JSON.stringify({"counts":counts,"errors":errors}))
	quit(0 if errors.is_empty() and counts.get("voiced")==2 and counts.get("current")==20 and counts.get("OT both versions")==24 and counts.get("OT rejected")==216 else 4)
