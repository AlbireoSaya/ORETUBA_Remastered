extends RefCounted
## Restore an actual archive-shaped entry, then pass only verified route evidence.
func run(_tree):
	if not OS.get_user_data_dir().replace("\\","/").contains("/r40native/routes/appdata-legacy/"):return {"ok":false,"reason":"isolated runner required"}
	var data=load("res://formal/data_paths.gd")
	var session=load("res://formal/session.gd").new()
	if not session._prepare():return {}
	var guide=load("res://formal/flow_guide_recommendation.gd").new()
	var history=load("res://formal/navigation_history.gd").new()
	var atlas=load("res://formal/flow_route_atlas.gd").new()
	var state=load("res://formal/flow_guide_state.gd").new()
	var catalog=data.flow_dir().path_join("route-atlas-r01.json")
	if not history.configure(data.flow_dir(),Callable(),data.flow_dir().path_join("chapter-directory-r01.json")):return {}
	if not atlas.load_file(catalog,history._chapter_directory.chapters,history.pages) or not guide.configure_path(catalog):return {}
	var ticket=session.cleared_chapter_selection(state.JOINT,"cleared")
	var current=session.restore(ticket.bookmark.runtime,true,false)
	var plan=session.prepare_guide_route(atlas,guide,"asuka",{})
	var joint={}
	for proof in plan.proofs:
		if proof.group==state.JOINT+"@native-choice-21940":joint=proof
	var checks={}
	state.domain=history.progress_mode
	history.begin_epoch(current.epoch)
	state.inherit_history(history)
	checks.empty=state.phase==0
	checks.accepted=history.note_visit(current.epoch,current.reference,ticket.bookmark)
	state.inherit_history(history)
	checks.entry=state.phase==1
	checks.unrelated=not history.note_transition("wrong-visit",joint.edge_id,state.JOINT,joint.target)
	state.inherit_history(history)
	checks.no_other=state.phase==1
	checks.observed=history.note_transition(current.epoch,joint.edge_id,state.JOINT,joint.target)
	state.inherit_history(history)
	checks.complete=state.phase==2 and state.display_mode("asuka","main")=="folded"
	var other=load("res://formal/flow_guide_state.gd").new()
	other.domain="cleared"
	other.inherit_history(history)
	checks.isolated=other.phase==0
	return {"ok":not checks.values().has(false),"checks":checks,"edge":joint.edge_id}
