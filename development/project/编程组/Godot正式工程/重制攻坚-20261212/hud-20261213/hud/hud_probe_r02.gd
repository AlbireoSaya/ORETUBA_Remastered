extends SceneTree
const Actions := preload("res://dialogue/dialogue_controls.gd")
const H := preload("res://formal/ui/h12.gd")
const Audio := preload("res://formal/ui/interface_audio.gd")
var failures := []
var count := 0
var reports := {}
var events := []
var peak := 0.0
var max_font := 0
var min_font := 99
var host := Control.new()
var hud := Actions.new()

func _initialize() -> void:
	call_deferred("_run")

func check(value:bool,key:String) -> void:
	count+=1
	if not value:
		failures.append(key)
		if failures.size() <= 5:
			print("FAIL ",key)

func _title(title:String,recall:bool,key:String) -> void:
	hud.set_context(title,recall,"",true,true,"line")
	var expected := ("场景回想　／　" if recall else "")+title
	var display:Label=hud._display
	var px := display.get_theme_font_size("font_size")
	var accurate_width := display.get_theme_font("font").get_string_size(expected,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
	var rect:Rect2=display.get_global_rect()
	var pad:float=display.get_theme_stylebox("normal").get_minimum_size().x
	check(display.text==expected and display.size.x>=accurate_width+pad and display.visible,key+" text")
	check(rect.end.x<1047 and display.get_theme_font("font")==H.tracked(H.sans(),3) and px==16 and rect.position.y>=0 and rect.end.y<=hud._chip.position.y,key+" shape")
	peak=maxf(peak,rect.end.x)
	min_font=mini(min_font,px)
	max_font=maxi(max_font,px)

func _click(b:Button) -> void:
	var motion:=InputEventMouseMotion.new()
	motion.position=b.get_global_rect().get_center()
	root.push_input(motion,true)
	for down in [true,false]:
		var mouse:=InputEventMouseButton.new()
		mouse.button_index=MOUSE_BUTTON_LEFT
		mouse.position=motion.position
		mouse.pressed=down
		root.push_input(mouse,true)

func _run() -> void:
	root.add_child(host)
	host.size=Vector2(1280,960)
	var sidebar:=Control.new()
	sidebar.name="Sidebar"
	host.add_child(sidebar)
	host.add_child(hud)
	hud.hover_requested.connect(func(): events.append("hover"))
	hud.down_requested.connect(func(): events.append("down"))
	hud.choice_jump_requested.connect(func(direction:int):events.append(direction))
	hud.action_requested.connect(func(what:String):events.append(what))
	hud.mount_choice_jumps(host)
	await process_frame
	var l:=hud._choice_jump_layer
	check(not l.visible and l.get_index()<sidebar.get_index(),"cold launch & stack")
	var right:=hud._tools
	check(hud._display.get_theme_constant("outline_size")>0 and hud._display.get_theme_color("font_outline_color").a>0.,"rounding")
	var back:StyleBoxFlat=hud._display.get_theme_stylebox("normal")
	check(back.bg_color.a<1. and back.bg_color.a>.5 and back.corner_radius_top_left>=10,"translucent")
	for art in [right,hud._display.get_node("Diamond"),hud._display]:
		check(art.mouse_filter==Control.MOUSE_FILTER_IGNORE,"ignore "+art.name)
	var audio := Audio.new()
	for pair in [[hud._choice_jumps[0],1067],[hud._choice_jumps[1],1130],[hud._menu,1193],[hud._return,1047]]:
		var b:Button=pair[0]
		check(b.get_global_rect()==Rect2(pair[1],31,130 if b==hud._return else 47,44),b.name+" rect")
		check(b.icon!=null and b.focus_mode!=Control.FOCUS_NONE and b.tooltip_text==b.accessibility_name,b.name+" access")
		check(b.get_theme_color("icon_focus_color")==Actions.HUD_GOLD and b.get_theme_stylebox("focus").border_width_top>=2,b.name+" focus")
		var expected_tone:String={1067:"page",1130:"page",1193:"paper",1047:"ok"}[pair[1]]
		check(not b.has_meta("ui_tone") and audio._default_tone(b)==expected_tone,b.name+" audio")
		var icon_key:String={1067:"left",1130:"right",1193:"menu",1047:"back"}[pair[1]]
		check(b.icon==H.icon(icon_key,20 if b==hud._return else 26),b.name+" icon")
		for state in ["normal","disabled","hover","pressed","hover_pressed","focus"]:
			var shape:StyleBoxFlat=b.get_theme_stylebox(state)
			var height:float=b.size.y+shape.expand_margin_top+shape.expand_margin_bottom
			check(shape.corner_radius_top_left>=height*.5 and (height==b.size.x or b==hud._return),b.name+" "+state)
		check(b.get_theme_color("icon_disabled_color").a<b.get_theme_color("icon_normal_color").a and b.get_theme_stylebox("hover").bg_color!=b.get_theme_stylebox("normal").bg_color,b.name+" hover/disabled")
	check(right.get_global_rect()==Rect2(1067,31,173,44),"normal tool bounds")
	check(hud._choice_jumps[1].position.x-hud._choice_jumps[0].get_rect().end.x==16,"first gap")
	check(hud._menu.position.x-hud._choice_jumps[1].get_rect().end.x==16,"second gap")
	audio.free()
	var data:=ProjectSettings.globalize_path("res://").path_join("../formal_data")
	var chapters:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(data.path_join("流程图/chapter-directory-r01.json"))).chapters
	var recalls:Array=JSON.parse_string(FileAccess.get_file_as_string(data.path_join("gallery-catalog/index.json"))).recalls
	check(chapters.size()==699 and recalls.size()==26,"inventory")
	hud.set_choice_jump_enabled(false,true,true,true)
	var aliases := 0
	for key:String in chapters:
		if chapters[key].get("title")==null:
			aliases+=1
			hud.set_context("",false,"",true,true,"line")
			check(not hud._display.visible,"service "+key)
			continue
		var title:String=chapters[key].title
		_title(title,false,key)
		_title("99　／　"+title,false,key)
		_title(title,true,key)
	for item:Dictionary in recalls:
		_title(item.label,true,item.id)
	reports={"named_chapters":chapters.size()-aliases,"untitled_services":aliases,"recalls":recalls.size(),"max_right":peak,"min_font":min_font,"max_font":max_font}
	_title("02　／　邂逅～对抗：羽田鹰志～",false,"main")
	hud.set_selection(false,"自动")
	hud.set_choice_jump_enabled(false,true,true,true)
	await process_frame
	check(hud._chip.visible and hud._chip.text=="自动中" and hud._choice_jumps[0].disabled and not hud._choice_jumps[1].disabled,"mode & nav")
	var clear:=InputEventMouseMotion.new()
	for middle in [1122,1185]:
		clear.position=Vector2(middle,53)
		root.push_input(clear,true)
		var hovered:=root.gui_get_hovered_control()
		check(hovered==null or not l.is_ancestor_of(hovered),"link ignores input %d"%middle)
	_click(hud._choice_jumps[0])
	check(not events.has(-1) and not events.has("down"),"disabled")
	hud.set_choice_jump_enabled(true,true,true,true)
	for b in [hud._choice_jumps[1],hud._choice_jumps[0],hud._menu]:
		_click(b)
	check(events.has(-1) and events.has(1) and events.count("快捷菜单")==1,"all nav")
	check(events.count("hover")>=3 and events.count("down")==3,"SFX signal routing")
	hud._menu.grab_focus()
	check(hud._menu.has_focus() and hud.owns_choice_jump_focus(hud._menu),"menu focus")
	hud.set_selection(false,"快进")
	check(hud._chip.visible and hud._chip.text=="快进中","skip")
	var title:=hud._display.text
	l.mouse_behavior_recursive=Control.MOUSE_BEHAVIOR_DISABLED
	l.focus_behavior_recursive=Control.FOCUS_BEHAVIOR_DISABLED
	await process_frame
	_click(hud._choice_jumps[0])
	check(events.count(-1)==1 and hud._display.text==title and l.is_visible_in_tree() and right.visible,"held input")
	l.mouse_behavior_recursive=Control.MOUSE_BEHAVIOR_INHERITED
	l.focus_behavior_recursive=Control.FOCUS_BEHAVIOR_INHERITED
	hud.set_choice_jump_enabled(false,false,false,false)
	check(not l.visible and not hud._menu.is_visible_in_tree() and not hud._display.is_visible_in_tree() and not hud._menu.has_focus(),"hidden")
	hud.set_context("序言",true,"注释",true,true,"line")
	hud.set_choice_jump_enabled(false,false,true,true)
	await process_frame
	check(hud._return.visible and not hud._choice_jumps[0].visible and not hud._choice_jumps[1].visible and hud._menu.visible and hud._buttons[5].disabled and hud._buttons[11].visible,"replay")
	check(right.get_global_rect()==Rect2(1047,31,193,44),"replay tool bounds")
	check(hud._menu.position.x-hud._return.get_rect().end.x==16,"replay gap")
	_click(hud._return)
	check(events.has("退出回想"),"exit")
	hud.set_context("",false,"",true,true,"choice")
	check(not hud._display.visible and hud._tools.visible and not hud._return.visible,"empty")
	hud.set_context("测试".repeat(55),false,"",true,true,"line")
	check(hud._display.get_global_rect().end.x<1047 and hud._display.clip_text and hud._display.text_overrun_behavior==TextServer.OVERRUN_TRIM_ELLIPSIS,"overflow bound")
	hud.set_context("正文",false,"",true,true,"line")
	hud.set_choice_jump_enabled(true,true,true,true)
	await process_frame
	for pair in [[hud._choice_jumps[0],-1],[hud._choice_jumps[1],1],[hud._menu,"快捷菜单"],[hud._return,"退出回想"]]:
		var button:Button=pair[0]
		if button==hud._return:
			hud.set_context("回想",true,"",true,false,"line")
			hud.set_choice_jump_enabled(false,false,true,true)
		button.grab_focus()
		await process_frame
		check(button.has_focus() and hud.owns_choice_jump_focus(button),"keyboard focus "+button.name)
		var actions_before:=events.count(pair[1])
		for down in [true,false]:
			var accept:=InputEventAction.new()
			accept.action=&"ui_accept"
			accept.pressed=down
			root.push_input(accept,true)
		await process_frame
		check(events.count(pair[1])==actions_before+1,"keyboard activate "+button.name)
	reports.events=events
	reports.checks=count
	reports.failures=failures
	print("HUD_REPORT ",JSON.stringify(reports))
	quit(0 if failures.is_empty() else 1)

