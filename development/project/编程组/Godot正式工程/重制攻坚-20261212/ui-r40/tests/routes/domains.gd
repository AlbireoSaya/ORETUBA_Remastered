extends RefCounted
## Two-process smoke test for the real domain selector, leases and guide file.
func run(_tree):
	if not OS.get_user_data_dir().replace("\\","/").contains("/r40native/routes/appdata-domains/"):return {"ok":false,"reason":"isolated runner required"}
	var write=OS.get_environment("ROUTE_INIT")=="1"
	var Domain=load("res://formal/progress_domain.gd")
	var Storage=load("res://formal/player_storage.gd")
	var State=load("res://formal/flow_guide_state.gd")
	var History=load("res://formal/navigation_history.gd")
	var checks={}
	var rows={}
	var initial=Domain.active_mode()
	checks.initial=initial==("personal" if write else "cleared")
	var targets=["personal","cleared","personal","cleared"] if write else ["cleared","personal","cleared","personal"]
	var serial=0
	for mode in targets:
		serial+=1
		if mode!=Domain.active_mode():
			var ticket=Storage.prepare_mode_switch(mode)
			if ticket.is_empty() or not Storage.commit_mode_switch(ticket):
				return {"ok":false,"reason":"domain switch failed","pass":serial}
		var h=History.new()
		var state=State.new()
		state.bind(h)
		var hero="kyo" if mode=="personal" else "misaki"
		var fold="expanded" if mode=="personal" else "middle"
		if write and serial<3:
			checks["write_"+mode]=state.select(hero)
			state.advance(1)
			checks["reached_"+mode]=state.phase==1 and state.display_mode("common","main")=="none"
			state.advance(2)
			checks["complete_"+mode]=state.phase==2 and state.fold("asuka",fold)
		var row=state._latest()
		rows[str(serial)] = row
		checks[str(serial)+"_"+mode]=row.get("domain")==mode and state.domain==mode and state.hero==hero and state.phase==2 and state.display_mode("asuka","main")==fold and state.display_mode("kyo","main")=="folded" and state.display_mode("asuka","extra")=="none"
	var result={"ok":not checks.values().has(false),"checks":checks,"rows":rows,"pid":OS.get_process_id()}
	var output="res://domains-"+("write" if write else "reopened")+".json"
	var file=FileAccess.open(output,FileAccess.WRITE)
	file.store_string(JSON.stringify(result,"\t"))
	file.close()
	return result
