extends SceneTree
const H=preload("res://formal/ui/h12.gd")
const Rows=preload("res://dialogue/h12_rows.gd")
const Style=preload("res://formal/ui/story_choice_style.gd")
const Actions=preload("res://dialogue/dialogue_controls.gd")
const Quick=preload("res://dialogue/sidebar.tscn")
const Pager=preload("res://dialogue/h12_pages.gd")
const F=preload("res://formal/ui/h12_confirm.gd")
var passed := 0
var failed := 0
func _init() -> void:
	call_deferred("_run")
func check(k:String,ok:bool) -> void:
	if not ok:
		failed+=1
		print("FAILED ",k)
	else: passed+=1
func _run()->void:
	var title:=Control.new()
	root.add_child(title)
	title.size=Vector2(1280,960)
	var m:=RichTextLabel.new()
	title.add_child(m)
	var a:=Actions.new()
	title.add_child(a)
	var sidebar=Quick.instantiate()
	title.add_child(sidebar)
	a.mount_choice_jumps(title)
	a.set_context("第一章",false,"",true,true,"line")
	a.set_selection(false,"自动")
	a.set_choice_jump_enabled(true,false,true,true)
	sidebar._slide_to(true)
	sidebar._slide_to(false)
	var confirm:=F.new()
	title.add_child(confirm)
	confirm.dialog_text="测试提示"
	confirm.popup_centered()
	confirm._finish(false)
	var p:=Pager.new()
	p.attach(m,a._marker)
	var text:="「窗外的街道上落着雪，抬头却能看到一片晴朗的天空。」"
	for px in [24,32,40]:
		for font in ["汇文正楷","宋体","黑体"]:
			for lead in [4,10,22]:
				p.style({"font_family":font,"text_size":px,"line_spacing":lead},false)
				for fixture:String in [text,("\n"+text).repeat(3),(text+"\n\n").repeat(7),("甲\n乙\n丙\n丁\n戊\n己\n庚\n辛\n壬\n癸\n"),text.repeat(11),("　段首　标点…（括号）  Leading  spaces, mixed letters. \n").repeat(9)]:
					p.begin(fixture)
					var got:=""
					var ok:=true
					while true:
						got+=m.text
						ok=ok and m.get_content_height()<=m.size.y and m.get_content_width()<=m.size.x
						if not p.turn():break
					check("%s/%d/%d/%d %d=>%d %s"%[font,px,lead,fixture.length(),fixture.length(),got.length(),str(p.ranges)],got==fixture and ok)
	p.style({"font_family":"汇文正楷","text_size":40,"line_spacing":22},false)
	var hard := ("一行\n\n二行\n\n"+text).repeat(7)
	p.begin(hard)
	var preserved:=""
	var blank:=false
	while true:
		preserved+=m.text
		blank=blank or m.text.strip_edges().is_empty()
		if not p.turn():break
	if blank:
		print("ranges ",p.ranges)
		for x:String in ["一行\n\n","一行\n","\n二行\n","\n二行","\n\n二行"]:
			m.text=x
			print("length ",x.length()," height ",m.get_content_height()," width ",m.get_content_width())
	check("hard breaks stay on measured pages",not blank and preserved==hard)
	var scroll:=ScrollContainer.new()
	title.add_child(scroll)
	H.rect(scroll,0,88,1280,541)
	scroll.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED
	var rows:=Rows.new()
	scroll.add_child(rows)
	rows.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	for n in range(1,8):
		var b:=Button.new()
		b.text="顺着车站旁的那条小路绕到商店街的另一侧去" if n==2 else "去车站附近看看"
		rows.add_child(b)
		Style.configure(b,1280,n==2)
		for button:Button in rows.get_children():
			Style.update_guide(button,button.get_index()==1)
		rows.set_mode(true)
		await process_frame
		await process_frame
		var boxes:Array[Rect2]=[]
		var valid:=true
		for opt:Button in rows.get_children():
			var rect:=opt.get_global_rect()
			for prev:Rect2 in boxes:
				if prev.intersects(rect):valid=false
			valid=valid and rect.position.y>=100 and rect.end.y<=631 and rect.position.x>=0 and rect.end.x<=1280
			boxes.append(rect)
		print("choices ",n," ",boxes)
		check("choice"+str(n),valid)
	print("UNIT_RESULT ",passed,"/",passed+failed)
	title.queue_free()
	await create_timer(.35).timeout
	quit(0 if failed==0 else 1)
