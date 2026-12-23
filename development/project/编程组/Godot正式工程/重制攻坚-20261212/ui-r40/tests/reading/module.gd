extends Node
const H=preload("res://formal/ui/h12.gd")
const Pages=preload("res://dialogue/h12_pages.gd")
const Controls=preload("res://dialogue/dialogue_controls.gd")
const Rows=preload("res://dialogue/h12_rows.gd")
const Style=preload("res://formal/ui/story_choice_style.gd")
const Bubble=preload("res://formal/ui/h12_reading_note.gd")
const Notes=preload("res://formal/ui/h12_notes.gd")
const Bindings=preload("res://system/bindings.gd")
class PromptHost extends Control:
	var reader
	var hub
	var _playing:=true
	var _overlay
	var _confirm:={"visible":false}
	var _progress_modes:={"busy":false}
	var _opening_handoff:={}
	var _completion:={"visible":false}
	var _storage_busy:=false
	var _slots:=Control.new()
	var _chapter_skip_menu:={}
	var _chapter_line:={}
	var _story_ui_hidden:=false
	var _held_gestures:={}
	var _toolbar:={"visible":true}
	var consumed:=0
	func _physical_gesture(event:InputEvent)->String:
		return preload("res://formal/cinema_gesture.gd").physical_key(event)
	func _cinema_owns_input()->bool:return false
	func _input(event:InputEvent)->void:
		if hub!=null and reader.pending_choice():
			if hub.consume(event) or reader.toggle_page(event):
				get_viewport().set_input_as_handled()
				consumed+=1
	var _state:={"kind":"choice"}
	var _revealed:=0.
	var _message:RichTextLabel
	var _choice:=Control.new()
	var _choice_rows:=Control.new()
	var _focused:=false
	func _focus_first(_rows:Control)->void:_focused=true

class FakeHistory extends RefCounted:
	func prelude_log_size()->int:return 2
class FakeLibrary extends RefCounted:
	var _history:=FakeHistory.new()
	func _age_log_row(row:int,is_prelude:bool)->Dictionary:
		if row==0 or not is_prelude:return {"text":"全年龄模式下隐藏此句。","can_jump":false}
		return {"id":"prelude","favorite_key":"prelude","speaker":"旁白","text":"前奏诗原句"}
class FakeHub extends RefCounted:
	var host={"_navigation":FakeLibrary.new()}
	var ui={"_history_from_gallery":true,"favorites":{"main":true,"prelude":true}}
	func wheel_scale()->float:return 1.

var failures:PackedStringArray=[]
var checks:=0
var stage:=Control.new()

func _ready() -> void:
	add_child(stage)
	stage.size=Vector2(1280,960)
	test.call_deferred()

func check(ok:bool,desc:String)->void:
	checks+=1
	if not ok:
		failures.append(desc)
		print("FAIL ",desc)

func test() -> void:
	for key in ["asuka","naru","kyo","ai","misaki","kobato","hiyoko","bird","common","prelude","ota","otr","np"]:
		check(H.sticker(key)!=null,"sticker "+key)
	check(H.twin()!=null and H.paper_texture()!=null,"backdrops")
	var button_count:=0
	var title=load("res://formal/ui/title_panel.tscn").instantiate()
	stage.add_child(title)
	title.startup_notice(false)
	check(title.startup_notice_active(),"startup")
	title.dismiss_startup_notice()
	for btn in title.get_node("Artwork/Menu").get_children():
		check(abs(btn.size.x-192.*8./9.)<.01,"menu width")
		button_count+=1
	check(button_count==7,"menu count")
	var first_button=title.get_node("Artwork/Menu/Button1")
	var products=title.get_node("Artwork/Products")
	check(first_button.find_prev_valid_focus()==products and products.find_next_valid_focus()==first_button,"tab to product")
	products.grab_focus()
	check(products.has_focus() and not title.get_node("Artwork")._wash.visible,"product keyboard focus")
	first_button.grab_focus()
	check(first_button.has_focus() and title.get_node("Artwork")._wash.visible,"product focus return")
	title.get_node("Card/Actions/Load").hide()
	title.get_node("Card/Actions/Settings").hide()
	var entries:Array[Dictionary]=[{"id":"main","label":"本篇 · 我们没有翅膀"},{"id":"prelude-intake","label":"我们没有翅膀 前奏诗"}]
	title.set_products(entries,false)
	title.show_products()
	await get_tree().process_frame
	await get_tree().process_frame
	var card:Control=title.get_node("Card")
	check(card.visible and card.get_rect().get_center().distance_to(Vector2(640,480))<.6,"centered product panel")
	check(title.get_node("Backdrop").texture==title.get_node("Artwork/TwinCity").texture,"reuse title art behind products")
	check(title._buttons.main.has_focus() and card.get_node("Products").get_child_count()==2,"two available products")
	var base_height:=card.size.y
	title.set_status("未能读取本篇数据。")
	await get_tree().process_frame
	await get_tree().process_frame
	check(card.size.y>base_height and card.get_rect().get_center().distance_to(Vector2(640,480))<.6,"error status without overlap")
	title.show_menu()
	check(first_button.has_focus() and not card.visible and not title.get_node("Shade").visible,"return from products")
	title.hide()
	var msg:=RichTextLabel.new()
	stage.add_child(msg)
	var side=load("res://dialogue/sidebar.tscn").instantiate()
	side.name="Sidebar"
	stage.add_child(side)
	var controls=Controls.new()
	stage.add_child(controls)
	controls.mount_choice_jumps(stage)
	controls.set_context("01　／　序章",false,"",true,true,"line")
	controls.set_choice_jump_enabled(true,false,true,true)
	controls.set_selection(false,"自动")
	controls._process(.6)
	controls.set_context("01　／　序章",false,"",true,true,"line")
	check(controls._timer>.5,"same chapter timer")
	var trial:=Control.new()
	stage.add_child(trial)
	trial.size=Vector2(1280,960)
	var preview=Controls.new()
	trial.add_child(preview)
	preview.mount_choice_jumps(trial)
	preview.set_selection(false,"")
	preview.set_choice_jump_enabled(false,false,true,true)
	check(preview._choice_jump_layer.visible and preview._choice_jumps[0].disabled,"standalone trial toolbar")
	trial.free()
	var pages=Pages.new()
	pages.attach(msg,controls._marker)
	var note=Notes.NOTES[Notes.BOKU]
	for face in ["黑体","汇文正楷","宋体"]:
		for px in [20,34,48,56]:
			for spacing in [0,12,28]:
				pages.style({"text_size":px,"font_family":face,"line_spacing":spacing},false)
				var full:String=(note+" 僕(boku)\n").repeat(7)+note
				pages.begin(full)
				var offsets:Array[int]=[]
				var rebuilt:=""
				while true:
					rebuilt+=msg.text
					offsets.append(pages.cursor())
					check(msg.get_content_width()<=pages.AREA.x+1.,"width %s/%d/%d"%[face,px,spacing])
					check(msg.get_content_height()<=pages.AREA.y+1. or msg.get_line_count()==2 and msg.text.ends_with("\n"),"height %s/%d/%d: %d"%[face,px,spacing,msg.get_content_height()])
					if not pages.turn():break
				check(rebuilt==full,"text %s/%d/%d"%[face,px,spacing])
				pages.begin(full,offsets[-1])
				check(not pages.more() and pages.cursor()==offsets[-1],"restore cursor")
	var reader=load("res://formal/ui/h12_reader.gd").new()
	var fake=PromptHost.new()
	reader.reading_note.attach(stage)
	reader.host=fake
	reader.ui={"values":{"auto_focus":true},"actions":controls,"elapsed":0.}
	reader.pages=pages
	fake._message=msg
	stage.add_child(fake._choice)
	fake._choice.add_child(fake._choice_rows)
	fake._choice.hide()
	pages.style({"text_size":40,"line_spacing":22},false)
	pages.begin(note.repeat(10))
	reader.start_prompt(false)
	check(reader.pending_choice(),"long choice hidden")
	while reader.pending_choice():
		if not reader.advance_page():
			check(false,"choice turn failed")
			break
		check(fake._choice.visible==(not pages.more()),"last page visibility")
		check(fake._focused==(not pages.more()),"last page keyboard focus")
	check(not reader.advance_page() and fake._focused,"no extra page")
	_test_dispatch(fake,reader,side,note)
	reader.reading_note.free()
	var bubble=Bubble.new()
	bubble.attach(stage)
	bubble.configure({"note_interval":4.,"note_duration":8.})
	bubble.present(note)
	print("Bubble ",bubble.size," pages ",bubble._folio.get_meta("total"))
	check(bubble._folio.get_meta("total")>1,"multi-page")
	bubble._elapsed=4.1
	bubble._process(0.)
	check(bubble._current==1,"page turn")
	bubble.present("刚好一行")
	check(bubble._current==0 and bubble._elapsed==0. and bubble._duration==8.,"replacement")
	bubble.expose(false)
	bubble._process(.1)
	check(bubble._elapsed==0.,"pause note")
	bubble.configure({"note_mode":"仅图标"})
	check(bubble.shown_at==-1,"icon only")
	bubble.expose(true)
	bubble.present(note,true)
	check(bubble.shown_at>=0,"force")
	bubble._elapsed=100.
	bubble._process(0.)
	check(bubble.shown_at==-1,"retire")
	for n in range(1,8):
		for long in [false,true]:
			var rows=Rows.new()
			stage.add_child(rows)
			rows.size=Vector2(1280,960)
			for i in n:
				var bt=Button.new()
				bt.text=note.left(25 if long and i%2==0 else 10)
				rows.add_child(bt)
			for bt in rows.get_children():
				Style.configure(bt,0,false)
				Style.update_guide(bt,true,true,"cg")
			rows.set_mode(true)
			await get_tree().process_frame
			await get_tree().process_frame
			var bounds:=Rect2()
			for bt in rows.get_children():
				var r:Rect2=bt.get_rect()
				bounds=bounds.merge(r) if bounds.has_area() else r
				check(bt.get_node("Words").size.y<=bt.size.y+.1,"word height")
				check(bt.get_node("Guide").visible and bt.get_node("CG").visible,"two marks")
			check(bounds.get_center().distance_to(Vector2(640,480))<1.2,"center n%d %s %s"%[n,long,bounds])
			if n in [3,7]:print("layout ",n," ",long," ",bounds)
			rows.free()
	var punctuation="比如说，小孩子当中，管自己叫“僕(boku)”"
	var split_text:=Style._balance(punctuation,H.sans(),20,300)
	check("\n" in split_text and not "\n，" in split_text and split_text.replace("\n","")==punctuation,"punctuation wrap")
	var history=load("res://formal/ui/speech_log.tscn").instantiate()
	stage.add_child(history)
	history.open_history(8,func(n):return {"text":note.repeat(n+1),"speaker":"测试","id":str(n),"title":"目标章节"})
	history.search.text="目标章节"
	history._start_filter()
	while history._scanning:await get_tree().process_frame
	check(history.total==8,"chapter search")
	var row=history._rows.get_child(0)
	check(row.has_node("NoVoice") and not row.has_node("Voice"),"unavailable audio target")
	if row.has_node("NoVoice"):row.get_node("NoVoice").activated.emit()
	check("音频" in history.notice.text,"unavailable audio feedback")
	history._filter_favorites(true)
	while history._scanning:await get_tree().process_frame
	check(history.total==0 and history._empty.get_node("EmptyArchive").visible,"empty favorites")
	history.search.text=""
	history.hub=FakeHub.new()
	history.open_history(1,func(_n):return {"id":"main","favorite_key":"main","speaker":"旁白","text":"本篇原句"})
	while history._scanning:await get_tree().process_frame
	check(history._favorites_only and history.total==2,"both gallery archives excluding protected")
	check(history._read(0).id=="prelude" and history._read(1).id=="main","gallery row mapping")
	check(history._rows.get_child(0).get_node("Jump").focus_mode==Control.FOCUS_NONE,"gallery read only")
	history.hub=null
	history.dismiss()
	var capture=load("res://dialogue/screenshot_panel.gd").new()
	stage.add_child(capture)
	var first=Image.create_empty(128,96,false,Image.FORMAT_RGBA8)
	var second=Image.create_empty(128,96,false,Image.FORMAT_RGBA8)
	capture.present(first)
	check(capture._frame==first and capture._toggle.disabled and not capture._last_button.visible,"one frame")
	capture._frames.append(first)
	capture._frames.append(second)
	capture._present_frames()
	capture._toggle_dialogue()
	check(capture._frame==second and not capture._toggle.disabled,"hide dialogue")
	capture._open_enlarged()
	check(capture._enlarged.visible and not capture._sheet.visible,"enlarged")
	capture.cancel()
	check(not capture._enlarged.visible and capture._sheet.visible,"cancel to preview")
	capture._previous=first
	capture._toggle_last()
	check(capture._frame==first and capture._toggle.disabled,"previous frame")
	capture._previous_domain="other"
	capture._present_frames()
	check(capture._previous==null and not capture._last_button.visible,"previous frame domain isolation")
	capture.close()
	check(capture.preview_region(Vector2i(1920,1080))==Rect2i(240,0,1440,1080),"widescreen adaptation")
	check(capture.preview_region(Vector2i(1024,1024))==Rect2i(0,128,1024,768),"tall adaptation")
	check(capture.preview_region(Vector2i(1440,1080))==Rect2i(0,0,1440,1080),"full canvas")
	capture.present(Image.create_empty(192,108,false,Image.FORMAT_RGB8))
	capture._story_canvas=true
	capture._refresh()
	check(capture._sample.texture.get_size()==Vector2(144,108) and capture._frame.get_size()==Vector2i(192,108),"preview atlas only")
	capture.close()
	var ui=load("res://formal/ui/player_ui.gd")
	var notice=load("res://formal/ui/h12_notice.gd").new()
	stage.add_child(notice)
	for pair in [["quick","Q01"],["quick-02","Q02"],["quick-12","Q12"],["auto-02","A02"],["auto-06","A06"],["bad",""]]:
		check(ui._slot_suffix(pair[0])==("　"+pair[1] if not pair[1].is_empty() else ""),"actual key "+pair[0])
	notice.present("已自动存档。",["自动存档完成　A02","","save"],true,"")
	check(notice._receipt.visible and notice._receipt.text.ends_with("A02") and notice.position.y>790. and not notice._dismiss.visible,"bottom receipt")
	notice.present_load("正在恢复快速档……","","Q01")
	check(notice._busy.visible and "Q01" in notice._busy.get_node("Operation").text,"load badge")
	notice.present("已读取快速存档。",["已读取快速存档　Q01","","load"],true,"")
	check(notice._receipt.visible and not notice._busy.visible and notice.size.y<64. and notice.position.y>790.,"handoff from load")
	print("Reading checks ",checks," failures ",failures.size())
	stage.queue_free()
	await get_tree().process_frame
	get_tree().quit(0 if failures.is_empty() else 1)

func _test_dispatch(fake:PromptHost,reader,side:Control,note:String)->void:
	stage.add_child(fake)
	fake.add_child(fake._slots)
	var hub=load("res://system/hub.gd").new()
	fake.add_child(hub)
	hub.set_process(false)
	hub.set_process_input(false)
	hub.host=fake
	fake.reader=reader
	fake.hub=hub
	reader.ui.sidebar=side
	reader.ui.feedback=side
	reader.ui.pending_quick_load=null
	reader.ui.system_hub=hub
	reader.ui.reader=reader
	reader.ui.values.merge({"bindings":Bindings.swap(Bindings.swap(Bindings.defaults(),"keyboard",0,KEY_K),"gamepad",0,JOY_BUTTON_RIGHT_SHOULDER),"wheel_down_advance":false,"wheel_sensitivity":.6})
	hub.ui=reader.ui
	var pages=reader.pages
	pages.begin(note.repeat(10))
	var start:int=pages.ranges[-3].x
	pages.begin(note.repeat(10),start)
	fake._choice.hide()
	fake._focused=false
	reader.start_prompt(false)
	var page:int=pages.page
	var wheel:=InputEventMouseButton.new()
	wheel.position=Vector2(640,412)
	wheel.global_position=wheel.position
	wheel.button_index=MOUSE_BUTTON_WHEEL_DOWN
	wheel.pressed=true
	get_window().push_input(wheel,true)
	check(fake.consumed==1 and pages.page==page,"choice wheel disabled")
	var key:=InputEventKey.new()
	key.keycode=KEY_ENTER
	key.physical_keycode=KEY_ENTER
	for down:bool in [true,false]:
		key.pressed=down
		get_window().push_input(key,true)
	check(fake.consumed==3 and pages.page==page,"choice no fallback Enter")
	key.keycode=KEY_K
	key.physical_keycode=KEY_K
	key.pressed=true
	get_window().push_input(key,true)
	key.echo=true
	get_window().push_input(key,true)
	check(fake.consumed==5 and pages.page==page,"choice K held")
	key.echo=false
	key.pressed=false
	get_window().push_input(key,true)
	get_window().push_input(key,true)
	check(fake.consumed==7 and pages.page==page+1 and not fake._choice.visible,"choice K exactly one")
	var touch:=InputEventScreenTouch.new()
	touch.position=Vector2(640,412)
	touch.pressed=true
	get_window().push_input(touch,true)
	touch.pressed=false
	touch.canceled=true
	get_window().push_input(touch,true)
	check(fake.consumed==9 and pages.page==page+1,"choice cancel release")
	var pad:=InputEventJoypadButton.new()
	pad.button_index=JOY_BUTTON_RIGHT_SHOULDER
	pad.pressed=true
	get_window().push_input(pad,true)
	check(fake.consumed==10 and not fake._choice.visible,"choice RB held")
	pad.pressed=false
	get_window().push_input(pad,true)
	check(fake.consumed==11 and pages.page==page+2 and fake._choice.visible and fake._focused and not reader.pending_choice(),"choice RB release shows last page only")
	fake._choice.hide()
	fake._focused=false
	pages.begin(note.repeat(10),start)
	reader.start_prompt(false)
	reader.ui.values.wheel_down_advance=true
	get_window().push_input(wheel,true)
	check(fake.consumed==12 and pages.page==page+1,"choice wheel enabled")
	print("Choice events consumed ",fake.consumed)
	hub.ui=null
	hub.host=null
	fake.reader=null
	fake.hub=null
	reader.ui={}
	reader.host=null
	fake.free()
