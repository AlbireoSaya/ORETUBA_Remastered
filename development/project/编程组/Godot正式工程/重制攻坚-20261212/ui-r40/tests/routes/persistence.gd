extends RefCounted
func run(_tree):
	if not OS.get_user_data_dir().replace("\\","/").contains("/r40native/routes/"):
		return {"ok":false,"reason":"isolated application root required"}
	var state=load("res://formal/flow_guide_state.gd")
	var nav=load("res://formal/navigation.gd").new()
	var store=state.new()
	store.bind(nav._history)
	var pick="asuka" if store.hero!="asuka" else "ai"
	var checks={"select":store.select(pick)}
	store.advance(2)
	checks.fold=store.fold("kyo","middle")
	var other=state.new()
	other.bind(nav._history)
	checks.restored=other.hero==pick and other.phase==2 and other.display_mode("kyo","main")=="middle"
	checks.extra=other.display_mode("prelude","main")=="none" and other.display_mode("kyo","extra")=="none"
	var foreign=state.new()
	foreign.domain="cleared"
	checks.isolated=not foreign.select("naru") and foreign._latest().is_empty()
	checks.stale=other.select("") and not store.select("kyo")
	var latest=state.new()
	latest.bind(nav._history)
	checks.reset=latest.hero=="" and latest.phase==2 and latest.display_mode("kyo","main")=="middle"
	print("state ",latest._latest())
	nav.free()
	return {"ok":not checks.values().has(false),"checks":checks}
