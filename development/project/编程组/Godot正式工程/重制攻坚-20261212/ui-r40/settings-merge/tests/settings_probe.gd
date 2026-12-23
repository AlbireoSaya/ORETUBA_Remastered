extends SceneTree
var checks:=0
var failures:Array[String]=[]
var p
var host
var hub
func _initialize()->void:
	run.call_deferred()

func check(ok:bool,label:String)->void:
	checks+=1
	if not ok:
		print("FAIL ",label)
		failures.append(label)

func run()->void:
	var args:=OS.get_cmdline_user_args()
	print("isolated ",OS.get_user_data_dir())
	if not OS.get_user_data_dir().replace("\\","/").contains("Wingless-Settings-20261220/impl/"):
		quit(4)
		return
	for path in args:
		if not ProjectSettings.load_resource_pack(path):
			quit(3)
			return
	for k in ["formal/player.gd","formal/smoke_driver.gd","system/hub.gd","formal/ui/player_ui.gd","system/settings.gd"]:
		check(load("res://"+k).can_instantiate(),k)
	host=load("res://formal/player.gd").new()
	host._session=host.Session.new()
	host._presentation=host.Presentation.new()
	host._settings=load("res://settings_overlay.tscn").instantiate()
	host._settings._window=root
	host._settings._mode_option=host._settings.get_node("Card/WindowMode")
	host._settings._size_option=host._settings.get_node("Card/WindowSize")
	host._settings._close_button=host._settings.get_node("Card/Close")
	host._settings._volume=host._settings.get_node("Card/MasterVolume")
	hub=host._ui.system_hub
	hub.host=host
	hub.ui=host._ui
	host._load_settings()
	p=load("res://formal/ui/preferences.tscn").instantiate()
	p.hub=hub
	var vp:=SubViewport.new()
	root.add_child(vp)
	vp.size=Vector2i(1280,960)
	vp.handle_input_locally=true
	vp.notify_mouse_entered()
	var stage:=Control.new()
	vp.add_child(stage)
	var title:Control=load("res://formal/ui/title_panel.tscn").instantiate()
	title.name="Title"
	stage.add_child(title)
	title.show()
	title.get_node("Card").hide()
	var actions:Array=[]
	title.get_node("Artwork").selected.connect(func(index:int): actions.append(index))
	var smoke=load("res://formal/smoke_driver.gd").new()
	smoke._game=stage
	smoke._view=vp
	smoke._evidence={"checks":[]}
	await process_frame
	check(await smoke._open_title_item("系统设置"),"smoke settings button")
	check(await smoke._open_title_item("读取存档"),"smoke load button")
	check(actions==[5,2],"smoke routes through the real title menu")
	stage.free()
	vp.add_child(p)
	p.open_settings()
	await process_frame
	var owner_keys:Dictionary=p.STORY_DEFAULTS
	check(not p.has_node("Advanced"),"no old entry")
	var controls:={}
	var pages:={}
	for i in [0,2,3]:
		p._activate(i)
		for entry in p._targets:
			if entry[0]!=i or entry[1]=="分类": continue
			var row=entry[2].get_parent()
			var key:=str(row.name)
			if not owner_keys.has(key):continue
			check(not controls.has(key),key+" unique")
			controls[key]=row
			pages[key]=i
			check(p._current(key)==owner_keys[key],key+" default")
			check(not p.settings_snapshot().has(key),key+" no formal_ui shadow")
			for child in row.get_children():
				if not (child is Button or child is Label):continue
				check(Rect2(Vector2.ZERO,row.size).grow(0.01).encloses(child.get_rect()),key+" fit "+child.text)
				if child is Label:
					for other in row.get_children():
						if other is Button:
							check(child.get_rect().end.x<other.position.x,key+" clear "+child.text)
	check(controls.size()==10,"all ten player-owned controls")
	check(not FileAccess.file_exists(host.settings_path()),"fresh open wrote nothing")
	var cfg:=ConfigFile.new()
	var legacy:={"reading":{"credits_presentation":"original","continue_voice":false},
		"ot_reference_effects":{"H9_0_6":0,"H9_0_0":1,"app_EB8":0},
		"ot_reference_audio":{"mode":"off","app_EB8":0},
		"ot_source_se":{"app_EB8":0},"np_r10":{"effects_enabled":false,"voice_enabled":false,"voice_wait_enabled":true,"ask_read_skip":false},
		"unknown":{"retained":41}}
	for section in legacy:
		for key in legacy[section]:cfg.set_value(section,key,legacy[section][key])
	check(cfg.save(host.settings_path())==OK,"legacy seed")
	var custom:={"credits_presentation":"original","reference_effects":false,"reference_audio":false,
		"continue_voice":false,"skip_effects":true,"effect_modifier":0,
		"np_effects_enabled":2,"np_voice_enabled":2,"np_voice_wait_enabled":1,"np_ask_read_skip":2}
	var digest:=FileAccess.get_sha256(host.settings_path())
	p.close()
	host._load_settings()
	p.open_settings()
	for key in controls:
		var row=controls[key]
		check(p._current(key)==custom[key],key+" legacy")
		p._activate(pages[key])
		if p.OPTIONS.has(key):
			for i in p.OPTIONS[key].size():
				var b=row.get_node("Option%d"%i)
				check(b.button_pressed==(custom[key]==p.OPTIONS[key][i]),key+" legacy state %d"%i)
		else:
			check(row.find_children("*","Button",false,false)[0].text==("开" if custom[key] else "关"),key+" legacy toggle")
	p._search_for("明日香篇")
	check(p._found.get_child_count()==4,"four NP matches")
	p._search_for("快进修饰键")
	check(p._found.get_child_count()==1 and p._found.get_child(0).text.contains("转场加速键"),"legacy modifier search")
	p._search_for("Shift")
	p._found.get_child(0).pressed.emit()
	check(p._active==2 and vp.gui_get_focus_owner()==controls.effect_modifier.get_node("Option0"),"search and focus")
	p._search_for("参考试听")
	p.cancel()
	check(p.visible and not p._found.visible,"cancel search")
	p.cancel()
	check(not p.visible,"cancel preferences")
	p.open_settings()
	check(digest==FileAccess.get_sha256(host.settings_path()),"open/search/close kept bytes")
	var held:Dictionary=p.settings_snapshot().bindings.duplicate(true)
	var setup=host._reference_effect_context.configuration()
	check(setup.app_EB8==0 and setup.H9_0_0==1 and setup.H9_0_6==0,"legacy effects")
	p._change("effect_modifier",1)
	check(held==p.settings_snapshot().bindings,"modifier leaves shortcut bindings intact")
	p._change("effect_modifier",0)
	host._playing=true
	var initial_audio:bool=host._reference_audio_context.configured()
	p._change("reference_audio",true)
	check(not initial_audio and not host._reference_audio_context.configured(),"active session keeps prior reference mode")
	p._change("reference_audio",false)
	host._playing=false
	for key in controls:
		p._activate(pages[key])
		var row=controls[key]
		if key.begins_with("np_"):
			for index in [1,2,0,custom[key]]:
				row.get_node("Option%d"%index).pressed.emit()
				var field:String=key.trim_prefix("np_")
				cfg.clear()
				check(cfg.load(host.settings_path())==OK and p._current(key)==index,key+" tri-state "+str(index))
				check((not cfg.has_section_key("np_r10",field)) if index==0 else cfg.get_value("np_r10",field)==(index==1),key+" NP override "+str(index))
		elif p.OPTIONS.has(key):
			for i in [1,0,p.OPTIONS[key].find(custom[key])]:
				row.get_node("Option%d"%i).pressed.emit()
				check(p._current(key)==p.OPTIONS[key][i],key+" selection")
		else:
			var toggle=row.find_children("*","Button",false,false)[0]
			toggle.pressed.emit()
			check(p._current(key)!=custom[key],key+" toggle")
			toggle.pressed.emit()
			check(p._current(key)==custom[key],key+" inverse")
	for page in [2,3,0]:
		p._activate(page)
		p._reset(false)
		host._load_settings()
		for key in controls:
			if pages[key]==page:custom[key]=owner_keys[key]
			check(p._current(key)==custom[key],key+" page reset "+str(page))
	cfg.clear()
	check(cfg.load(host.settings_path())==OK,"reset reloaded")
	for section in ["ot_reference_audio","ot_reference_effects","ot_source_se"]:
		check(cfg.get_value(section,"app_EB8")==1,"shared modifier "+section)
	check(cfg.get_value("unknown","retained")==41,"unknown retained")
	check(not cfg.has_section("np_r10"),"reset cleared NP overrides")
	for key in controls:
		p._change(key,2 if key.begins_with("np_") else ("original" if key=="credits_presentation" else (0 if key=="effect_modifier" else not owner_keys[key])))
	p._reset(true)
	host._load_settings()
	for key in controls:check(p._current(key)==owner_keys[key],key+" full reset persisted")
	host._reference_effect_context.configure({})
	digest=FileAccess.get_sha256(host.settings_path())
	p._refresh()
	check(controls.effect_modifier.get_node("Option0").disabled,"unsupported source protected")
	p._change("reference_effects",false)
	check(digest==FileAccess.get_sha256(host.settings_path()),"no unsupported write")
	vp.free()
	host._presentation.free()
	host._settings.free()
	host._navigation.free()
	host._completion.free()
	# Detached Player does not run its normal scene attachment lifecycle.
	var note=host._ui.reader.reading_note
	for node in [note._question,note._measure,note,host._h12_chapter._card,host._h12_chapter._passage,hub,host._ui.capture,host._ui.gallery,host._ui.feedback,host._ui.feedback_timer,host._ui.reader,host._ui.pictures,host._h12_chapter]:
		if is_instance_valid(node) and node is Node: node.free()
	host._ui.free()
	host.free()
	await process_frame
	print(JSON.stringify({"checks":checks,"failures":failures}))
	quit(0 if failures.is_empty() else 1)

