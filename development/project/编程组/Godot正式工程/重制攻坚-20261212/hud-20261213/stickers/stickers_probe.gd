extends SceneTree
## Headless checks on the frozen overlay. Inputs are local fixtures, never player saves.
const Book := preload("res://flowchart/flow_library.gd")
const UI := preload("res://flowchart/flow_ui.gd")
const Sys := preload("res://system/system_ui.gd")
const Nav := preload("res://formal/navigation.gd")
const Paths := preload("res://formal/data_paths.gd")
const H := preload("res://formal/ui/h12.gd")
const Archive := preload("res://gallery/gallery.gd")
const Listen := preload("res://gallery/listen.gd")
const Settings := preload("res://system/settings.tscn")
const History := preload("res://formal/ui/speech_log.tscn")
const CAST := {"asuka":["渡来明日香","明日香"],"kyo":["山科京","京"],
	"hiyoko":["玉泉日和子","日和子"],"naru":["凤鸣","鸣","鳳鳴","鳴"],
	"ai":["香田亚衣","亚衣","香田亜衣","亜衣"],"kobato":["羽田小鸠","小鸠","羽田小鳩","小鳩"],
	"misaki":["林田美咲","美咲"]}
var checks := 0
var errors := 0
var visits := {}
var stages := []
var textures := {}

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		errors += 1
		print("FAIL ",label)

func icon(node: TextureRect, key: String, size: Vector2, place: String, text: Control = null) -> void:
	var label := place+"/"+key
	check(node != null,label+" exists")
	if node == null:
		return
	var host := node.get_parent() as Control
	check(node.texture == textures[key],label+" full source shared")
	check(node.material == null and node.self_modulate==Color.WHITE,label+" no mask or tint")
	check(node.stretch_mode==TextureRect.STRETCH_KEEP_ASPECT_CENTERED and node.expand_mode==TextureRect.EXPAND_IGNORE_SIZE,label+" aspect")
	check(node.texture_filter==CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS,label+" filter")
	check(node.size.is_equal_approx(size) and Rect2(Vector2.ZERO,host.size).encloses(node.get_rect()),label+" bounds")
	check(node.mouse_filter==Control.MOUSE_FILTER_IGNORE and node.focus_mode==Control.FOCUS_NONE,label+" input")
	if text:
		check(not node.get_rect().intersects(text.get_rect()),label+" text gap")
	visits[place]=int(visits.get(place,0))+1

func photo(parent: Control, key: String) -> TextureRect:
	for child in parent.get_children():
		if child is TextureRect and child.texture==textures[key]:
			return child
	return null

func assets() -> void:
	var box := Control.new()
	root.add_child(box)
	box.size=Vector2(244,50)
	for key: String in CAST:
		var path := "res://flowchart/art/chapter_stickers/"+key
		var large: Texture2D=load(path+".png")
		var tiny: Texture2D=load(path+"-74.png")
		var tex:=Book.art(key)
		textures[key]=tex
		check(large.get_height()>400 and tiny.get_height()==47,key+" imported sizes")
		var original:=large.get_image()
		var sample:=tex.get_image()
		print("MIP ",key," ",tex.get_class()," texture flag ",tex.has_mipmaps()," image levels ",sample.get_mipmap_count()," imported ",original.get_mipmap_count())
		check(tex.get_size()==large.get_size() and sample.has_mipmaps() and sample.get_mipmap_count()>=8,key+" levels")
		if original.is_compressed():
			original.decompress()
		if sample.is_compressed():
			sample.decompress()
		original.clear_mipmaps()
		sample.clear_mipmaps()
		check(sample.get_data()==original.get_data() and sample.detect_alpha()!=Image.ALPHA_NONE,key+" unmodified RGBA")
		check(Archive.L.NAMES[key]==CAST[key][0] and Book.SHORT[key]==CAST[key][1],key+" name")
		for alias: String in CAST[key]:
			check(Sys.PORTRAITS[alias]==key,alias+" mapping")
		var branch := UI.route_portrait(box,key,Rect2(1,4,42,42))
		icon(branch,key,Vector2(42,42),"branch-button")
		print("SOURCE ",key," ",CAST[key]," full ",large.get_size()," small ",tiny.get_size()," mip ",tex.has_mipmaps())
	box.free()
	stages.append("assets")

func flow() -> void:
	var nav:=Nav.new()
	root.add_child(nav)
	await process_frame
	var bound:=nav.configure(Paths.flow_dir(),Paths.root(),Callable(),null,Paths.flow_dir().path_join("chapter-directory-r01.json"))
	check(bound,"navigation data")
	if not bound:
		nav.free()
		return
	nav.bind_cleared_chapters(func():return true,func(_id):return {"available":true})
	nav.bind_entry_availability(func(e):return e.kind=="prelude")
	nav.bind_flow_guide_context(func():return {"1":0,"2":0,"3":0,"681":0})
	nav.bind_flow_guide_gallery(func():return {},func():return "cleared",func(_n):return false)
	nav.begin_epoch("G7-stickers")
	nav.open_flow("common")
	await process_frame
	var screen=nav._flow_screen
	var sheets=screen._sheets
	for key: String in CAST:
		var route: Button=screen._route_buttons[key]
		icon(photo(route,key),key,Vector2(47,47),"routes",route.get_node("Caption"))
		check(route.get_meta("ui_tone","")=="page",key+" route tone")
	for special in ["common","prelude"]:
		var emblem: TextureRect=screen._route_buttons[special].get_child(0)
		check(emblem.texture==H.icon("quill" if special=="common" else "seal",100) and emblem.material!=null,special+" badge preserved")
	for key: String in CAST:
		screen._guide_button.pressed.emit()
		await process_frame
		await process_frame
		check(sheets._ring_buttons.size()==8,key+" wheel size")
		var button: Button=sheets._ring.get_node("Hero_"+key)
		button.grab_focus()
		await process_frame
		icon(photo(button,key),key,Vector2(69,69),"wheel",button.get_node("HeroName"))
		check(button.has_focus() and button.get_meta("aim",false) and button.get_meta("ui_tone","")=="page",key+" wheel focus")
		check(sheets._hero.texture==load("res://flowchart/art/guide_faces/"+key+".png") and sheets._hero.size==Vector2(212,212),key+" unchanged center")
		check(sheets._hero_name.text==CAST[key][0],key+" full wheel name")
		button.pressed.emit()
		await process_frame
		check(nav.flow_guide_hero()==key and screen._target_hero.visible and not sheets.visible,key+" target committed")
		icon(screen._target_hero,key,Vector2(39,39),"current-guide",screen._guide_name)
	screen._guide_button.pressed.emit()
	await process_frame
	var clear: Button=sheets._ring.get_node("Hero_")
	clear.grab_focus()
	await process_frame
	check(sheets._hero.texture==H.icon("compass",140),"reset center")
	clear.pressed.emit()
	await process_frame
	check(not screen._target_hero.visible and nav.flow_guide_hero().is_empty(),"target reset")
	nav.queue_free()
	await process_frame
	await process_frame
	stages.append("flow")

func voices() -> void:
	var settings=Settings.instantiate()
	root.add_child(settings)
	settings.show()
	for pass_index in 2:
		H.contrast=pass_index==1
		settings._activate(4)
		await process_frame
		await process_frame
		for key: String in CAST:
			var card: Control=settings.find_child("Role_"+("miyako" if key=="kyo" else key),true,false)
			var who: Label
			for child in card.get_children():
				if child is Label and child.text==CAST[key][0]:
					who=child
			check(who!=null and card.is_visible_in_tree() and card.find_children("Avatar*","TextureRect",false,false).size()==1,key+" lazy card")
			icon(card.get_node_or_null("Avatar"),key,Vector2(52,52),"settings",who)
		settings._activate(0)
		await process_frame
	H.contrast=false
	settings.free()
	stages.append("settings")

func speech() -> void:
	var history=History.instantiate()
	root.add_child(history)
	var rows: Array[Dictionary]=[]
	for key: String in CAST:
		for speaker: String in CAST[key]:
			rows.append({"speaker":speaker,"text":"试排","id":"fixture"+str(rows.size()),"cast":key})
	for other in ["","旁白","配角"]:
		rows.append({"speaker":other,"text":"试排","id":"fixture"+str(rows.size()),"cast":""})
	history.open_history(rows.size(),func(i):return rows[i],func(_id):return true)
	for i in 12:
		await process_frame
	check(history._rows.get_child_count()==rows.size(),"all formal history rows")
	for i in rows.size():
		var row: Control=history._rows.get_child(i)
		var key: String=rows[i].cast
		if not key.is_empty():
			icon(row.get_node_or_null("Avatar"),key,Vector2(56,56),"formal-log",row.get_node("Speaker"))
			check(row.has_node("Voice") and row.has_node("Jump"),key+" history targets")
		else:
			check(row.has_node("Pen" if rows[i].speaker=="配角" else "Quill") and not row.has_node("Avatar"),"special "+rows[i].speaker)
	history.free()
	stages.append("speech")

func archive() -> void:
	var gallery:=Archive.new()
	root.add_child(gallery)
	gallery.configure_access({},"cleared",Callable())
	gallery.configure_catalog([],Callable(),Callable())
	for tab in ["cg","recall","shelf"]:
		gallery.select_entry(tab,"asuka")
		gallery.open_gallery()
		await process_frame
		await process_frame
		for key: String in CAST:
			var row: Button
			for child in gallery._content.get_children():
				if child is Button and child.accessibility_name==CAST[key][0]:
					row=child
					break
			check(row!=null,tab+" row "+key)
			if not row:
				continue
			var caption: Label
			for child in row.get_children():
				if child is Label and child.text==CAST[key][0]:
					caption=child
			check(caption!=null and row.get_meta("ui_tone","")=="page",tab+" text and tone "+key)
			icon(photo(row,key),key,Vector2(74,59) if tab=="shelf" else Vector2(44,44),tab,caption)
		gallery.close()
		await process_frame
	gallery.free()
	var pane:=Control.new()
	root.add_child(pane)
	var listen:=Listen.new()
	pane.add_child(listen)
	var rows: Array=[]
	for key: String in CAST:
		for speaker: String in CAST[key].slice(0,2):
			rows.append({"speaker":speaker,"text":"试排","cast":key})
	rows.append({"speaker":"旁白","text":"试排","cast":""})
	listen.open(pane,null,"voice",rows,Callable(),Callable(),{},Callable())
	await process_frame
	for i in rows.size():
		var button: Button=pane.find_child("Listen_"+str(i),true,false)
		var key: String=rows[i].cast
		if key.is_empty():
			check(button.get_child(0).texture==H.icon("quill",48),"favorite fallback")
			continue
		icon(photo(button,key),key,Vector2(57,57),"voice-favorites",button.get_child(1))
		check(button.get_meta("ui_tone","")=="silent",key+" favorite tone")
	pane.free()
	stages.append("archive")

func run() -> void:
	root.size=Vector2i(1280,960)
	assets()
	await flow()
	H.reduced=true
	await voices()
	await speech()
	await archive()
	await process_frame
	check(stages==["assets","flow","settings","speech","archive"],"all sections complete")
	check(visits=={"branch-button":7,"routes":7,"wheel":7,"current-guide":7,"settings":14,"formal-log":20,"cg":7,"recall":7,"shelf":7,"voice-favorites":14},"all visits complete")
	print("STICKERS ",checks-errors,"/",checks," ",JSON.stringify(visits)," ",stages)
	quit(1 if errors else 0)

