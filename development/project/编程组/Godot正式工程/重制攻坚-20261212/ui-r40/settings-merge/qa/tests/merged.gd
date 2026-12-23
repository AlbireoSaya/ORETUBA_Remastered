extends Node
## Only the private, disposable release host may launch this probe.
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var player
var result := {"ok":false,"tests":{},"screens":[]}
var deadline := 0

func _enter_tree() -> void:
	if not folder.contains("/Wingless-Settings-20261220/qa/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	process_mode = Node.PROCESS_MODE_ALWAYS
	deadline = Time.get_ticks_msec()+130000
	RenderingServer.frame_post_draw.connect(guard_frame)
	get_tree().node_added.connect(func(n: Node) -> void:
		if n.scene_file_path == "res://formal/player.tscn": player=n)
	drive.call_deferred()

func _process(_delta: float) -> void:
	if deadline>0 and Time.get_ticks_msec()>deadline:
		check("timeout",false)
		finish()

func check(id: String, ok: bool) -> void:
	result.tests[id] = ok
	report()

func report() -> void:
	var file := FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(result,"\t"))
	file.close()

func finish() -> void:
	result.ok = not false in result.tests.values()
	report()
	get_tree().quit(0)

func wait_s(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout

func snap(label: String) -> void:
	await wait_s(.25)
	await RenderingServer.frame_post_draw
	var image := get_window().get_texture().get_image()
	if image==null or image.save_png(folder.path_join(label+".png"))!=OK:
		check("frame_"+label,false)
		return
	result.screens.append(label)

func click(pos: Vector2,button:=MOUSE_BUTTON_LEFT) -> void:
	var w:=get_window()
	var xy:=w.get_stretch_transform()*w.global_canvas_transform*pos
	var motion:=InputEventMouseMotion.new()
	motion.position=xy
	motion.global_position=xy
	w.push_input(motion)
	await get_tree().process_frame
	for down: bool in [true,false]:
		var event:=InputEventMouseButton.new()
		event.position=xy
		event.global_position=xy
		event.button_index=button
		event.pressed=down
		w.push_input(event)
		await get_tree().process_frame

func press(b: Control) -> void:
	await click(b.get_global_rect().get_center())

func key(code:Key,win:Window=get_window())->void:
	for down:bool in [true,false]:
		var e:=InputEventKey.new()
		e.keycode=code
		e.physical_keycode=code
		e.pressed=down
		win.push_input(e)
		await get_tree().process_frame

func describe(root:Control)->Array:
	var nodes:=[]
	for n:Control in root.find_children("*","Control",true,false):
		if not n.is_visible_in_tree():continue
		var r:=n.get_global_rect()
		var item:={"name":str(n.name),"path":str(root.get_path_to(n)),"class":n.get_class(),"box":[r.position.x,r.position.y,r.size.x,r.size.y],"focus":n.focus_mode,"tooltip":n.tooltip_text}
		if n is Button or n is Label:item.text=n.text
		if n is BaseButton:
			item.disabled=n.disabled
			if n.toggle_mode:item.pressed=n.button_pressed
		if n is OptionButton:
			item.options=[]
			item.selected=n.selected
			for i in n.item_count:item.options.append(n.get_item_text(i))
		if n is Range:item.range=[n.min_value,n.max_value,n.value]
		nodes.append(item)
	return nodes

var prefs
var ui
var case_id:=OS.get_environment("BACKEND_CASE")
var monitoring:=false
var frames:=0
var leaked:=[]
const PAGES:={0:["reference_effects","credits_presentation","np_effects_enabled"],2:["skip_effects","effect_modifier","np_ask_read_skip","np_voice_wait_enabled"],3:["continue_voice","reference_audio","np_voice_enabled"]}
const DEFAULTS:={"reference_effects":true,"credits_presentation":"subtitled_mp4","np_effects_enabled":0,"skip_effects":false,"effect_modifier":1,"np_ask_read_skip":0,"np_voice_wait_enabled":0,"continue_voice":true,"reference_audio":true,"np_voice_enabled":0}
const CUSTOM:={"reference_effects":false,"credits_presentation":"original","np_effects_enabled":2,"skip_effects":true,"effect_modifier":0,"np_ask_read_skip":2,"np_voice_wait_enabled":1,"continue_voice":false,"reference_audio":false,"np_voice_enabled":2}
const NPDEFAULT:={"effects_enabled":true,"voice_enabled":true,"ask_read_skip":true,"voice_wait_enabled":false}
const MAP:={"credits_presentation":["reading","credits_presentation"],"continue_voice":["reading","continue_voice"],"reference_effects":["ot_reference_effects","H9_0_6"],"skip_effects":["ot_reference_effects","H9_0_0"],"effect_modifier":["ot_reference_effects","app_EB8"],"reference_audio":["ot_reference_audio","mode"]}

func guard_frame()->void:
	if not monitoring:return
	frames+=1
	for path in ["Settings/Card","Settings/Shade"]:
		var n=player.get_node_or_null(path)
		if n!=null and n.is_visible_in_tree() and leaked.size()<8:leaked.append([frames,path])
	var focus:=get_window().gui_get_focus_owner()
	if focus and str(focus.get_path()).contains("/Settings/Card") and leaked.size()<8:leaked.append([frames,"focus-card"])

func finalize()->void:
	monitoring=false
	result.leaks=leaked
	result.frames=frames
	check("no_old_flash",frames>5 and leaked.is_empty())
	finish()

func row(page:int,k:String)->Control:
	return prefs._pages[page].find_child(k,true,false)

func enter()->void:
	if case_id=="story":
		await press(ui.actions._buttons[8])
	elif case_id=="fresh" and not result.has("smoke_entry"):
		var driver=load("res://formal/smoke_driver.gd").new()
		driver._game=player
		driver._view=player.get_viewport()
		driver._evidence={"checks":[]}
		result.smoke_entry=await driver._open_title_item("系统设置")
		check("smoke_title_settings",result.smoke_entry)
	else:
		await press(ui.artwork.get_node("Menu/Button6"))
	await wait_s(.4)

func pick(page:int,k:String,v:Variant)->void:
	if prefs._active!=page:await press(prefs._tabs[page])
	var r:=row(page,k)
	var b:Button
	if v is bool:
		b=r.find_children("*","Button",true,false)[0]
		if b.text==("开" if v else "关"):return
	else:
		var index:int=prefs.OPTIONS[k].find(v)
		b=r.get_node("Option"+str(index))
	await press(b)
	await get_tree().process_frame

func actual()->Dictionary:
	var fx:Dictionary=player._reference_effect_context.configuration()
	var current:={"reference_effects":fx.H9_0_6!=0,"effect_modifier":fx.app_EB8,"skip_effects":fx.H9_0_0!=0,"credits_presentation":player._credits_mode,"continue_voice":player._continue_voice,"reference_audio":player._reference_audio_settings.mode=="reference_approximate"}
	for k in NPDEFAULT:
		var val:Variant=player._np_settings.get(k)
		current["np_"+k]=0 if val==null else (1 if val else 2)
	return current

func verify(tag:String,expected:Dictionary,persist:bool)->void:
	var settings:=ConfigFile.new()
	var loaded:=settings.load(player.settings_path())==OK
	var live:=actual()
	var failures:=[]
	var snapshot:={"live":live,"np_session":player._session._np_settings.duplicate(),"persist":persist,"master":ui.values.master_volume,"path":player.settings_path()}
	for page in PAGES:
		for k:String in PAGES[page]:
			var r:=row(page,k)
			var value:Variant=expected[k]
			if live[k]!=value:failures.append(k+" live")
			if value is bool:
				if r.find_children("*","Button",true,false)[0].text!=("开" if value else "关"):failures.append(k+" switch")
			else:
				for i in prefs.OPTIONS[k].size():
					if r.get_node("Option"+str(i)).button_pressed!=(prefs.OPTIONS[k][i]==value):failures.append(k+" selection")
			if k.begins_with("np_"):
				var nk:=k.trim_prefix("np_")
				var resolved:bool=NPDEFAULT[nk] if value==0 else value==1
				if player._session._np_settings.get(nk)!=resolved:failures.append(k+" session")
				if persist and (settings.has_section_key("np_r10",nk)!=(value!=0) or (value!=0 and settings.get_value("np_r10",nk)!=resolved)):failures.append(k+" config")
			elif persist:
				var saved:Variant=value
				if k=="reference_audio": saved="reference_approximate" if value else "off"
				elif k in ["reference_effects","skip_effects"]:saved=int(value)
				if not loaded or settings.get_value(MAP[k][0],MAP[k][1],"missing")!=saved:failures.append(k+" config")
			if settings.has_section_key("formal_ui",k):failures.append(k+" shadow key")
	if player._reference_audio_settings.app_EB8!=expected.effect_modifier:failures.append("audio modifier")
	if persist:
		for section in ["ot_source_se","ot_reference_audio"]:
			if settings.get_value(section,"app_EB8",-1)!=expected.effect_modifier:failures.append(section+" modifier")
	snapshot.failures=failures
	result.values[tag]=snapshot
	check(tag,failures.is_empty())

func inspect_pages()->void:
	for i in prefs.ORDER:
		await press(prefs._tabs[i])
		check("page_"+str(i),prefs._pages[i].is_visible_in_tree() and prefs._active==i)
		if not i in PAGES:continue
		await snap("page"+str(i))
		result.pages[str(i)]={"name":prefs.TABS[i],"items":describe(prefs._pages[i])}
		for k in PAGES[i]:
			var r:=row(i,k)
			var ok:bool=r!=null and r.is_visible_in_tree() and prefs.find_children(k,"Control",true,false).size()==1
			check("single_"+k,ok)
			if not ok:continue
			var buttons:=r.find_children("*","Button",true,false)
			for b:Button in buttons:
				if b.disabled or b.focus_mode!=Control.FOCUS_ALL or not b.is_visible_in_tree():result.layout.append([k,"inactive",str(b.name)])
				var rect:=b.get_global_rect()
				if not Rect2(0,0,1280,960).encloses(rect):result.layout.append([k,"outside"])
				for label:Label in r.find_children("*","Label",true,false):
					if rect.intersects(label.get_global_rect()):result.layout.append([k,"overlap",label.text])
				for c:Button in buttons:
					if c!=b and rect.intersection(c.get_global_rect()).size.x>.2:result.layout.append([k,"overlap",c.text])
			var first:Button=buttons[0]
			first.grab_focus()
			await key(KEY_TAB)
			var f:=get_window().gui_get_focus_owner()
			if f==null or f==first or not f.is_visible_in_tree() or not prefs.is_ancestor_of(f):result.focus.append(k)
	check("layout",result.layout.is_empty())
	check("tab_routes",result.focus.is_empty())

func search()->void:
	for i in PAGES:
		for k:String in PAGES[i]:
			var r:=row(i,k)
			var title:=""
			for t:Array in prefs._targets:
				if t[0]==i and r.is_ancestor_of(t[2]):title=t[1]
			prefs._search.grab_focus()
			prefs._search.text=title
			prefs._search.text_changed.emit(title)
			await get_tree().process_frame
			var target:Button
			for b:Button in prefs._found.get_children():
				if b.text==prefs.TABS[i]+"　·　"+title:target=b
			if k=="np_ask_read_skip":await snap("search")
			var located:bool=target!=null and prefs._found.visible
			if located:await press(target)
			var f:=get_window().gui_get_focus_owner()
			result.search[k]=[title,located,prefs._active,prefs._found.visible,str(f.get_path()) if f!=null else ""]
			check("search_"+k,located and not title.is_empty() and prefs._active==i and not prefs._found.visible and f!=null and r.is_ancestor_of(f))
			if prefs._found.visible:prefs._end_search()

func reset_page(i:int,all:=false)->void:
	await press(prefs._tabs[i])
	await press(prefs.get_node("ResetAll") if all else prefs._pages[i].get_node("ResetPage"))
	await wait_s(.16)
	var sheet=player.get_node_or_null("SystemSheet")
	if sheet==null:
		check("reset_prompt_"+str(i),false)
		return
	await press(sheet.accept)
	await wait_s(.34)

func drive()->void:
	while not is_instance_valid(player) or not player.is_node_ready() or not player._title_data_initialized or not player._available or player._progress_modes.busy:await get_tree().process_frame
	await wait_s(.6)
	ui=player._ui
	prefs=ui.preferences
	monitoring=true
	result.values={}
	result.search={}
	result.layout=[]
	result.focus=[]
	result.pages={}
	result.case=case_id
	if case_id=="story":
		await press(ui.artwork.get_node("Menu/Button2"))
		await wait_s(.72)
		if player.has_node("SystemSheet"):await press(player.get_node("SystemSheet").accept)
		elif player._confirm.visible:await press(player._confirm.get_ok_button())
		while not player._playing or player._state.get("kind")!="line" or player._h12_chapter.visible or player._overlay!=null:await get_tree().process_frame
		await wait_s(.58)
		var ref:Dictionary=player._reference(player._state)
		check("real_line",ref.scene=="s01_01a.sob" and ref.step=="line-13")
		await snap("before")
	await enter()
	check("entry",prefs.is_visible_in_tree())
	if not prefs.is_visible_in_tree():
		await snap("blocked")
		finalize()
		return
	check("old_absent",not prefs.has_node("Advanced") and not player.has_node("Settings/Card/NPSettings") and not player.has_node("Settings/Card/CreditsPresentation"))
	var fresh:=case_id=="fresh" or case_id=="reset-restart"
	verify("initial",DEFAULTS if fresh else CUSTOM,case_id!="fresh")
	if case_id in ["old","story"]:check("legacy_volume",is_equal_approx(ui.values.master_volume,.46))
	if case_id=="fresh":
		await credits_and_aliases()
		await inspect_pages()
		await search()
		for i in PAGES:
			for k:String in PAGES[i]:
				if k.begins_with("np_"):
					for option in [1,2,0]:
						await pick(i,k,option)
						var nk:=k.trim_prefix("np_")
						var cfg:=ConfigFile.new()
						var value:bool=NPDEFAULT[nk] if option==0 else option==1
						check(k+"_"+str(option),actual()[k]==option and player._session._np_settings.get(nk)==value and cfg.load(player.settings_path())==OK and cfg.has_section_key("np_r10",nk)==(option!=0) and (option==0 or cfg.get_value("np_r10",nk)==value))
				await pick(i,k,CUSTOM[k])
			await snap("custom"+str(i))
		verify("custom",CUSTOM,true)
	elif case_id=="old":
		await snap("old")
		var expected:=CUSTOM.duplicate()
		for i in PAGES:
			await reset_page(i)
			for k in PAGES[i]:expected[k]=DEFAULTS[k]
			verify("reset"+str(i),expected,true)
		await reset_page(3,true)
		verify("reset_all",DEFAULTS,true)
	elif case_id=="story":
		for i in PAGES:
			await press(prefs._tabs[i])
			await snap("story"+str(i))
		await pick(3,"np_voice_enabled",0)
		var expected:=CUSTOM.duplicate()
		expected.np_voice_enabled=0
		verify("story_inherit",expected,true)
		await pick(3,"np_voice_enabled",2)
		verify("story_restore",CUSTOM,true)
	else:
		await snap("restarted")
		if case_id=="restart":await display_test()
	await press(prefs.get_node("Back"))
	await wait_s(.55)
	check("back",not prefs.is_visible_in_tree() and player._overlay==null and (player._playing if case_id=="story" else ui.artwork.is_visible_in_tree()))
	await enter()
	check("reopen",prefs.is_visible_in_tree())
	verify("reopen_values",DEFAULTS if case_id in ["old","reset-restart"] else CUSTOM,true)
	await key(KEY_ESCAPE)
	await wait_s(.55)
	check("esc",not prefs.is_visible_in_tree() and player._overlay==null)
	if case_id=="story":
		var ref:Dictionary=player._reference(player._state)
		check("same_line",ref.scene=="s01_01a.sob" and ref.step=="line-13")
		await snap("returned")
	finalize()



func display_test()->void:
	await pick(0,"window_mode","窗口")
	await wait_s(.65)
	check("windowed",player._settings.mode_name()=="窗口" and not prefs._window_size.disabled)
	await press(prefs._window_size)
	await wait_s(.25)
	var sheet=player.get_node_or_null("SystemSheet")
	if sheet==null:
		check("window_sheet",false)
		return
	await snap("sizes")
	var target:Button
	for b:Button in sheet.find_children("*","Button",true,false):
		if b.text.contains("960") and b.text.contains("720") and not b.disabled:target=b
	if target==null:
		check("size_available",false)
		sheet.dismiss()
		return
	await press(target)
	await wait_s(.7)
	var cfg:=ConfigFile.new()
	check("selected_size",player._settings._windowed_size==Vector2i(960,720) and cfg.load(player.settings_path())==OK and cfg.get_value("display","windowed_size")==Vector2i(960,720))
	await snap("small")
	await pick(0,"window_mode","无边框")
	await wait_s(.55)
	check("borderless",player._settings.mode_name()=="无边框")
	await pick(0,"window_mode","全屏")
	await wait_s(.65)
	check("fullscreen",player._settings.mode_name()=="全屏" and prefs._window_size.disabled)
	await press(prefs._tabs[3])
	await press(row(3,"master_volume").get_node("Value"))
	await wait_s(.2)
	sheet=player.get_node_or_null("SystemSheet")
	if sheet==null:
		check("volume_sheet",false)
		return
	sheet.input.text="37"
	sheet.input.text_changed.emit("37")
	await press(sheet.accept)
	await wait_s(.35)
	check("volume37",is_equal_approx(ui.values.master_volume,.37) and cfg.load(player.settings_path())==OK and cfg.get_value("audio","master_volume")==37)
	await snap("volume")

func credits_and_aliases()->void:
	var display:Control=player.get_node("Settings/Preferences/Display")
	var credits:Control=display.find_child("credits_presentation",true,false)
	var original:Button=credits.get_node("Option0")
	var video:Button=credits.get_node("Option1")
	check("title_real_display",display.is_visible_in_tree() and original.is_visible_in_tree() and video.is_visible_in_tree() and video.button_pressed and not original.button_pressed)
	await snap("title-credits-setting")
	await press(original)
	var cfg:=ConfigFile.new()
	check("title_original",original.button_pressed and not video.button_pressed and player._credits_mode=="original" and cfg.load(player.settings_path())==OK and cfg.get_value("reading","credits_presentation","")=="original")
	await snap("title-credits-original")
	await press(video)
	check("title_video",not original.button_pressed and video.button_pressed and player._credits_mode=="subtitled_mp4" and cfg.load(player.settings_path())==OK and cfg.get_value("reading","credits_presentation","")=="subtitled_mp4")
	result.aliases={}
	for term in ["修饰键","快进修饰键","Ctrl","Shift"]:
		prefs._search.grab_focus()
		prefs._search.text=term
		prefs._search.text_changed.emit(term)
		await get_tree().process_frame
		var target:Button
		var entries:=[]
		for b:Button in prefs._found.get_children():
			entries.append(b.text)
			if b.text.ends_with("转场加速键"):target=b
		var located:bool=target!=null and prefs._found.visible
		if term=="修饰键":await snap("alias")
		if located:await press(target)
		var f:=get_window().gui_get_focus_owner()
		check("alias_"+term,located and prefs._active==2 and f!=null and row(2,"effect_modifier").is_ancestor_of(f))
		result.aliases[term]=entries
		if prefs._found.visible:prefs._end_search()

