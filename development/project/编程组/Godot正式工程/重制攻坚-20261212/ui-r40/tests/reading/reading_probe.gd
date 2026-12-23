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

func drive()->void:
	while not is_instance_valid(game) or not game.is_node_ready() or not game._title_data_initialized:
		await get_tree().process_frame
	await wait_s(.3)
	check(game._available,"ready")
	check(game._ui.artwork.get_node("Menu/Button2").disabled,"new_domain_continue_disabled")
	await snap("title")
	await press(game._ui.artwork.get_node("Menu/Button1"))
	var cutoff:=Time.get_ticks_msec()+27000
	while game._state.get("kind")!="line" and Time.get_ticks_msec()<cutoff:
		if game._presentation.movie_active():
			await wait_s(.55)
			if game._presentation.movie_active():await click(Vector2(640,421),MOUSE_BUTTON_RIGHT)
		elif game._h12_chapter.visible:await click(Vector2(640,421))
		await wait_s(.25)
	check(game._state.get("kind")=="line","first_line")
	if game._state.get("kind")!="line":
		await snap("stopped")
		finish()
		return
	await wait_s(.9)
	await snap("body")
	if game._ui.feedback.visible and game._ui.feedback.text=="已自动存档。":
		var receipt=game._ui.feedback
		data.autosave=[receipt._receipt.text,receipt.position.x,receipt.position.y]
		check(receipt._receipt.visible and receipt.position.y>765. and "A0" in receipt._receipt.text,"automatic_slot_receipt")
	var actions=game._ui.actions
	var body_rect:Rect2=game._message.get_global_rect()
	data.body_geometry=[body_rect.position.x,body_rect.position.y,body_rect.size.x,body_rect.size.y]
	check(body_rect.position.distance_to(Vector2(106.,839.)*8./9.)<.01 and body_rect.size.distance_to(Vector2(1088.,145.))<.01,"fixed_body")
	check(abs(actions._buttons[4].get_global_rect().position.y-912.)<1.,"strip")
	var count:int=game._navigation.history_size()
	for i in 14:
		if game._state.get("kind")=="line":
			await click(Vector2(640,430))
		await wait_s(.11)
		if game._navigation.history_size()>=maxi(3,count+2) and game._state.get("kind")=="line":break
	await wait_s(.5)
	await snap("advanced")
	check(game._navigation.history_size()>count,"logged_live_line")
	await press(actions._menu)
	check(game._ui.sidebar._target_open,"open_rail")
	await snap("rail")
	await press(game._ui.sidebar.get_node("Rows/SideSheet/Close"))
	check(not game._ui.sidebar._target_open,"close_rail")
	await press(actions._buttons[4])
	var history=game._navigation._speech_log
	check(game._overlay==game._navigation and history.visible,"open_history")
	await snap("history")
	if game._overlay==game._navigation and history.visible:
		if history.total>0:
			var entry:Dictionary=history._read(history.total-1)
			history.search.text=str(entry.get("text","")).left(3)
			history._start_filter()
			while history._scanning:await get_tree().process_frame
			check(history.total>=1,"text_search")
			await snap("searched")
			if history._rows.get_child_count()>0:
				var star=history._rows.get_child(0).get_node_or_null("Favorite")
				if star:
					await press(star)
					await press(history.favorites_tab)
					while history._scanning:await get_tree().process_frame
					check(history.total>=1,"log_favorite")
					await snap("favorites")
		await press(history.get_node("H12Heading/Back"))
		check(game._overlay==null,"back_to_reading")
	if game._overlay!=null:game._close_overlay()
	await press(actions._menu)
	await press(game._ui.sidebar._rows[3])
	await wait_s(.45)
	var cap=game._ui.capture
	check(game._overlay==cap and cap.visible,"screenshot_open")
	if cap.visible:
		await snap("capture")
		var frame_size:Vector2i=cap._frame.get_size()
		var preview_size:Vector2=cap._sample.texture.get_size()
		data.preview_geometry=[frame_size.x,frame_size.y,preview_size.x,preview_size.y]
		check(absf(preview_size.x*.75-preview_size.y)<1.01,"preview_fits_canvas")
		await press(cap.get_node("Sheet/Dialogue"))
		check(cap._mode==2,"screenshot_hide")
		await snap("clean_capture")
		cap._pictures_directory=func()->String:return folder
		await press(cap.get_node("Sheet/Export"))
		check(FileAccess.file_exists(cap._status.tooltip_text),"screenshot_file")
		var output:=Image.load_from_file(cap._status.tooltip_text)
		check(output!=null and output.get_size()==frame_size,"export_keeps_original_extent")
		await press(cap.get_node("Sheet/Close"))
	# Isolated widget checks use the real message content without advancing the live session.
	var log_before:int=game._navigation.history_size()
	var pages=game._ui.reader.pages
	var original:String=pages.body
	var pref:Dictionary=game._ui.values.duplicate()
	pref.text_size=48
	pref.line_spacing=24
	pages.style(pref,false)
	var text:String=original.repeat(maxi(5,ceili(480./maxf(1.,original.length()))))
	pages.begin(text)
	var rebuilt:=""
	var fits:=true
	var turns:=0
	while true:
		fits=fits and game._message.get_content_height()<=146
		rebuilt+=game._message.text
		turns+=1
		if not pages.turn():break
	check(fits and turns>1 and text==rebuilt,"measured_pages")
	check(log_before==game._navigation.history_size(),"page_turn_keeps_row")
	var cursor:int=pages.cursor()
	pages.style(game._ui.values,false)
	pages.begin(text,cursor)
	check(pages.cursor()<=cursor and pages.ranges[pages.page].y>cursor,"reflow_anchor")
	pages.begin(original)
	var note=game._ui.reader.reading_note
	var notes=load("res://formal/ui/h12_notes.gd")
	note.present(notes.NOTES[notes.BOKU],true)
	await wait_s(.6)
	await snap("bubble")
	var index:int=note._current
	var samples:Array[float]=[]
	var last:=Time.get_ticks_usec()
	cutoff=Time.get_ticks_msec()+5200
	while index==note._current and Time.get_ticks_msec()<cutoff:
		await RenderingServer.frame_post_draw
		var now:=Time.get_ticks_usec()
		samples.append((now-last)/1000.)
		last=now
	await snap("bubble_turn")
	data.note_frame_ms=samples.slice(maxi(0,samples.size()-12))
	check(note._current>index,"bubble_turn")
	note.present(notes.NOTES["OT/s03_16a.sob/line-421"],true)
	await wait_s(.4)
	check(note._current==0 and note._elapsed<1.2,"bubble_replace")
	note.retire()
	# Verify choice geometry on the live UI with measured text from this run, isolated from story state.
	var rows=load("res://dialogue/h12_rows.gd").new()
	rows.size=Vector2(1280,960)
	game.add_child(rows)
	var style=load("res://formal/ui/story_choice_style.gd")
	for i in 7:
		var b:=Button.new()
		b.text=original.left(18 if i%2 else 12)
		rows.add_child(b)
	for b in rows.get_children():
		style.configure(b,1280,false)
		style.update_guide(b,b.get_index()==1,false,"cg" if b.get_index() in [1,3] else "")
	rows.set_mode(true)
	rows.get_child(0).grab_focus()
	await wait_s(.28)
	await snap("widget_7")
	var r:Rect2=rows.get_child(0).get_rect()
	for b:Button in rows.get_children():r=r.merge(b.get_rect())
	check(r.get_center().distance_to(Vector2(640,480))<1.2,"choice_center")
	var selected:Button=rows.get_child(1)
	check(selected.get_node("Guide").visible and selected.get_node("CG").visible,"simultaneous_marks")
	rows.queue_free()
	await get_tree().process_frame
	# Return through a real, age-filtered bookmark in this disposable progress domain.
	await press(actions._buttons[4])
	check(game._overlay==game._navigation and history.total>0,"open_log_again")
	if history.visible and history.total>0:
		var row=history._rows.get_child(0)
		var quote:String=history._read(0).text
		var voice=row.get_node_or_null("Voice")
		check(voice!=null,"log_voice_available")
		if voice:
			await press(voice)
			check(history._voice.playing and history._voice.stream!=null,"log_voice_started")
			await snap("voice")
		var jump=row.get_node("Jump")
		await press(jump)
		check(game._navigation.has_confirmation() and not history._voice.playing,"jump_prompt_stops_voice")
		if game._navigation.has_confirmation():
			await snap("jump_confirm")
			await press(game._navigation._cancel)
			check(not game._navigation.has_confirmation() and game._navigation.visible,"cancel_jump")
			await press(jump)
			if game._navigation.has_confirmation():
				await press(game._navigation._accept)
				var until:=Time.get_ticks_msec()+7500
				while game._overlay!=null and Time.get_ticks_msec()<until:
					await get_tree().process_frame
			check(game._overlay==null and game._state.get("kind")=="line" and pages.full()==quote,"jump_to_archived_line")
			await snap("jumped")
	finish()

