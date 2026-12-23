extends RefCounted
## Source-only integration. No player scene, fabricated route nodes or gallery images.
func run(tree):
	if not OS.get_user_data_dir().replace("\\","/").contains("/r40native/routes/appdata-module/"):
		return {"ok":false,"reason":"isolated runner required"}
	var paths=load("res://formal/data_paths.gd")
	var nav=load("res://formal/navigation.gd").new()
	tree.root.add_child(nav)
	var session=load("res://formal/session.gd").new()
	if not session._prepare():return {}
	session.load_profile({"ot_flags":{"1":1,"2":1,"3":1}})
	var ticket=session.cleared_chapter_selection("OT:s01_04l.sob","cleared")
	var profile=ticket.bookmark.runtime.state.ot.flags
	nav._cleared_active=func():return true
	nav._chapter_offer=func(_id):return {"available":true}
	nav.bind_flow_guide_context(func():return profile)
	nav.bind_flow_guide_gallery(func():return {},func():return "personal",func(_id):return false)
	if not nav.configure(paths.flow_dir(),paths.root(),Callable(),null,paths.flow_dir().path_join("chapter-directory-r01.json")):
		nav.free()
		return {"ok":false,"reason":"chapter catalog"}
	nav.begin_epoch("module")
	var checks={}
	var evidence={}
	nav.open_flow("common")
	var screen=nav._flow_screen
	var sheets=screen._sheets
	var atlas=nav._route_atlas
	checks.pages=screen._route_names.size()==9 and screen._canvas._slot_order.size()==174
	checks.guide=nav._load_guide_target("asuka")
	screen.refresh_page()
	await tree.process_frame
	var slot="common/main/OT:s01_04l.sob"
	var marks=[]
	if screen._canvas._slots.has(slot):
		for row in screen._canvas._slots[slot].data.get("choice_options",[]):
			marks.append([row.id,row.guide_kind,row.get("recommended",false)])
	evidence.marks=marks
	checks.both=marks.has(["row-1","cg",true])
	var s={"source":"OT","scene":"s01_04l.sob","step":"native-choice-19192","options":[{"id":"row-1","enabled":true}]}
	nav.set_current_reference(s)
	var flag=screen.h12_option_flags(s,0)
	evidence.live_flags=flag
	checks.live_marks=flag.recommended and flag.guide_kind=="cg"
	nav.clear_current_reference()
	sheets.guide()
	await tree.process_frame
	checks.wheel=sheets.mode=="Guide" and sheets._ring_buttons.size()==8
	sheets.dismiss()
	sheets.quick()
	checks.quick=sheets.mode=="QuickEntry" and not sheets.sheet.get_node("Entry_kyo").disabled
	sheets.dismiss()
	sheets.directory(false,true)
	evidence.catalog=sheets._list.get_child_count()
	for alias in ["有大家的声援",nav._history.chapter_title(nav.guide_state.JOINT)]:
		sheets._filter(alias)
		var count=0
		for b in sheets._list.get_children():
			if b.visible and b.get_meta("node_id")==nav.guide_state.JOINT:count+=1
		checks["find_"+alias]=count==1
	sheets.dismiss()
	var option=screen._canvas._slots[slot].data.choice_options[1]
	sheets.branch(slot)
	await tree.process_frame
	sheets._commit_trial(slot,option)
	checks.trial=sheets.sheet.has_node("ResetTrial") and nav.actual_route_rows().is_empty()
	sheets._undo(slot)
	checks.undo=not sheets.sheet.has_node("ResetTrial") and nav.actual_route_rows().is_empty()
	sheets.dismiss()
	nav.guide_state.advance(2)
	var spans={}
	for page in screen.ROUTES:
		if page!="prelude":nav.guide_state.fold(page,"folded")
		var success=screen._show_page(page)
		var fold=screen._book.boundary(page,"main")
		var can=screen._canvas
		spans[page]={"cut":fold.get("cut"),"entry":fold.get("start"),"bridge":fold.get("bridge"),"visible":can._slot_order.size()}
		var congruent=true
		if page=="prelude":
			congruent=screen._show_mode=="none" and not can._slots.has("folded-common")
		else:
			congruent=screen._show_mode=="folded" and can._slots.has("folded-common")
			if page=="kyo":
				congruent=congruent and can._slots.has("kyo/main/OT:s01_14g1.sob") and can._slots.has("kyo/main/OT:s01_14g2.sob")
			if page!="common":
				var node=atlas._entry_nodes[page]
				congruent=congruent and can._slot_order[1]==page+"/main/"+node
				nav._current=node
				checks["stops_"+page]=not nav.can_apply_guide("asuka")
				nav.clear_current_reference()
			if fold.bridge>0:
				var old_count=can._slot_order.size()
				screen._toggle_middle()
				congruent=congruent and screen._show_mode=="middle" and can._slot_order.size()==old_count+fold.bridge
			var target=atlas._views[page].placements[0].node_id
			congruent=congruent and screen.browse_chapter(page,target) and screen._show_mode=="expanded"
		checks["geometry_"+page]=success and congruent
		await tree.process_frame
	evidence.spans=spans
	var joint_id:String=nav.guide_state.JOINT
	var folded_slot:String="common/main/"+joint_id
	nav.guide_state.fold("common","folded")
	screen._show_page("common","main")
	checks.concealed=screen._show_mode=="folded" and not screen._canvas._slots.has(folded_slot)
	var history_before:Dictionary=nav._history._visits.duplicate(true)
	sheets.directory(false,false)
	sheets._filter(nav._history.chapter_title(joint_id))
	for item in sheets._list.get_children():
		if item.visible and item.get_meta("node_id")==joint_id:
			item.pressed.emit()
			break
	await tree.process_frame
	checks.find_concealed=screen._show_mode=="expanded" and screen._canvas.located==folded_slot and screen._canvas._slots.has(folded_slot)
	checks.browse_only=not sheets.visible and nav._history._visits==history_before and nav.actual_route_rows().is_empty()
	nav._age_chapter_check=func(node):return node==joint_id
	sheets.directory(false,true)
	sheets._filter(nav._history.chapter_title(joint_id))
	checks.age_catalog=not sheets._list.get_children().any(func(item):return item.get_meta("node_id")==joint_id)
	sheets.dismiss()
	nav._age_chapter_check=Callable()
	var first=session.prepare_guide_route(atlas,nav._guide,"asuka",{})
	if not first.ok or not nav.validate_route_choices(first.proofs):
		nav.free()
		return {"ok":false,"reason":"prepare rollback anchor"}
	var joint=ticket
	var old=session.restore(joint.bookmark.runtime,true,false)
	nav.begin_epoch(old.epoch)
	nav.set_current_reference(old)
	nav.commit_route_choices(first.proofs.slice(5,9),"unrelated")
	nav.commit_route_choices(first.proofs.slice(0,3),old.epoch)
	var before=session.snapshot()
	var captured=nav.guide_rollback_prefix(before)
	var hints=nav._flow_guide_recommendations("asuka",true).duplicate(true)
	var invalid=first.row.bookmark.runtime.duplicate(true)
	invalid.schema="invalid-in-test"
	var refusal=session.restore(invalid,true,false)
	var prior=session.restore(before)
	nav.resume_guide_prefix(captured,before,prior)
	nav.begin_epoch(prior.epoch)
	nav.set_current_reference(prior)
	var after=nav.guide_rollback_prefix(session.snapshot())
	checks.rollback=old.kind=="line" and prior.kind=="line" and before.epoch!=prior.epoch and refusal.kind=="blocked" and captured==after and captured.size()==3
	checks.no_old=nav.actual_route_rows().size()==7 and nav._choice_proof.latest_scope([first.proofs[5].group])=="unrelated"
	checks.hints=not hints.is_empty() and hints==nav._flow_guide_recommendations("asuka",true)
	evidence.rollback={"scope_live":captured,"prior":old.epoch,"restored":prior.epoch,"hints":hints,"new_scope":after,"historical":nav.actual_route_rows()}
	nav.close()
	nav.free()
	var result={"ok":not checks.values().has(false),"checks":checks}
	var file=FileAccess.open("res://module.json",FileAccess.WRITE)
	file.store_string(JSON.stringify({"result":result,"evidence":evidence},"\t"))
	file.close()
	return result
