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

const Notes=preload("res://formal/ui/h12_notes.gd")
func snap(tag:String)->void:
	await RenderingServer.frame_post_draw
	var frame:=get_window().get_texture().get_image()
	data.frames[tag]=frame.save_png(folder.path_join(tag+".png"))
	report()

func drive()->void:
	while not is_instance_valid(game) or not game.is_node_ready() or not game._title_data_initialized:
		await get_tree().process_frame
	await wait_s(.6)
	await press(game._ui.artwork.get_node("Menu/Button2"))
	await wait_s(.55)
	if game._confirm.visible:
		await press(game._confirm.get_ok_button())
	await wait_s(1.)
	for count in 32:
		var ref:Dictionary=game._reference(game._state)
		var key:=Notes.key(ref)
		data.last=key
		if key==Notes.BOKU and game._state.get("kind")=="line":break
		if game._state.get("kind")=="line" or game._h12_chapter.visible:
			await click(Vector2(640,414))
		await wait_s(.32)
	await wait_s(.85)
	var note=game._ui.reader.reading_note
	check(data.last==Notes.BOKU and note.is_visible_in_tree() and note._body==Notes.NOTES[Notes.BOKU],"script_note")
	if not data.checks.script_note:
		await snap("miss")
		finish()
		return
	var heavy:=OS.get_environment("BACKEND_CASE")=="heavy"
	var updated:=heavy or OS.get_environment("BACKEND_CASE")=="white"
	var pages: Array=[]
	for label in note._pages:
		if label.text.is_empty(): continue
		if heavy:
			var face=label.get_theme_font("normal_font")
			check(face is FontVariation and is_equal_approx(face.variation_embolden,.625) and label.get_theme_constant("outline_size")==4 and label.get_line_count()<=2,"weight_"+str(pages.size()))
		pages.append([label.text,str(label.position),str(label.size),label.get_theme_font_size("normal_font_size"),label.get_theme_constant("outline_size")])
		check(label.get_theme_color("default_color")== (Color.WHITE if updated else Color("#103c5f")) and label.get_theme_color("font_outline_color")==(Color.BLACK if updated else Color.WHITE) and label.get_theme_constant("outline_size")>0,"page_"+str(pages.size()))
	data.layout=[str(note.get_global_rect()),pages,str(note._folio.get_global_rect())]
	check(note._folio.get_theme_color("font_color")== (Color.WHITE if updated else Color("#2d5575")) and note._folio.get_theme_color("font_outline_color")== (Color.BLACK if updated else Color.WHITE),"folio")
	if heavy:
		var digits=note._folio.get_theme_font("font")
		check(digits is FontVariation and is_equal_approx(digits.variation_embolden,.575) and note._folio.get_theme_constant("outline_size")==4,"folio_weight")
	await snap("bubble")
	check(note._current==0 and pages.size()==2,"page_one")
	for tick in 75:
		if note._current==1:break
		await wait_s(.1)
	check(note._current==1,"page_two")
	await snap("second")
	await press(note._question)
	await wait_s(.55)
	var sheet=game.get_node_or_null("SystemSheet")
	check(sheet!=null and sheet.visible,"clicked")
	if sheet==null:
		await snap("failed")
		finish()
		return
	var body:Label=sheet.card.get_node("Body")
	data.panel=[str(sheet.card.get_global_rect()),str(body.get_global_rect()),body.text,body.get_theme_color("font_color").to_html(),body.get_theme_color("font_outline_color").to_html(),body.get_theme_constant("outline_size"),body.get_theme_font_size("font_size"),body.get_theme_constant("line_spacing"),str(sheet.cancel.get_global_rect())]
	check(body.text==Notes.NOTES[Notes.BOKU] and not note.visible,"detail")
	await snap("detail")
	await press(sheet.cancel)
	await wait_s(.35)
	check(not game.has_node("SystemSheet") and Notes.key(game._reference(game._state))==Notes.BOKU,"returned")
	if updated:
		await test_cancel()
	finish()

func flat(b: Button)->bool:
	for state in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
		var style=b.get_theme_stylebox(state)
		if style is StyleBoxFlat and (style.border_width_left+style.border_width_right+style.border_width_top+style.border_width_bottom>0 or style.shadow_size>0 or style.draw_center):return false
	return true

func key(code:Key)->void:
	for down in [true,false]:
		var e:=InputEventKey.new()
		e.keycode=code
		e.physical_keycode=code
		e.pressed=down
		get_window().push_input(e)
		await get_tree().process_frame
	await wait_s(.16)

func test_cancel()->void:
	game._request_title()
	await wait_s(.5)
	var confirm=game._confirm
	var b: Button=confirm.get_cancel_button()
	var h=preload("res://formal/ui/h12.gd")
	check(confirm.visible and b.text=="取消" and b.icon==h.icon("back",21) and b.has_focus() and flat(b),"back_arrow_no_border")
	check(confirm.get_ok_button().get_theme_stylebox("focus").border_width_left==3,"accept_unchanged")
	await snap("return")
	await key(KEY_RIGHT)
	check(confirm.get_ok_button().has_focus(),"right")
	await key(KEY_LEFT)
	check(b.has_focus(),"left")
	await press(b)
	check(not confirm.visible and game._playing,"mouse_cancel")
	for msg in ["退出游戏？","覆盖这个存档？","读取此存档？","返回章节选择？","回到上一选项？","前往下一选项？"]:
		game._ask(msg,Callable())
		await wait_s(.28)
		check(confirm.visible and b.icon==h.icon("back",21) and b.has_focus() and flat(b),msg)
		await key(KEY_ESCAPE)
		check(not confirm.visible,"escape"+msg)
	var book=game._navigation
	check(flat(book._confirm_card.get_node("Cancel")) and book._confirm_card.get_node("Cancel").icon==h.icon("back",21),"chapter")
	check(flat(book._log_jump.get_cancel_button()),"history")
	var sys=preload("res://system/sheet.gd")
	var pane=sys.create(game,"切换阅读进度？","两套进度的存档、已读和鉴赏记录相互独立。","切换",Callable())
	await wait_s(.4)
	pane.cancel.grab_focus()
	await wait_s(.15)
	check(flat(pane.cancel),"system")
	await snap("system")
	await press(pane.cancel)
	var ui=preload("res://system/system_ui.gd")
	var item=ui.make_button("取消","secondary")
	add_child(item)
	check(flat(item),"settings")
	item.queue_free()
