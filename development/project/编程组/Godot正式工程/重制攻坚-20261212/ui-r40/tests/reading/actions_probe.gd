extends Node
## Private runner only. The gameplay portion uses title/button input and live archive rows.
var folder:=OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var game
var data:={"ok":false,"checks":{},"frames":{}}
var _errors:Array[String]=[]
var deadline:int

func _enter_tree()->void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	process_mode=Node.PROCESS_MODE_ALWAYS
	get_tree().node_added.connect(func(n:Node)->void:
		if n.scene_file_path=="res://formal/player.tscn":game=n)
	deadline=Time.get_ticks_msec()+75000
	drive.call_deferred()

func _process(_dt:float)->void:
	if Time.get_ticks_msec()>deadline:
		check(false,"timeout")
		finish()

func report()->void:
	var file:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(data,"\t"))
	file.close()

func check(ok:bool,label:String)->void:
	data.checks[label]=ok
	if not ok:_errors.append(label)
	report()

func finish()->void:
	data.ok=_errors.is_empty()
	data.errors=_errors
	report()
	get_tree().quit(0)

func wait_s(t:float)->void:
	await get_tree().create_timer(t).timeout

func click(xy:Vector2,mouse:MouseButton=MOUSE_BUTTON_LEFT)->void:
	var w:=get_window()
	var place:=w.get_stretch_transform()*w.global_canvas_transform*xy
	var motion:=InputEventMouseMotion.new()
	motion.position=place
	motion.global_position=place
	w.push_input(motion)
	await get_tree().process_frame
	for down:bool in [true,false]:
		var e:=InputEventMouseButton.new()
		e.button_index=mouse
		e.pressed=down
		e.position=place
		e.global_position=place
		w.push_input(e)
		await get_tree().process_frame

func press(button:Control)->void:
	await click(button.get_global_rect().get_center())
	await wait_s(.3)

func snap(label:String)->void:
	await RenderingServer.frame_post_draw
	var w:=get_window()
	var f:=w.gui_get_focus_owner()
	var path:=str(f.get_path()) if is_instance_valid(f) else ""
	var a:={"file":w.get_texture().get_image().save_jpg(folder.path_join(label+".jpg"),.95),"focus":path,"state":game._state.get("kind",""),"pages":game._ui.reader.pages.page_count(),"rect":str(game._message.get_global_rect()),"body":game._message.get_content_height(),"history":game._navigation.history_size()}
	data.frames[label]=a
	report()

func key(code:Key,shift:bool=false)->void:
	for down:bool in [true,false]:
		var ev:=InputEventKey.new()
		ev.keycode=code
		ev.physical_keycode=code
		ev.shift_pressed=shift
		ev.pressed=down
		get_window().push_input(ev)
		await get_tree().process_frame

func wait_until(test:Callable,ms:=4200)->bool:
	var until:=Time.get_ticks_msec()+ms
	while not test.call() and Time.get_ticks_msec()<until:
		await get_tree().process_frame
	return test.call()

func find_button(root:Node,caption:String) -> Button:
	for child:Button in root.find_children("*","Button",true,false):
		if child.is_visible_in_tree() and (child.text==caption or child.accessibility_name==caption):
			return child
	return null

func choose_action(i:int)->void:
	await press(game._ui.actions._menu)
	if game._ui.sidebar._target_open:await press(game._ui.sidebar._rows[i])
	if game.has_node("SystemSheet"):
		await press(game.get_node("SystemSheet").accept)
	await wait_s(.18)

func voice_state()->Dictionary:
	var player:AudioStreamPlayer=game._presentation._audio.get("voice")
	if not is_instance_valid(player) or player.stream==null:return {}
	return {"stream":player.stream.get_instance_id(),"playing":player.playing,"seconds":player.get_playback_position(),"start":player.get_meta("start_frame",-1)}

func drive()->void:
	while not is_instance_valid(game) or not game.is_node_ready() or not game._title_data_initialized:
		await get_tree().process_frame
	await wait_s(.3)
	var ui=game._ui
	var artwork=ui.artwork
	var first=artwork.get_node("Menu/Button1")
	var products=artwork.get_node("Products")
	first.grab_focus()
	await key(KEY_TAB,true)
	check(products.has_focus(),"tab_to_products")
	await snap("keyboard_products")
	await press(products)
	check(game._title.get_node("Card").visible and not artwork.visible,"open_product_selector")
	if not artwork.visible:
		await snap("products")
		await press(game._title.get_node("Card/Actions/Back"))
	check(artwork.visible and first.has_focus(),"product_return_focus")
	# Use admitted preferences in memory only. Save data belongs to this new isolated profile.
	ui.preferences.apply_settings({"text_size":40,"line_spacing":22,"text_speed":1.0,"auto_delay":.8,
		"auto_voice":false,"auto_length":false,"skip_read_only":false,"skip_speed":.25,"ask_quick":true})
	ui.values=ui.preferences.settings_snapshot()
	ui._apply_preferences()
	data.prefs=[ui.values.text_size,ui.values.line_spacing,ui.values.skip_read_only,ui.values.auto_delay,ui.values.auto_voice]
	await press(first)
	var cutoff:=Time.get_ticks_msec()+25000
	while game._state.get("kind")!="line" and Time.get_ticks_msec()<cutoff:
		if game._presentation.movie_active():
			await wait_s(.55)
			if game._presentation.movie_active():await click(Vector2(640,421),MOUSE_BUTTON_RIGHT)
		elif game._h12_chapter.visible:await click(Vector2(640,421))
		await wait_s(.25)
	check(game._state.get("kind")=="line","first_line")
	if game._state.get("kind")!="line":
		await snap("blocked")
		finish()
		return
	await wait_s(.45)
	var actions=ui.actions
	var pages=ui.reader.pages
	var initial:String=pages.full()
	check(ui.values.text_size==40 and ui.values.line_spacing==22,"max_reader_preferences")
	await press(actions._buttons[2])
	check(ui.mode=="自动","auto_on")
	await snap("automatic")
	var changed:=await wait_until(func()->bool:return game._state.get("kind")=="line" and pages.full()!=initial,6000)
	check(changed,"auto_advanced")
	if ui.mode=="自动":await press(actions._buttons[2])
	check(ui.mode=="","auto_off")
	for i in 14:
		if game._state.get("kind")=="line" and pages.more():break
		await click(Vector2(640,425))
		await wait_s(.24)
	await wait_s(.24)
	await snap("real_first_page")
	var live:=bool(game._state.get("kind")=="line" and pages.more())
	check(live,"real_multipage")
	if live:
		var reference:Dictionary=game._reference(game._state).duplicate(true)
		var line:String=pages.full()
		var history_before:int=game._navigation.history_size()
		var first_cursor:int=pages.cursor()
		var before:=voice_state()
		var part:String=game._message.text
		await click(Vector2(640,421))
		await wait_s(.21)
		var after:=voice_state()
		data.voices=[before,after]
		var anchor:int=pages.cursor()
		data.page_anchor=anchor
		check(anchor>first_cursor and pages.full()==line and game._reference(game._state)==reference,"same_line_page_turn")
		check(after.get("playing",false) and before.get("playing",false) and after.stream==before.stream and after.start==before.start and after.seconds>=before.seconds,"voice_kept_playing")
		await snap("real_second_page")
		check(part+game._message.text==line or pages.more(),"whole_text")
		var count:int=game._navigation.history_size()
		var last:Dictionary=game._navigation._age_log_row(count-1,false) if count>0 else {}
		check(count-history_before in [0,1] and last.get("text","")==line,"one_whole_history_row")
		await press(actions._buttons[9])
		check(game._story_ui_hidden,"hide_dialogue")
		await snap("hidden")
		await click(Vector2(640,420))
		await wait_s(.22)
		check(not game._story_ui_hidden and game._reference(game._state)==reference and pages.cursor()==anchor,"restore_without_advance")
		await choose_action(6)
		var quick:String=ui.system_hub.latest_quick()
		data.quick=quick
		check(not quick.is_empty() and ui.feedback._receipt.visible and "Q01" in ui.feedback._receipt.text,"quick_save_receipt")
		await snap("saved_page")
		if not quick.is_empty():
			var stored:Dictionary=game._read_slot(quick)
			check(stored.get("payload",{}).get("bookmark",{}).get("h12_cursor",-1)==anchor,"payload_anchor")
			await click(Vector2(640,425))
			await wait_s(.35)
			await choose_action(7)
			await wait_s(.35)
			check(pages.full()==line and pages.cursor()==anchor,"real_quick_restore_page")
			check(ui.feedback._receipt.visible and "Q01" in ui.feedback._receipt.text,"quick_load_receipt")
			await snap("loaded_page")
		var key_id:String=ui._favorite_key()
		if not ui.favorites.has(key_id):await press(actions._buttons[1])
		check(ui.favorites.has(key_id),"favorite_real_line")
		var before_skip:String=pages.full()
		await click(actions._buttons[3].get_global_rect().get_center())
		check(ui.mode=="快进","skip_on")
		await snap("skip")
		var advanced:=await wait_until(func()->bool:return game._state.get("kind")=="line" and pages.full()!=before_skip,4000)
		check(advanced,"skip_advanced")
		if ui.mode=="快进":await click(actions._buttons[3].get_global_rect().get_center())
		if ui.mode=="快进":ui.stop_fast_reading()
		check(ui.mode=="","skip_off")
		await wait_s(.33)
		await press(actions._buttons[10])
		if game._confirm.visible:await press(game._confirm.get_ok_button())
		var home:=await wait_until(func()->bool:return not game._playing and artwork.is_visible_in_tree(),6000)
		check(home and not artwork.get_node("Menu/Button2").disabled,"return_title_with_progress")
		if home:
			await press(artwork.get_node("Menu/Button5"))
			var gallery=ui.gallery
			var voice_tab:=find_button(gallery,"语音收藏")
			check(voice_tab!=null,"voice_tab")
			if voice_tab!=null:
				await press(voice_tab)
				await wait_until(func()->bool:return find_button(gallery,"查看收藏台词")!=null)
				var to_history:=find_button(gallery,"查看收藏台词")
				check(to_history!=null,"favorite_history_button")
				if to_history!=null:
					await press(to_history)
					var log_ui=game._navigation._speech_log
					await wait_until(func()->bool:return not log_ui._scanning)
					check(ui._history_from_gallery and log_ui.visible and log_ui._favorites_only and log_ui.total>0,"gallery_history")
					await snap("favorite_history")
					if log_ui.total>0:
						var jump=log_ui._rows.get_child(0).get_node("Jump")
						check(jump.focus_mode==Control.FOCUS_NONE and not game._playing,"title_jump_blocked")
					await press(log_ui.get_node("H12Heading/Back"))
					await wait_s(.3)
					var focused=get_window().gui_get_focus_owner()
					check(gallery.is_visible_in_tree() and gallery._tab=="voice" and focused==find_button(gallery,"查看收藏台词"),"restore_voice_tab_focus")
					await snap("favorite_return")
	finish()
