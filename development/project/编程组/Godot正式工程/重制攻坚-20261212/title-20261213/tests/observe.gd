extends Node
var out = OS.get_environment("I9_OUT").replace("\\","/").simplify_path()
var mode = OS.get_environment("I9_MODE")
var events
var checks = {}
var facts = {}
var p
var title



var end_run = false

func mark(tag, data={}):
	data.merge({"event":tag,"ms":Time.get_ticks_msec(),"frame":Engine.get_process_frames()})
	events.store_line(JSON.stringify(data))
	events.flush()

func check(tag,test):
	checks[tag]=test
	if not test: mark("FAIL",{"name":tag})

func _enter_tree():
	var user=OS.get_user_data_dir().replace("\\","/").simplify_path()
	if "/I9/tests/" not in out or user!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release"):
		get_tree().quit(9)
		return
	events=FileAccess.open(out.path_join("events.jsonl"),FileAccess.WRITE)
	mark("boot",{"user":user})
	get_tree().node_added.connect(added)
	RenderingServer.frame_post_draw.connect(drawn)
	run.call_deferred()

func added(n):
	if n.scene_file_path=="res://formal/title_startup.tscn":
		title=n.get_node("Title")
	if n.scene_file_path=="res://formal/player.tscn":
		p=n

func click(xy,button=MOUSE_BUTTON_LEFT):
	var motion=InputEventMouseMotion.new()
	motion.position=xy
	motion.global_position=xy
	get_tree().root.push_input(motion,true)
	for down in [true,false]:
		var e=InputEventMouseButton.new()
		e.position=xy
		e.global_position=xy
		e.button_index=button
		e.pressed=down
		get_tree().root.push_input(e,true)

func tap(node):
	click(node.get_global_transform_with_canvas()*(node.size*.5))

func step():
	if not is_instance_valid(p):return ""
	var ref=p._reference(p._state)
	return str(ref.get("scene",""))+"/"+str(ref.get("step",""))

const EXPECTED="我们没有翅膀 重制版 / 测试中"

func wait_ms(ms):
	await get_tree().create_timer(ms*.001).timeout

func drawn():
	if not facts.has("first_notice") and is_instance_valid(title) and title.is_node_ready() and title.startup_notice_active() and title.get_node("StartupNotice/Logo").is_visible_in_tree():
		facts.first_notice=Engine.get_process_frames()
		mark("first_notice",{"actual":get_tree().root.title})
		var f=FileAccess.open(out.path_join("phase.txt"),FileAccess.WRITE)
		f.store_string("notice_first_frame")
		f.close()
	if not end_run and Time.get_ticks_msec()>54000:
		check("timeout",false)
		finish()

func present(stage):
	await RenderingServer.frame_post_draw
	var phase=FileAccess.open(out.path_join("phase.txt"),FileAccess.WRITE)
	phase.store_string(stage)
	phase.close()
	mark("begin",{"stage":stage,"actual":get_tree().root.title,"step":step()})
	var until=Time.get_ticks_msec()+1200
	while Time.get_ticks_msec()<until and not FileAccess.file_exists(out.path_join(stage+".seen")):
		await get_tree().process_frame
	check(stage+"_sampled",FileAccess.file_exists(out.path_join(stage+".seen")))
	check(stage+"_title",get_tree().root.title==EXPECTED)
	mark("end",{"stage":stage,"actual":get_tree().root.title,"step":step()})
	phase=FileAccess.open(out.path_join("phase.txt"),FileAccess.WRITE)
	phase.store_string("between")
	phase.close()

func run():
	facts.config=ProjectSettings.get_setting("application/config/name")
	facts.profile=ProjectSettings.get_setting("application/config/custom_user_dir_name")
	check("config",facts.config==EXPECTED)
	check("profile",ProjectSettings.get_setting("application/config/use_custom_user_dir") and facts.profile=="Wingless/Candidate-20261212-RC02")
	while not is_instance_valid(title) or not title.is_node_ready():await get_tree().process_frame
	await wait_ms(450)
	check("startup",title.startup_notice_active() and title.get_node("StartupNotice/Logo").is_visible_in_tree())
	await present("splash")
	check("startup_still_active",title.startup_notice_active())
	while title.startup_notice_active() or not is_instance_valid(p) or not p.is_node_ready() or not p._title_data_initialized:await get_tree().process_frame
	await wait_ms(320)
	var start=p.get_node("Title/Artwork/Menu/Button1")
	check("title_visible",start.is_visible_in_tree() and not start.disabled and not p._playing)
	await present("title")
	tap(start)
	var last_skip=0
	while p._state.get("kind")!="line":
		if Time.get_ticks_msec()-last_skip>650 and p._presentation and p._presentation.movie_active():
			click(Vector2(420,360),MOUSE_BUTTON_RIGHT)
			last_skip=Time.get_ticks_msec()
		await get_tree().process_frame
	await wait_ms(1300)
	facts.first=step()
	check("body",p._playing and p._dialogue.is_visible_in_tree() and p._state.get("kind")=="line" and facts.first=="s01_01a.sob/line-13")
	await present("story")
	p._ui._story_action("退出")
	await wait_ms(350)
	check("exit_prompt",p._confirm.is_visible_in_tree() and p._confirm.dialog_text=="退出游戏？" and p._confirm.get_ok_button().is_visible_in_tree())
	if not checks.exit_prompt:finish();return
	await present("quit")
	finish()

func finish():
	if end_run:return
	end_run=true
	var f=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	var size=get_tree().root.size
	var ok=not checks.values().has(false)
	f.store_string(JSON.stringify({"user":OS.get_user_data_dir(),"ok":ok,"checks":checks,"facts":facts,"size":[size.x,size.y]},"  "))
	f.close()
	if checks.get("exit_prompt",false):
		mark("confirm_quit")
		tap(p._confirm.get_ok_button())
		await wait_ms(2200)
		mark("forced_quit_failure")
		get_tree().quit(8)
	else:get_tree().quit(7)

