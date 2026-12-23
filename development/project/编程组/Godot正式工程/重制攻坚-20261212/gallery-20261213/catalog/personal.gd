extends SceneTree
## Exercise a normal, source-authenticated chapter return in a new personal profile,
## then the shared filter, favorites and replay. Never seed or merge donor progress.
const Player=preload("res://formal/player.tscn")
const ID:="recall:OT:s03_24.sob"
var p
var g
var data:={}
var ready_to_return:=false

func _initialize() -> void:call_deferred("_run")

func end(reason:String) -> void:
	data["result"]=reason
	print("PERSONAL ",JSON.stringify(data))
	if p!=null:
		p.queue_free()
		await process_frame
		await process_frame
	quit(0 if reason=="ok" else 5)

func gate() -> int:
	return int(p._session.profile().get("ot_flags",{}).get("681",0))

func observe(receipt:Dictionary) -> void:
	var args:Dictionary=p._state.get("action",{}).get("args",{})
	if args.get("service")=="ot-gallery-replay-return":
		data["return"]=[args.ret_pc,args.parent_resume,receipt.status]
	if args.get("service")=="ot-main-reset":
		data["ordinary_reset"]=receipt.get("status","")
		ready_to_return=true

func advance() -> void:
	if p._h12_chapter.visible:
		var key:=InputEventKey.new()
		key.keycode=KEY_ENTER
		key.pressed=true
		p._input(key)
		key.pressed=false
		p._input(key)
	elif p._state.get("kind")=="line":
		p._advance()

func run_scene(recall:bool) -> void:
	var steps:=[]
	var until:=Time.get_ticks_msec()+60000
	while p._playing and Time.get_ticks_msec()<until:
		var state:Dictionary=p._state
		if state.get("kind")=="line":
			var ref:Dictionary=p._reference(state)
			if ref.scene!="s03_24.sob":break
			if steps.is_empty() or steps.back()!=ref.step:steps.append(ref.step)
		elif state.get("kind") in ["end","choice","blocked","gallery","title"]:
			data["stop"]=state.get("reason",state.kind)
			break
		if not recall and ready_to_return:break
		advance()
		await process_frame
	for n in 5:await process_frame
	data["replay_steps" if recall else "ordinary_steps"]=steps

func button_at(pos:Vector2):
	for child in g._content.get_children():
		if child is Button and child.visible and not child.is_queued_for_deletion() and child.get_rect().has_point(pos):return child
	return null

func _run() -> void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace(String.chr(92),"/").contains("/翼重制攻坚-20261212/E5/catalog/light/"):
		quit(8)
		return
	Engine.max_fps=150
	Engine.time_scale=12.0
	var until:=Time.get_ticks_msec()+90000
	p=Player.instantiate()
	root.add_child(p)
	current_scene=p
	while not p._title_data_initialized and Time.get_ticks_msec()<until:await process_frame
	if not p._available or not p._ensure_full_presentation():
		await end("initialization")
		return
	data["domain"]=p.Storage.active_mode()
	data["before"]=gate()
	if data.domain!="personal" or data.before!=0:
		await end("profile")
		return
	g=p._ui.gallery
	p.presentation_completed.connect(observe)
	var sel:Dictionary=p._session.cleared_chapter_selection("OT:s03_24.sob","cleared")
	data["ticket"]=sel.get("kind","")
	if not sel.get("available",false) or data.ticket!="bookmark":
		await end("missing_ticket")
		return
	var result:Dictionary=p._restore_cleared_chapter(sel,false)
	data["after_restore"]=gate()
	if not result.ok or gate()!=0:
		await end("restore")
		return
	await run_scene(false)
	data["after_ordinary"]=gate()
	if gate()!=1 or data.ordinary_steps.size()!=24:
		await end("ordinary")
		return
	p._flow_route_page=""
	p._show_title()
	await process_frame
	p._open_overlay(g)
	g._tab_click("recall")
	await process_frame
	var other=button_at(Vector2(1120,790))
	if other==null:
		await end("filter")
		return
	other.pressed.emit()
	await process_frame
	var card=button_at(Vector2(507,245))
	if card==null or card.accessibility_name!="奈落往事" or g._view().filter!="other" or g.recall_entry(ID).is_empty():
		await end("unlocked_card")
		return
	var prior:Dictionary=p._session.profile().duplicate(true)
	card.pressed.emit()
	var modal=p.get_node_or_null("SystemSheet")
	if modal==null:
		await end("confirmation")
		return
	modal.accept.pressed.emit()
	await process_frame
	await run_scene(true)
	data["after_replay"]=gate()
	data["profile_equal"]=prior==p._session.profile()
	data["tab"]=g._tab
	data["view"]=g._view()
	data["card_focus"]=root.gui_get_focus_owner()==button_at(Vector2(507,245))
	if data.get("return")!=[5724,1364,"ended"] or not data.profile_equal or gate()!=1 or p._playing or not g.visible or data.replay_steps!=data.ordinary_steps or data.tab!="recall" or data.view.filter!="other" or data.view.page!=0 or data.view.picked!=ID:
		await end("replay")
		return
	await end("ok")
