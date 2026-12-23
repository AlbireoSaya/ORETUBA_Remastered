extends RefCounted
## Runner mounts the original PCK with project/ as a source overlay.
func run(_tree):
	var d=load("res://formal/data_paths.gd")
	var nav=load("res://formal/navigation.gd").new()
	var guide=load("res://formal/flow_guide_recommendation.gd").new()
	var atlas=load("res://formal/flow_route_atlas.gd").new()
	var path=d.flow_dir().path_join("route-atlas-r01.json")
	if not nav._history.configure(d.flow_dir(),Callable(),d.flow_dir().path_join("chapter-directory-r01.json")):return {}
	nav._choice_proof.configure(nav._history,d.root(),d.flow_dir())
	if not atlas.load_file(path,nav._history._chapter_directory.chapters,nav._history.pages) or not guide.configure_path(path):return {}
	nav._route_atlas=atlas
	nav._guide=guide
	nav.guide_state.bind(nav._history)
	var results={}
	var session=load("res://formal/session.gd").new()
	if not session._prepare():return {}
	var failures=0
	for root in guide._root_by_flags:
		var allowed=bool(guide._endings[guide._root_by_flags[root]]&(1<<guide._routes.find("kobato")))
		results["kobato_"+root]=allowed==(root in ["1110","1111"])
		if not allowed:
			session.load_profile({"ot_flags":{"1":int(root[0]),"2":int(root[1]),"3":int(root[2])}})
			var prior=session.profile().duplicate(true)
			var before=nav.actual_route_rows()
			var failed=session.prepare_guide_route(atlas,guide,"kobato",before)
			failures+=int(not failed.ok and not failed.message.is_empty() and session.profile()==prior and nav.actual_route_rows()==before)
	results.kobato_fail_safe=failures==7
	var proof={}
	for source in ["personal","cleared"]:
		for hero in atlas._entry_nodes:
			var start=Time.get_ticks_msec()
			var profile={"ot_flags":{"1":1,"2":1,"3":1}} if hero=="kobato" else {}
			if source=="cleared":
				profile=load("res://formal/cleared_progress.gd").apply_to({})
			session.load_profile(profile)
			var before=session.profile().duplicate(true)
			var plan=session.prepare_guide_route(atlas,guide,hero,nav.actual_route_rows())
			var key=source+"_"+hero
			var success=plan.ok and session.profile()==before and nav.validate_route_choices(plan.proofs)
			if success:
				var restored=session.restore(plan.row.bookmark.runtime,true,false,plan.id if hero=="ai" else "")
				nav.commit_route_choices(plan.proofs,restored.epoch)
				success=restored.get("kind")==("action" if hero=="ai" else "line") and restored.scene==plan.id.get_slice(":",1)
				for k in plan.choices:
					success=success and nav._choice_proof.scoped_selected_row(k,restored.epoch)==plan.choices[k]
				var current=session.profile()
				for group in ["ot_flags","otr_flags","otv_flags","route_endings"]:
					success=success and current.get(group,{})==before.get(group,{})
				proof[key]={"target":plan.id,"scene":restored.get("scene"),"choices":plan.choices,"steps":plan.steps,"elapsed_ms":Time.get_ticks_msec()-start}
				print(key," ",restored.get("kind")," ",restored.get("scene")," ",plan.steps," edges, ",plan.choices.size()," choices, profile unchanged=",current==before)
			else:
				print("failed ",key," ",plan.get("message")," ",plan.get("evidence"))
			results[key]=success
	nav.free()
	var report={"ok":results.size()==24 and not results.values().has(false),"checks":results}
	if OS.get_user_data_dir().replace("\\","/").contains("/r40native/routes/"):
		var file=FileAccess.open("res://integrate.json",FileAccess.WRITE)
		file.store_string(JSON.stringify({"result":report,"proof":proof},"\t"))
		file.close()
	return report
