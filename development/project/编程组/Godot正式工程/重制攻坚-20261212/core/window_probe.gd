extends SceneTree
## Real startup/title and mounted controls. Dialogue and choice text below are bounded local layout
## fixtures; they deliberately never enter a story or write a player's progress.
var out := ""
var real := false
var checks:Dictionary = {}
var details:Dictionary = {}
var size := Vector2i(1280,960)
var player
var reader
# Count the one original history dispatch without admitting a fixture into any history.
class HistoryProbe extends "res://formal/navigation_history.gd":
	var received := []
	func note_line(_epoch: String, item: Dictionary, _bookmark: Dictionary) -> bool:
		received.append(item.text)
		return false
var pressed_ids:Array[String]=[]


func _initialize() -> void:
	real = DisplayServer.get_name()!="headless"
	out = OS.get_environment("A1_OUT")
	if not real and out.is_empty():
		out = OS.get_environment("APPDATA")
	if out.is_empty() or (not real and not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/core/light/")):
		printerr("A1 isolated run required")
		quit(2)
		return
	var dims := OS.get_environment("A1_SIZE").split("x")
	if dims.size()==2: size=Vector2i(int(dims[0]),int(dims[1]))
	call_deferred("_run")

func mark(key:String,ok:bool) -> void:
	checks[key] = ok
	if not ok:
		printerr("FAILED "+key)

func settle(n:int=3) -> void:
	for i in n:
		await process_frame

func snap(tag:String) -> void:
	if not real:
		return
	await create_timer(.28).timeout
	await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	mark("image_"+tag,im!=null and not im.is_empty() and im.save_png(out.path_join(tag+".png"))==OK)

func _key(code:Key) -> void:
	for down in [true,false]:
		var key := InputEventKey.new()
		key.keycode=code
		key.physical_keycode=code
		key.pressed=down
		Input.parse_input_event(key)
		await process_frame

func _run() -> void:
	var scene:PackedScene=load("res://formal/title_startup.tscn")
	var boot=scene.instantiate()
	root.add_child(boot)
	root.size=size
	await settle()
	var panel=boot.get_node("Title")
	mark("startup",panel.startup_notice_active())
	await snap("01-startup")
	await _key(KEY_ENTER)
	mark("dismissed",not panel.startup_notice_active())
	if panel.startup_notice_active(): panel.dismiss_startup_notice()
	var until:=Time.get_ticks_msec()+50000
	while current_scene==null or not current_scene.has_method("_show_line") or not current_scene._title_data_initialized:
		if Time.get_ticks_msec()>until:
			mark("startup_timeout",false)
			_finish()
			return
		await process_frame
	player=current_scene
	reader=player._ui.reader
	root.size=size
	await settle()
	mark("window",root.size==size)
	mark("canvas",player.size.is_equal_approx(Vector2(1280,960)) and (root.global_canvas_transform.origin*2+player.size-root.get_visible_rect().size).length()<2.)
	mark("title_loaded",player._available and player._title==panel and panel.visible and not player._playing)
	var art=panel.get_node("Artwork")
	mark("real_entries",art.get_node("Menu").get_child_count()==6 and not art.get_node("Menu/Button1").disabled)
	await snap("02-title")
	var first=art._print.texture
	art.get_node("Photo").pressed.emit()
	mark("new_photo",first!=art._print.texture)
	art.get_node("Photo").pressed.emit()
	art.get_node("Photo").pressed.emit()
	art.get_node("Quit").pressed.emit()
	mark("confirm",player._confirm.visible)
	await _key(KEY_ESCAPE)
	mark("cancel_quit",not player._confirm.visible)
	if player._confirm.visible: player._confirm._finish(false)
	player._ui.values.auto_save="关闭"
	player._ui.values.reduce_motion=true
	player._ui._apply_preferences()
	player._title.hide()
	player._story.show()
	player._dialogue.show()
	player._toolbar.show()
	player._playing=true
	var sky:=TextureRect.new()
	sky.texture=load("res://assets/bg63.png")
	sky.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
	sky.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED
	sky.mouse_filter=Control.MOUSE_FILTER_IGNORE
	player._story.add_child(sky)
	player._story.move_child(sky,0)
	sky.size=Vector2(1280,960)
	var content:="「窗外的街道上落着雪，抬头却能看到一片晴朗的天空。」"
	mark("full_presentation",player._ensure_full_presentation())
	await _chapter()
	_dispatch(content.repeat(12))
	await _pages(content,32,10,"normal")
	await snap("03-read")
	await _pages(content+"\n"+content+"\n"+content,32,10,"three")
	await _pages(content+"\n"+content+"\n"+content+"\n"+content,32,10,"four")
	await _pages(("一行\n\n二行\n\n"+content).repeat(7),40,22,"max")
	await _pages(("　段首　标点…（括号）  Leading  spaces, mixed letters. \n").repeat(9),24,4,"spaces")
	await _pages(content.repeat(11),32,10,"long")
	await _choices(1,content)
	for n in range(2,7): await _choices(n,"")
	player._ui.values.text_size=40
	player._ui.values.line_spacing=22
	player._ui._apply_preferences()
	await _choices(7,content.repeat(7))
	await snap("04-choices")
	player._ui.open_sidebar()
	await settle()
	mark("quick_menu",player._ui.sidebar._target_open and player._ui.sidebar._rows.size()>=10)
	await snap("05-menu")
	player._ui.close_sidebar()
	player._playing=false
	player._story.hide()
	player._title.show()
	player._state={}
	await settle()
	current_scene = null
	player.queue_free()
	reader=null
	player=null
	await create_timer(.45).timeout
	_finish()

func _chapter() -> void:
	var history=player._navigation._history
	var nodes:Array=[]
	for key:String in history._chapter_directory.chapters:
		if key.begins_with("OT:s01_02") and not history.chapter_title(key).is_empty():
			nodes.append(key)
	nodes.sort()
	if nodes.size()<2:
		mark("chapter_data",false)
		return
	var card=player._h12_chapter
	card.cue(nodes[0],nodes[1])
	var held:bool=card.hold({"kind":"line","source":"OT","scene":nodes[1].get_slice(":",1)},false)
	mark("chapter_card",held and card.visible and card.heading==history.chapter_title(nodes[1]))
	details["chapter_from_to"]=[nodes[0],nodes[1],card.heading]
	if held:
		await snap("06-chapter")
		card.pending={}
		await _key(KEY_ENTER)
		mark("chapter_return",not card.visible and player._story.visible)
		card.retire()
		player._story.show()

func _dispatch(content:String) -> void:
	var history=player._navigation._history
	var prior_arm=player._presentation._armed_voice
	var spy:=HistoryProbe.new()
	player._navigation._history=spy
	var ui=player._ui
	var state:={"kind":"line","source":"fixture","scene":"layout","step":"probe","text":content,"speaker":"渡来明日香"}
	player._state=state
	# A mismatched voice arm is consumed by a *real* show_line() but never resolves to audio.
	# Re-arm a second sentinel after the first dispatch to detect an erroneous presentation replay.
	var arm:={"step":"fixture-probe","source":"fixture","scene":"layout","path":""}
	player._presentation._armed_voice=arm
	player._show_line(state,false)
	mark("one_presentation",player._presentation._armed_voice.is_empty() and reader.pages.more())
	player._presentation._armed_voice=arm
	player._reveal_line()
	ui.local_read_mode="自动"
	ui.tick(15.)
	mark("auto_page",reader.pages.page==1 and spy.received.is_empty())
	ui.local_read_mode=""
	var saved:Dictionary=player._bookmark()
	mark("save_cursor",saved.get("h12_cursor",-1)==reader.pages.cursor() and saved.get("line_unrevealed",false))
	var cursor:int=reader.pages.cursor()
	ui.values.text_size=40
	ui._apply_preferences()
	var span:Vector2i=reader.pages.ranges[reader.pages.page]
	mark("reflow",span.x<=cursor and cursor<span.y and reader.pages.full()==content)
	var ok:=true
	for i in 100:
		player._reveal_line()
		if not reader.pages.more():break
		if not spy.received.is_empty():ok=false
		player._advance()
	player._reveal_line()
	mark("history_once",ok and spy.received==[content] and not player._line_pending)
	mark("no_replay",is_same(player._state,state) and is_same(player._presentation._armed_voice,arm))
	player._presentation._armed_voice=prior_arm
	player._navigation._history=history

func _pages(text:String,px:int,lead:int,tag:String) -> void:
	player._state={"kind":"line","reference":{"source":"fixture","scene":"layout","step":tag},"text":text,"speaker":"渡来明日香"}
	player._ui.values.text_size=px
	player._ui.values.line_spacing=lead
	player._ui._apply_preferences()
	player._chapter_line={}
	player._set_speaker_text("渡来明日香")
	player._message.text=text
	player._line_pending=false
	reader.prepare_line(player._state,{})
	player._message.visible_characters=-1
	player._ui._state_changed(player._state)
	var original=player._state
	var pages=reader.pages
	var reconstructed:=""
	var measured:Array=[]
	var ok:=true
	var complete:=""
	var loops:=0
	while true:
		var m:RichTextLabel=player._message
		var span:Vector2i=pages.ranges[pages.page]
		var expected:=text.substr(span.x,span.y-span.x)
		complete+=expected
		reconstructed+=m.text
		measured.append([span.x,span.y,m.get_content_height(),m.get_line_count()])
		ok=ok and m.get_content_height()<=m.size.y and m.position.y+m.size.y<=185. and player._dialogue.size.y==242. and m.text==expected
		if tag=="long" and pages.page==1:
			player._hide_story_dialogue()
			mark("hide",player._story_ui_hidden)
			player._restore_story_dialogue()
			mark("restore",player._dialogue.visible and pages.page==1 and player._message.text==expected)
			var offset:int=pages.cursor()
			pages.begin(text,offset)
			mark("restore_offset",pages.cursor()==offset and m.text==expected)
		if not pages.more():break
		var before:int=pages.page
		player._advance()
		if pages.page!=before+1 or not is_same(original,player._state):
			ok=false
			break
		player._reveal_line()
		loops+=1
		if loops>100:
			ok=false
			break
	details[tag]=measured
	mark("pages_"+tag,ok and complete==text and reconstructed==text)
	if tag=="three":mark("three_fit",pages.ranges.size()==1)
	if tag=="four":mark("four_overflow",pages.ranges.size()==2)
	if tag=="long":mark("many_pages",pages.ranges.size()>=3)
	await settle()

func _record(id:String)->void:
	pressed_ids.append(id)

func _choices(n:int,prompt:String) -> void:
	var options:=[]
	for i in n:
		options.append({"id":"option-%d"%i,"enabled":true,"text":"顺着车站旁的那条小路绕到商店街的另一侧去" if i==1 else "去车站附近看看"})
	var state:={"kind":"choice","options":options,"prompt":prompt,"reference":{"source":"fixture","scene":"layout","step":"choice"}}
	player._state=state
	player._choice.show()
	player._show_choices(state)
	player._ui._state_changed(state)
	await settle()
	if n==7:
		var hidden:bool=reader.pages.more() and not player._choice.visible
		var prompt_pages:=0
		while reader.pages.more() and prompt_pages<40:
			var at:int=reader.pages.page
			await _key(KEY_ENTER)
			prompt_pages+=1
			if reader.pages.page!=at+1:
				hidden=false
				reader.advance_page()
			hidden=hidden and not player._choice.visible
		var waiting:Dictionary=player._bookmark()
		mark("confirm_last_prompt",hidden and not reader.pages.more() and reader.wait_last and waiting.get("h12_prompt_wait",false))
		await _key(KEY_ENTER)
		mark("long_before_seven",hidden and prompt_pages>0 and reader.pages.full()==prompt and player._choice.visible and not reader.wait_last)
		if not player._choice.visible: reader.advance_page()
	var rows=player._choice_rows
	var boxes:Array[Rect2]=[]
	var ok:bool=rows.get_child_count()==n and player._choice.visible
	pressed_ids.clear()
	var cut:=ceili(n/2.)
	for i in n:
		var b:Button=rows.get_child(i)
		var pos:=b.get_global_rect()
		for previous:Rect2 in boxes:
			if previous.intersects(pos):ok=false
		boxes.append(pos)
		ok=ok and pos.position.y>79 and pos.end.y<640 and pos.position.x>=0 and pos.end.x<=1280
		ok=ok and (absf(pos.get_center().x-640)<2 if n<=3 else (pos.get_center().x<640 if i<cut else pos.get_center().x>640))
		b.pressed.disconnect(player._choose.bind(str(options[i].id)))
		b.pressed.connect(_record.bind(str(options[i].id)))
		b.grab_focus()
		await _key(KEY_ENTER)
	if n>=2:
		var first:Button=rows.get_child(0)
		player.StoryChoiceStyle.update_guide(first,true,true,"required")
		rows.get_child(1).grab_focus()
		mark("separate_%d"%n,first.get_node("Guide").visible and rows.get_child(1).has_focus())
	details["choice_%d"%n]=[str(boxes),str(pressed_ids)]
	mark("layout_%d"%n,ok)
	mark("input_%d"%n,pressed_ids.size()==n)
	await settle()

func _finish() -> void:
	var ok:=not checks.values().has(false)
	var f:=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	f.store_string(JSON.stringify({"ok":ok,"checks":checks,"size":[root.size.x,root.size.y],"detail":details,"fixture":"real startup and controls, synthetic line/menu, choice dispatch intercepted before session"}, "  "))
	f.close()
	print("CORE_A1 ",ok," checks=",checks.size()," output=",out)
	quit(0 if ok else 1)
