extends SceneTree

var failures:Array[String] = []
var events:Array[String] = []
var checks:=0
var vp:=SubViewport.new()

func _initialize() -> void:
	run.call_deferred()

func check(ok:bool, label:String) -> void:
	checks+=1
	if not ok: failures.append(label)

func expect_jumps(ui, expected:bool, label:String) -> void:
	for b in ui._choice_jumps:
		check(b.is_visible_in_tree()==expected,label+"/"+str(b.name))

func move_to(pt:Vector2) -> void:
	var motion:=InputEventMouseMotion.new()
	motion.position=pt
	motion.global_position=pt
	vp.push_input(motion,true)

func click(b:Button) -> void:
	var pt:=b.get_global_rect().get_center()
	move_to(pt)
	for down in [true,false]:
		var event:=InputEventMouseButton.new()
		event.button_index=MOUSE_BUTTON_LEFT
		event.position=pt
		event.global_position=pt
		event.pressed=down
		vp.push_input(event,true)

func run() -> void:
	var args:=OS.get_cmdline_user_args()
	if not ProjectSettings.load_resource_pack(args[0]):
		quit(2)
		return
	var script=load(args[1])
	var story:=Control.new()
	root.add_child(vp)
	vp.size=Vector2i(1280,960)
	vp.handle_input_locally=true
	vp.notify_mouse_entered()
	vp.add_child(story)
	story.size=Vector2(1280,960)
	var dialogue:=Control.new()
	story.add_child(dialogue)
	dialogue.position=Vector2(0,709.*8./9.)
	dialogue.size=Vector2(1280,371.*8./9.)
	var ui=script.new()
	dialogue.add_child(ui)
	ui.mount_choice_jumps(story)
	ui.action_requested.connect(func(action:String)->void:events.append(action))
	var layer:Control=ui._choice_jump_layer
	ui.set_context("Test",false,"",true,true,"line")
	ui.set_choice_jump_enabled(true,true,true,true)
	await process_frame
	expect_jumps(ui,true,"line")
	var prev:Button=ui._choice_jumps[0]
	var next:Button=ui._choice_jumps[1]
	click(prev)
	click(next)
	check(events==["上一选项","下一选项"],"enabled click routing")
	events.clear()
	# PlayerUI hides Actions and the player's action hold returns without
	# refreshing jump permissions. Keep the same physical layer and children.
	ui.hide()
	layer.mouse_behavior_recursive=Control.MOUSE_BEHAVIOR_DISABLED
	layer.focus_behavior_recursive=Control.FOCUS_BEHAVIOR_DISABLED
	layer.visible=true
	expect_jumps(ui,false,"action hold with text window retained")
	check(ui._menu.is_visible_in_tree(),"hold preserves menu")
	click(ui._menu)
	check(events.is_empty(),"hold blocks menu input")
	dialogue.hide()
	expect_jumps(ui,false,"action hold after dialogue closes")
	ui.configure({"toolbar_mode":"隐藏"})
	move_to(prev.get_global_rect().get_center())
	ui.configure({"toolbar_mode":"悬停"})
	check(ui._strip_shown,"hover enters strip")
	expect_jumps(ui,false,"hover over hidden actions")
	ui.configure({"toolbar_mode":"常驻"})
	layer.mouse_behavior_recursive=Control.MOUSE_BEHAVIOR_INHERITED
	layer.focus_behavior_recursive=Control.FOCUS_BEHAVIOR_INHERITED
	ui.show()
	expect_jumps(ui,false,"hidden ancestor")
	click(prev)
	click(next)
	check(events.is_empty(),"hidden jump hit areas")
	check(vp.gui_get_hovered_control()==story,"hidden area passes mouse to story")
	events.clear()
	click(ui._menu)
	check(events==["快捷菜单"],"menu alone remains clickable")
	events.clear()
	dialogue.show()
	expect_jumps(ui,true,"dialogue restored")
	prev.grab_focus()
	check(prev.has_focus(),"visible focus")
	dialogue.hide()
	check(not prev.has_focus(),"hidden focus released")
	expect_jumps(ui,false,"ancestor visibility changed")
	dialogue.show()
	ui.set_context("Test",false,"",false,false,"choice")
	ui.set_choice_jump_enabled(false,true,true,false)
	expect_jumps(ui,true,"choice with prompt")
	click(prev)
	click(next)
	check(events==["下一选项"],"choice direction permissions")
	events.clear()
	ui.set_choice_jump_enabled(true,true,false,false)
	expect_jumps(ui,false,"overlay")
	check(not ui._menu.is_visible_in_tree(),"overlay hides menu")
	ui.set_choice_jump_enabled(true,true,true,true)
	ui.configure({"toolbar_mode":"隐藏"})
	expect_jumps(ui,false,"toolbar off")
	ui.configure({"toolbar_mode":"悬停"})
	expect_jumps(ui,true,"hover enters enabled controls")
	move_to(Vector2(20,30))
	ui._process(0.)
	expect_jumps(ui,false,"hover leaves controls")
	ui.configure({"toolbar_mode":"常驻"})
	ui.set_context("Test",true,"",false,false,"line")
	ui.set_choice_jump_enabled(true,true,true,true)
	check(prev.disabled and next.disabled,"replay permissions")
	check(ui._return.is_visible_in_tree() and not ui._menu.is_visible_in_tree(),"replay menu")
	story.free()
	print(JSON.stringify({"checks":checks,"failed":failures}))
	quit(0 if failures.is_empty() else 1)


