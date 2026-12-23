extends RefCounted
## Exercises the unmodified flow UI through the same Window input helpers.
## Nothing in this test opens a gallery entry, saves story images or edits a game state.
const START := "OT:s01_01a.sob"
var p
var g
var br
var flow
var requested:String
var stamps:Array=[]
var trace_label:=""
var returned_to_title:=false
var entered_chapter:=false

func _init(probe) -> void:
	p=probe
	g=p.game
	br=p.bridge
	flow=g._navigation._flow_screen
	requested=p.painting() if p.grouped!=null else p.spec.title

func stamp() -> Dictionary:
	var service=br.get_node_or_null("title")
	var b:Dictionary=br.snapshot()
	var t:Dictionary=service.snapshot() if is_instance_valid(service) else {}
	return {"frame":p.frames,"ms":p.elapsed(),"signal_title":returned_to_title,"story":g._playing,"flow":on_map(),
		"phase":trace_label,"id":p.painting(),"profile":p.mode(),"busy":g._progress_modes.busy,
		"clock":t.get("clock",0.0),"blocked":t.get("paused",false),"pending":t.get("pending",false),
		"scope":b.scope,"title_id":b.title_id,"paused":b.paused,"active":b.active.title,"generation":b.generation}

func trace() -> void:
	if trace_label.is_empty() or p.done:return
	stamps.append(stamp())

func state_changed(state:Dictionary) -> void:
	if not entered_chapter or state.get("kind")!="title":return
	returned_to_title=true
	p.data.flow_transition=stamp()

func on_map() -> bool:
	return g._overlay==g._navigation and flow.is_open() and not g._playing

func frozen(tag:String,preparing:=false) -> bool:
	trace_label=tag
	await p.wait_s(.21)
	p.snapshot(tag+"_open")
	var before:=stamp()
	for i in 6:await RenderingServer.frame_post_draw
	var after:=stamp()
	p.snapshot(tag+"_hold")
	trace_label=tag+"_held_end"
	var ok:=true
	for row:Dictionary in [before,after]:
		ok=ok and row.scope=="title" and row.paused and row.blocked and row.active==0 and row.title_id==requested
		ok=ok and (row.id==requested or (preparing and row.id.is_empty() and row.pending))
	return p.check("stopped_"+tag,ok and before.generation==after.generation and is_equal_approx(float(before.clock),float(after.clock)))

func resume(tag:String,last:Dictionary) -> bool:
	trace_label=tag+"_release"
	if not p.check("exit_"+tag,await p.until(p.menu,4000)):return false
	var start:=stamp()
	p.check("resume_position_"+tag,start.id==requested and start.active==1 and not start.paused and not start.blocked and
		last.generation==start.generation and float(start.clock)>=float(last.clock) and float(start.clock)-float(last.clock)<=.31)
	return await p.visual_title(requested,"resume_"+tag)

func direct() -> bool:
	p.current_target="direct_map"
	if not await p.visual_title(requested,"before_flow"):return false
	trace_label="direct_enter"
	await p.press(p.nav(4))
	if not p.check("map_enter",await p.until(on_map,9000)):return false
	await frozen("direct_flow")
	var last:=stamp()
	await p.press(flow.get_node("ReturnButton"))
	return await resume("direct_flow",last)

func other_overlays() -> bool:
	p.current_target="flow_slots"
	trace_label="slots_enter"
	await p.press(p.nav(3))
	if not p.check("slots_enter",await p.until(func()->bool:return g._overlay==g._slots and g._slots.is_visible_in_tree())):return false
	await frozen("slots")
	var last:=stamp()
	await p.key(KEY_ESCAPE)
	if not await resume("slots",last):return false
	p.current_target="flow_settings"
	trace_label="settings_enter"
	if not await p.open_settings("flow_settings"):return false
	await frozen("flow_settings")
	last=stamp()
	await p.key(KEY_ESCAPE)
	if not await resume("flow_settings",last):return false
	p.current_target="flow_confirm"
	if not p.check("quit_asks",g._ui.values.get("ask_quit",true)==true):return false
	trace_label="confirm_enter"
	await p.press(p.nav(7))
	if not p.check("confirm_enter",await p.until(func()->bool:return g._confirm.visible or p.sheet()!=null)):return false
	await frozen("flow_confirm")
	last=stamp()
	if p.sheet()!=null:
		await p.press(p.sheet().cancel)
	else:
		if not p.check("confirm_control",g._confirm is ColorRect and g._confirm.get_window()==p.get_window()):return false
		await p.key(KEY_ESCAPE)
	if not await resume("flow_confirm",last):return false
	# The merged run visits the gallery only with the single permitted personal flag.
	if p.grouped!=null:return true
	p.current_target="flow_gallery"
	trace_label="gallery_enter"
	await p.press(p.nav(5))
	if not p.check("entered_gallery",await p.until(func()->bool:return g._overlay==g._ui.gallery and g._ui.gallery.is_visible_in_tree(),8000)):return false
	await p.wait_s(.34)
	p.snapshot("gallery_cover")
	var b:Dictionary=br.snapshot()
	p.check("gallery_detach",b.scope=="gallery" and b.active.title==0 and b.title_id.is_empty() and p.painting().is_empty())
	p.current_target="gallery_help"
	trace_label="gallery_help"
	await p.key(KEY_F1)
	if not p.check("gallery_help_open",await p.until(func()->bool:return p.sheet()!=null and p.sheet().is_visible_in_tree())):return false
	await p.wait_s(.24)
	var help:Dictionary=br.snapshot()
	p.snapshot("gallery_help")
	p.check("gallery_help_paused",g._overlay==g._ui.gallery and help.paused and help.scope=="gallery" and help.active.title==0 and
		help.generation==b.generation and p.sheet().card.get_node("Caption").text=="操作帮助" and p.painting().is_empty())
	await p.key(KEY_ESCAPE)
	if not p.check("gallery_help_closed",await p.until(func()->bool:return p.sheet()==null and g._overlay==g._ui.gallery)):return false
	await p.wait_s(.25)
	var back:Dictionary=br.snapshot()
	p.snapshot("gallery_after_help")
	p.check("gallery_scope_preserved",back.scope=="gallery" and not back.paused and back.active.title==0 and back.generation==b.generation and
		back.title_id.is_empty() and p.painting().is_empty() and g._ui.gallery.is_visible_in_tree())
	await p.key(KEY_ESCAPE)
	if not p.check("left_gallery",await p.until(p.menu,4000)):return false
	return await p.visual_title(requested,"gallery_rebuilt")

func move_to_first() -> String:
	if flow._active_page!="common":await p.press(flow.get_node("Route_common"))
	await p.wait_s(.55)
	var canvas=flow._canvas
	for key:String in canvas._slot_order:
		var card:Dictionary=canvas._slots[key].data
		if card.get("node_id","")!=START:continue
		if card.locked or card.get("age_locked",false):return ""
		if not (card.get("cleared_catalog",false) or card.get("can_jump",false) or card.has("entry_id")):return ""
		var rect:Rect2=canvas.slot_rect(key)
		p.data.flow_start={"node_id":card.node_id,"slot":key,"box":str(rect),"page":flow._active_page}
		if not Rect2(Vector2.ZERO,canvas.size).has_point(rect.get_center()):return ""
		if canvas._hit_target(rect.get_center())!=[key,"card"]:return ""
		await p.click(canvas.get_global_transform()*rect.get_center())
		return key
	return ""

func delayed() -> bool:
	p.mark_exit("map_open")
	p.current_target="delayed_map"
	trace_label="second_enter"
	await p.press(p.nav(4))
	if not p.check("flow_before",await p.until(on_map,8000)):return false
	if not p.check("chapter_safe",g.all_ages_enabled() and p.mode()=="cleared" and not g.age_chapter_locked(START) and g.chapter_offer(START).get("available",false)):return false
	p.mark_exit("map_select")
	var slot:=await move_to_first()
	if not p.check("flow_slot",not slot.is_empty() and await p.until(func()->bool:return g._navigation.has_confirmation() and g._navigation._pending_chapter==START)):return false
	trace_label="chapter_launch"
	p.mark_exit("chapter_accept")
	p.expect_story=true
	await p.press(g._navigation._accept)
	if not p.check("chapter_active",await p.until(func()->bool:return g._playing and g._overlay==null and g._flow_route_page=="common",12000)):return false
	entered_chapter=true
	var expires:int=p.elapsed()+16000
	while p.elapsed()<expires and g._playing and (g._state.get("kind")!="line" or g._h12_chapter.visible):
		if g._h12_chapter.visible:await p.key(KEY_SPACE)
		else:await p.get_tree().process_frame
	var ref:Dictionary=g._reference(g._state)
	p.data.flow_reference=[ref.get("source"),ref.get("scene"),ref.get("step")]
	if not p.check("chapter_first",g._playing and g._state.get("kind")=="line" and p.painting().is_empty() and ref.get("source")=="OT" and ref.get("scene")=="s01_01a.sob" and not g._h12_chapter.visible):return false
	p.snapshot("chapter")
	p.mark_exit("chapter_return")
	trace_label="delayed_return"
	await p.press(g._ui.actions._buttons[10])
	if not await p.accept_confirmation("flow_back"):return false
	if not p.check("flow_reopen",await p.until(func()->bool:return returned_to_title and on_map() and flow._active_page=="common",12000)):return false
	p.expect_story=false
	p.mark_exit("map_reopened")
	await frozen("delayed_flow",true)
	await p.press(flow.get_node("ReturnButton"))
	if not p.check("exit_delayed",await p.until(p.menu,4000)):return false
	if not await p.visual_title(requested,"flow_return_resumed"):return false
	trace_label="revocation_enter"
	p.mark_exit("map_revoke")
	await p.press(p.nav(4))
	if not p.check("flow_revoke",await p.until(on_map,8000)):return false
	await frozen("before_revoke")
	await p.press(flow.get_node("ProgressMode"))
	if not p.check("flow_revoke_modal",await p.until(func()->bool:return flow._sheets.visible and flow._sheets.sheet.has_node("Accept"))):return false
	if not g.progress_mode_changed.is_connected(p.switch_signal):g.progress_mode_changed.connect(p.switch_signal)
	var before_signals:int=p.signal_busy
	var before_frames:int=p.busy_frames
	trace_label="revoking"
	p.switch_watch=true
	p.mark_exit("revoke_accept")
	await p.press(flow._sheets.sheet.get_node("Accept"))
	var reopened:bool=await p.until(func()->bool:return not g._progress_modes.busy and p.mode()=="personal" and on_map(),22000)
	p.switch_watch=false
	p.snapshot("revoked_map")
	p.mark_exit("map_personal")
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	if not p.check("revoked_covered",reopened and p.signal_busy==before_signals+1 and p.busy_frames>before_frames and p.painting().is_empty() and br.snapshot().title_id=="" and p.bridge_source.title_choices(g).is_empty()):return false
	await p.press(flow.get_node("ReturnButton"))
	if not await p.visual_title("auto","revoked_title"):return false
	return p.check("revoked",p.mode()=="personal" and p.game._ui.values.motion_title==(p.spec.title if p.grouped!=null else "auto"))

func run_tail() -> bool:
	RenderingServer.frame_post_draw.connect(trace)
	g.state_changed.connect(state_changed)
	var ok:=await delayed()
	RenderingServer.frame_post_draw.disconnect(trace)
	g.state_changed.disconnect(state_changed)
	p.data.flow_trace=stamps
	return ok

func run(full:bool) -> bool:
	RenderingServer.frame_post_draw.connect(trace)
	g.state_changed.connect(state_changed)
	var ok:=await direct()
	if ok:
		if full and p.grouped!=null:
			ok=await other_overlays()
			if ok:ok=await delayed()
		elif full:ok=await delayed()
		else:ok=await other_overlays()
	RenderingServer.frame_post_draw.disconnect(trace)
	g.state_changed.disconnect(state_changed)
	p.data.flow_trace=stamps
	return ok
