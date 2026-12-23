extends RefCounted
## Both builds use the same H12 ColorRect. Deliver the two real input paths to its owning Window.
const SOURCE:="res://formal/ui/h12_confirm.gd"
var p
var canceled:=0
var accepted:=0

func _init(probe) -> void:
	p=probe

func rejected() -> void:
	canceled+=1
	p.mark_exit("canceled_"+str(canceled))

func confirmed() -> void:
	accepted+=1
	p.mark_exit("unexpected_accept")

func setup_motion() -> bool:
	p.mark_exit("denied_login")
	if not await p.open_settings("first"):return false
	p.check_display("first")
	p.snapshot("display")
	await p.snap("display")
	if not p.verify_ui("initial",p.spec.quality,p.spec.title,true):return false
	if not await p.open_list("first"):return false
	if not await p.dismiss_list("initial","esc"):return false
	p.mark_exit("switch_cleared")
	p.game.progress_mode_changed.connect(p.switch_signal)
	if not await p.switch_domain("cleared","to_clear",true):return false
	if not await p.visual_title("auto","cleared"):return false
	if not await p.open_settings("start"):return false
	if not await p.quality("high","exit_high"):return false
	if not await p.open_list("clear_choose"):return false
	if not await p.select_from_list("asu21","clear_choose"):return false
	if not await p.close_settings("clear_choose"):return false
	p.mark_exit("prepare_asu21")
	return await p.visual_title("asu21","before_flow")

func test_cancel(method:String,count:int) -> bool:
	var tag:="quit_"+method
	var dialog=p.game._confirm
	p.current_target=tag
	p.mark_exit(tag+"_open")
	if not p.check(tag+"_root",p.menu() and p.game._ui.values.get("ask_quit",true) and dialog is ColorRect and
			dialog.get_window()==p.get_window() and dialog.get_script().resource_path==SOURCE):return false
	await p.press(p.nav(7))
	if not p.check(tag+"_prompt",await p.until(func()->bool:return dialog.is_visible_in_tree())):return false
	await p.wait_s(.22)
	var b:Button=dialog.get_cancel_button()
	if not p.check(tag+"_focus",p.sheet()==null and b==dialog.get_node("Card/Cancel") and b.has_focus() and
			not b.disabled and b.get_window()==p.get_window() and dialog.dialog_text=="退出游戏？"):return false
	p.snapshot(tag+"_hold")
	await p.snap(tag)
	for i in 6:await RenderingServer.frame_post_draw
	p.snapshot(tag+"_still")
	p.mark_exit(tag+"_input")
	if method=="key":await p.key(KEY_ESCAPE)
	else:await p.press(b)
	p.mark_exit(tag+"_sent")
	if not p.check(tag+"_return",await p.until(p.menu)):return false
	await p.wait_s(.27)
	p.snapshot(tag+"_back")
	await p.snap(tag+"_back")
	p.data.exit_counts=[canceled,accepted]
	if not p.check(tag+"_released",not dialog.visible and canceled==count and accepted==0 and
			not p.game._confirmation_task.is_valid() and p.nav(7).has_focus() and not p.game._playing):return false
	if not p.bridge_exempt:
		var held:Dictionary=p.data.states[-3]
		var still:Dictionary=p.data.states[-2]
		var back:Dictionary=p.data.states[-1]
		if not p.check(tag+"_clock",held.bridge.paused and still.bridge.paused and not back.bridge.paused and
				held.bridge.active.title==0 and still.bridge.active.title==0 and back.bridge.active.title==1 and
				held.painting=="asu21" and still.painting=="asu21" and back.painting=="asu21" and
				held.title.clock==still.title.clock and back.title.clock>still.title.clock and
				held.bridge.generation==back.bridge.generation):return false
	p.mark_exit(tag+"_back")
	return true

func run() -> bool:
	var dialog=p.game._confirm
	p.data.exit_host={"class":dialog.get_class(),"script":dialog.get_script().resource_path,
		"sha256":FileAccess.get_sha256(SOURCE),"same_window":dialog.get_window()==p.get_window()}
	if not p.bridge_exempt and not await setup_motion():return false
	if not p.check("exit_domain",p.mode()=="cleared" and p.menu() and p.get_window().size==Vector2i(1920,1080)):return false
	p.mark_exit("ready")
	await p.snap("quit_ready")
	dialog.canceled.connect(rejected)
	dialog.confirmed.connect(confirmed)
	var ok:=await test_cancel("key",1)
	if ok:ok=await test_cancel("click",2)
	dialog.canceled.disconnect(rejected)
	dialog.confirmed.disconnect(confirmed)
	if not ok or p.bridge_exempt:return ok
	var flow=load("res://flow_probe.gd").new(p)
	if not await flow.run_tail():return false
	p.data.domain_observed={"busy_signals":p.signal_busy,"busy_frames":p.busy_frames}
	p.mark_exit("denied_restored")
	if not await p.open_settings("denied_after"):return false
	if not p.verify_ui("denied_after",p.spec.quality,p.spec.title,true):return false
	if not await p.open_list("denied_after"):return false
	if not await p.dismiss_list("denied_after","right"):return false
	return await p.close_settings("denied_after")
