extends SceneTree
## Run only with b2_windows.py. A1 seed, A1 -> B2 restore, or a fresh play from title.
const Store := preload("res://formal/player_storage.gd")
var out := ""
var checks := {}
var facts := {}
var player
var ui
var seed := false
var restore := false
var target := Vector2i()
var paged:=false

func _initialize() -> void:
	out = OS.get_environment("A1_OUT").replace("\\","/").simplify_path()
	var dir := out.get_base_dir().get_file()
	paged=dir.begins_with("seed-page") or dir.begins_with("restore-page")
	seed = dir.begins_with("seed-")
	restore = dir.begins_with("restore-")
	var domain := "Candidate-20261212" if seed else "Candidate-20261212-RC02"
	var user := OS.get_user_data_dir().replace("\\","/").simplify_path()
	if DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release") or "/B2/release/tests/" not in out or user!=out.path_join("roaming/Wingless/"+domain):
		quit(8)
		return
	var dims := OS.get_environment("A1_SIZE").split("x")
	target = Vector2i(int(dims[0]),int(dims[1]))
	run.call_deferred()

func mark(what:String, yes:bool) -> void:
	checks[what] = yes
	if not yes:
		print("FAILED ",what)

func settle(n:=4) -> void:
	for i in n:
		await process_frame

func key(code:Key) -> void:
	for down in [true,false]:
		var edge := InputEventKey.new()
		edge.keycode=code
		edge.physical_keycode=code
		edge.pressed=down
		root.push_input(edge,true)

func shot(tag:String) -> void:
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	mark("image_"+tag,frame!=null and not frame.is_empty() and frame.save_png(out.path_join(tag+".png"))==OK)

func note() -> Dictionary:
	return player._reference(player._state)

func run() -> void:
	player = load("res://formal/player.tscn").instantiate()
	root.add_child(player)
	current_scene=player
	await settle()
	root.size=target
	await settle()
	ui=player._ui
	var limit:=Time.get_ticks_msec()+30000
	while not player._title_data_initialized and Time.get_ticks_msec()<limit:
		await process_frame
	mark("ready",player._available and root.size==target)
	if not checks.ready:
		finish()
		return
	mark("all_ages",player.request_age_mode(true))
	if not checks.all_ages:
		finish()
		return
	if seed and paged:
		ui._title_action(5)
		await settle()
		ui.preferences._change("text_size",37)
		ui.preferences._change("line_spacing",18)
		ui.preferences.cancel()
		await settle()
	if paged:
		mark("same_layout",ui.values.text_size==37 and ui.values.line_spacing==18)
	if not seed and not restore:
		await create_timer(.65).timeout
		await shot("title")
	if restore:
		mark("receipt",FileAccess.get_file_as_string("user://.personal-import-v1/done").strip_edges()=="Candidate-20261212")
		mark("import_quick",Store.metadata("quick").get("source_reference",{}).get("step")=="line-17")
		ui._title_action(1)
	else:
		ui._title_action(0)
	limit=Time.get_ticks_msec()+45000
	var skip_at:=Time.get_ticks_msec()+550
	var seen:Array[String]=[]
	while Time.get_ticks_msec()<limit:
		if player._state.get("kind")=="action" and Time.get_ticks_msec()>=skip_at and not restore:
			for down in [true,false]:
				var edge:=InputEventMouseButton.new()
				edge.button_index=MOUSE_BUTTON_RIGHT
				edge.pressed=down
				root.push_input(edge,true)
			skip_at=Time.get_ticks_msec()+3000
		if player._state.get("kind")=="line" and ui.can_save():
			var step:String=note().step
			if step not in seen:
				seen.append(step)
			if step=="line-17" or restore:
				break
			if step not in ["line-13","line-15"]:
				break
			if Time.get_ticks_msec()>=skip_at or skip_at>Time.get_ticks_msec()+1500:
				key(KEY_ENTER)
				skip_at=Time.get_ticks_msec()+250
		await process_frame
	facts.seen=seen
	facts.ref=note()
	mark("real_fifth",note().get("source")=="OT" and note().get("scene")=="s01_01a.sob" and note().get("step")=="line-17" and (restore or seen==["line-13","line-15","line-17"]))
	if not checks.real_fifth:
		print("STATE ",player._state.get("kind")," ",note()," ",ui.feedback.text)
		finish()
		return
	limit=Time.get_ticks_msec()+6500
	while player._message.visible_characters>=0 and Time.get_ticks_msec()<limit:
		await process_frame
	await create_timer(.4).timeout
	if seed and paged:
		mark("can_advance_page",ui.reader.pages.more())
		key(KEY_ENTER)
		await create_timer(.65).timeout
	if paged:
		facts.cursor=ui.reader.pages.cursor()
		facts.page=ui.reader.pages.page
		facts.ranges=str(ui.reader.pages.ranges)
		mark("on_second_page",facts.page==1 and facts.cursor>0)
	var text:String=player._message.get_parsed_text()
	facts.visible_text=text
	facts.full_text=ui.reader.pages.full()
	var checked:String=facts.full_text if paged else text
	mark("script",("ぼく" in checked) if seed else ("僕(boku)" in checked and "ぼく" not in checked))
	if not seed and not paged:
		facts.lines=player._message.get_line_count()
		facts.page_count=ui.reader.pages.page_count()
		mark("default_fits",text==facts.full_text and facts.lines==3 and facts.page_count==1)
		mark("punctuation",ui.reader.pages._bad_wraps()==0)
	mark("stable",note().get("step")=="line-17" and player._message.is_visible_in_tree())
	await shot("fifth")
	if not seed and not restore:
		var annotation=ui.actions._buttons[11]
		mark("note_button",annotation.is_visible_in_tree() and not ui.actions._hint.is_empty())
		if checks.note_button:
			annotation.pressed.emit()
			await create_timer(.32).timeout
			var sheet=player.get_node_or_null("SystemSheet")
			mark("note_visible",sheet!=null and sheet.is_visible_in_tree())
			await shot("note")
			if sheet!=null:
				sheet.resolve()
			await settle(6)
		key(KEY_F10)
		await create_timer(.4).timeout
		mark("sidebar",ui.sidebar._target_open)
		await shot("sidebar")
		ui.close_sidebar()
		await create_timer(.4).timeout
		key(KEY_F8)
		await settle()
		var prompt=player.get_node_or_null("SystemSheet")
		mark("empty_load_prompt",prompt!=null)
		if prompt!=null:
			prompt.resolve()
		await create_timer(.35).timeout
		var empty=player.get_node_or_null("SystemSheet")
		mark("empty_load_notice",empty!=null and empty.is_visible_in_tree() and empty.accept.text=="查看存档" and not ui.feedback.visible)
		if empty!=null:
			await shot("empty-quick")
			empty.resolve()
			await settle(8)
			mark("empty_opens_slots",player._overlay==player._slots and player._slot_mode=="load" and player.get_node_or_null("SystemSheet")==null)
			if player._overlay==player._slots:
				ui.storage.cancel()
				await settle(8)
		mark("empty_returns",player._overlay==null and player.get_node_or_null("SystemSheet")==null and player._message.is_visible_in_tree() and note().get("step")=="line-17" and not ui.feedback.visible)
	if not restore:
		key(KEY_F7)
		await settle()
		var ask=player.get_node_or_null("SystemSheet")
		mark("quick_prompt",ask!=null)
		if ask!=null:
			ask.resolve()
		await settle(8)
		mark("quick_saved",Store.metadata("quick").get("source_reference",{}).get("step")=="line-17")
		if seed:
			if paged:
				mark("actual_saved_cursor",Store.read("quick").bookmark.get("h12_cursor")==facts.cursor)
			finish()
			return
		await check_toast("save","保存")
		key(KEY_F8)
		await settle()
		ask=player.get_node_or_null("SystemSheet")
		mark("quick_load_prompt",ask!=null)
		if ask!=null:
			ask.resolve()
		await settle(8)
		await check_toast("load","读取")
		mark("restored_fifth",note().get("step")=="line-17" and "僕(boku)" in player._message.get_parsed_text())
		key(KEY_B)
		await settle()
		mark("favorite_saved",ui.favorites.has(ui._favorite_key()))
		await check_toast("favorite","收藏")
	# A paged line is not committed to the log until the final page is read.
	var since:=Time.get_ticks_msec()+8000
	while note().get("step")=="line-17" and Time.get_ticks_msec()<since:
		key(KEY_ENTER)
		await create_timer(.28).timeout
	mark("read_entire_line",note().get("step")!="line-17" and player._state.get("kind")=="line")
	await settle()
	key(KEY_L)
	await settle(12)
	var log_page=player._navigation._speech_log
	mark("log",player._overlay==player._navigation and log_page.visible and log_page.total>=1)
	if checks.log:
		await create_timer(.3).timeout
		var rows:=[]
		for item in log_page._window.values():
			var quote=item.row.get_node_or_null("Line")
			if quote!=null and quote.is_visible_in_tree():
				rows.append(quote.get_parsed_text())
		facts.log_rows=rows
		mark("log_new_text","僕(boku)" in str(rows) and "ぼく" not in str(rows))
		await shot("log")
	finish()

func check_toast(tag:String,word:String) -> void:
	await create_timer(.22).timeout
	facts[tag]=[ui.feedback.text,ui.feedback.is_visible_in_tree(),ui.feedback_timer.time_left]
	var box:Rect2=ui.feedback.get_global_rect()
	facts[tag].append([box.position.x,box.position.y,box.size.x,box.size.y,ui.feedback.modulate.a])
	mark("toast_"+tag,ui.feedback.is_visible_in_tree() and word in ui.feedback.text and ui.feedback.modulate.a>=.85 and box.size.x>0 and box.size.y>0 and Rect2(0,0,1280,960).encloses(box))
	if tag=="favorite":
		mark("no_dialogue_overlap",box.end.y<=player._message.get_global_rect().position.y)
	await shot(tag)
	await create_timer(3.4).timeout
	mark("expired_"+tag,not ui.feedback.is_visible_in_tree())
	if tag=="favorite":
		await shot("favorite-expired")

func finish() -> void:
	var ok:=not checks.values().has(false)
	var file:=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify({"ok":ok,"checks":checks,"facts":facts,"size":[root.size.x,root.size.y]},"  "))
	file.close()
	quit(0 if ok else 7)




