extends Node
## The autoload is copied to the disposable host only. Fixture setup ends before
## formal/title_startup.tscn enters the tree. All subsequent actions use Window input.
const QUALITIES = ["auto","high","low","off"]
const QUALITY_TEXT = ["自动","高质量","低负载","原画"]
const MENU = ["开始游戏","继续游戏","读取存档","流程图","鉴赏模式","系统设置","退出游戏"]
const APPROVED = ["asu21","asu20","miy01","miy05","hiy10a","hiy09","nar25","nar13","ai_36a","ai_38","kob28a","kob27","mis76","mis74a","tl2_bg1"]
const SERVICE = "res://formal/player_storage.gd"
const PROFILE = "roaming/Wingless/Candidate-20261212-RC02"
const STORY_LINE = ["s01_01a.sob","line-13"]
var folder := OS.get_environment("BACKEND_OUTPUT").replace("\\","/").simplify_path()
var which := OS.get_environment("BACKEND_CASE")
var spec: Dictionary
var game
var startup
var art
var prefs
var bridge
var data := {"ok":false,"complete":false,"checks":{},"screens":[],"events":[],"states":[],
	"labels":[],"committed":[],"leaks":[],"layout":[],"rings":{},"cues":[],"title_changes":[]}
var ready_for_monitor := false
var time0 := 0
var deadline := 0
var frames := 0
var done := false
var recording := false
var expect_story := false
var last_seen := ""
var last_pointer := Vector2(-333,-333)
var title_anchor := {}
var current_target := ""
var active_case := ""
var bridge_exempt := false
var bridge_source
var switch_watch := false
var busy_frames := 0
var signal_busy := 0
var old_key := ""
var grouped

func _enter_tree() -> void:
	time0 = Time.get_ticks_msec()
	var home := OS.get_user_data_dir().replace("\\","/").simplify_path()
	var valid := folder.get_base_dir().get_base_dir()=="X:/ZCode Workspace/Galgame/临时/Wingless-FullMotion-20261219/formal/interface-tests" and folder.get_file()==which
	if not OS.get_cmdline_user_args().is_empty() or OS.has_environment("WINGLESS_FORMAL_TEST_PROFILE") or not valid or home != folder.path_join(PROFILE) or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(21)
		return
	for key in ["TEMP","TMP","LOCALAPPDATA","USERPROFILE","APPDATA"]:
		if OS.get_environment(key).replace("\\","/").simplify_path().get_base_dir()!=folder:
			get_tree().quit(22)
			return
	var cfg := ConfigFile.new()
	if cfg.load("user://content-rating.cfg")!=OK or cfg.get_value("content","all_ages")!=true:
		get_tree().quit(23)
		return
	spec = JSON.parse_string(FileAccess.get_file_as_string(folder.path_join("scenario.json")))
	if spec.get("case")!=which or spec["all_ids"]!=APPROVED or not spec.seed is Dictionary:
		get_tree().quit(24)
		return
	bridge_exempt = which=="baseline"
	active_case = spec.domain
	data["case"] = which
	data.audio = AudioServer.get_driver_name()
	data.mix_rate = AudioServer.get_mix_rate()
	data.profile = home
	process_mode = Node.PROCESS_MODE_ALWAYS
	deadline = time0 + (182000 if which=="gallery" or spec.get("merged",false) else 117000)
	if spec.get("merged",false) or spec.get("probe_exit",false):
		grouped=load("res://combined_probe.gd").new(self)
		data.pixels={}
	if spec.get("probe_exit",false):
		data.exit_trace=[]
		mark_exit("startup")
	if not spec.seed.is_empty():
		var storage = load(SERVICE)
		if storage.active_mode()!="personal" or storage.has_revision("profile"):
			get_tree().quit(25)
			return
		var record := {"schema":"wingless-formal-profile/1","progress":spec.seed,"history":{}}
		# Recreate the legitimate numeric 1 of the negative specimen. JSON decodes numbers as floats.
		if which=="locked":
			record.progress.flow_good_end_returns_v1.asuka = 1
			record.progress.h12_confirmed_endings.ai = 1
		if which=="gallery-help":
			record.progress.ot_flags["249"]=1
			if record.progress!={"ot_flags":{"249":1}}:
				get_tree().quit(28)
				return
		if which in ["misaki-old","misaki-denied"]:
			record.progress.otv_read_bank={}
			for number in range(418,445):record.progress.otv_read_bank[str(number)]=1
			record.history=old_history(which=="misaki-old")
		if not storage.write("profile",record,{},"personal") or storage.read("profile")!=record:
			get_tree().quit(26)
			return
		data.seed_profile = FileAccess.get_sha256("user://formal-saves/profile.a.save")
	get_tree().node_added.connect(watch)
	RenderingServer.frame_post_draw.connect(watch_frame)
	drive.call_deferred()

func watch(n: Node) -> void:
	if n.scene_file_path == "res://formal/player.tscn": game = n
	if n.scene_file_path.ends_with("/title_startup.tscn"): startup = n
	if n.name==&"ParasolAudio" and n.has_signal("played") and not n.is_connected("played",cue):
		n.connect("played",cue)

func cue(name_of_cue: String, gain: float) -> void:
	if data.cues.size()<240: data.cues.append([elapsed(),name_of_cue,gain,current_target])

func elapsed() -> int:
	return Time.get_ticks_msec()-time0

func mark_exit(stage:String) -> void:
	if not spec.get("probe_exit",false):return
	var entry:=[elapsed(),frames,stage]
	data.exit_trace.append(entry)
	print("WINGS_EXIT ",entry[0]," ",entry[1]," ",stage)

func report(final: bool) -> void:
	data.elapsed_ms = elapsed()
	data.frames = frames
	var f := FileAccess.open(folder.path_join("result.json" if final else "progress.json"),FileAccess.WRITE)
	if f==null:
		get_tree().quit(27)
		return
	f.store_string(JSON.stringify(data,"\t"))
	f.close()

func check(label: String, value: bool) -> bool:
	data.checks[label] = value and data.checks.get(label,true)
	if not value:
		data.events.append([elapsed(),"FAILED",label])
		report(false)
	return value

func finish(complete:=false) -> void:
	if done:return
	done = true
	recording = false
	data.complete = complete
	check("no_leak",ready_for_monitor and data.leaks.is_empty())
	data.ok = complete and not false in data.checks.values()
	report(true)
	get_tree().quit(0)

func _process(_delta: float) -> void:
	if done:return
	if deadline and Time.get_ticks_msec()>deadline:
		check("timeout_"+current_target,false)
		finish()
		return
	if not is_instance_valid(art) and is_instance_valid(startup) and startup.is_node_ready():
		art=startup._artwork
	if not is_instance_valid(art) or not art.is_inside_tree() or not art.is_node_ready():return
	if title_anchor.is_empty():
		title_anchor = geometry()
		data.anchor = title_anchor
	for i in 2:
		var key := "StartRing" if i==0 else "ContinueRing"
		var node:Control = art.get_node_or_null(key)
		if node==null:continue
		var r:Dictionary = data.rings.get_or_add(key,{})
		if art._busy[i]:
			r.get_or_add("busy",elapsed())
			r.ignore=node.mouse_filter==Control.MOUSE_FILTER_IGNORE
			if node.visible and node.modulate.a>0.0:r.get_or_add("visible",elapsed())
		elif not node.visible:
			r.get_or_add("hidden",elapsed())

func painting() -> String:
	if not is_instance_valid(game):return ""
	var layer:Control = game.get_node_or_null("Title/MotionPainting")
	if not is_instance_valid(layer) or not layer.is_visible_in_tree():return ""
	return str(layer.get_meta("title_id","<no_id>"))

func geometry() -> Dictionary:
	var result := {}
	for path in ["Menu","Products","Art/Brand","Art/Quest","Art/Version","StartRing","ContinueRing","Status"]:
		var n:Control = art.get_node_or_null(path)
		if n!=null:result[path]=[n.get_global_rect().position.x,n.get_global_rect().position.y]
	return result

func leak(reason: String, extra: String) -> void:
	if data.leaks.size()<16:data.leaks.append([elapsed(),frames,reason,extra])

func watch_frame() -> void:
	if done:return
	frames+=1
	if not recording and is_instance_valid(game) and game.is_node_ready() and not game._title_data_initialized:
		if not painting().is_empty():leak("pre-authorisation painting",painting())
	if not recording or not is_instance_valid(game) or not game.is_node_ready():return
	var id:=painting()
	if id!=last_seen:
		data.title_changes.append([elapsed(),frames,last_seen,id])
		last_seen=id
	for path in ["Settings/Card","Settings/Shade"]:
		var n = game.get_node_or_null(path)
		if n!=null and n.is_visible_in_tree():leak("legacy overlay",path)
	if game._playing and not expect_story:leak("unexpected story",current_target)
	if game._playing and not id.is_empty():leak("story painting",id)
	if not id.is_empty():
		var mode:String = game.progress_mode_state().active
		if not id in APPROVED or (mode=="personal" and id not in spec.expected):
			leak("locked painting",id)
		if which in ["cold","locked","malformed","baseline","gallery-help"]:
			leak("default painting",id)
	if switch_watch and game._progress_modes.busy:
		busy_frames+=1
		if not id.is_empty():leak("busy painting",id)
		if not bridge_source.title_choices(game).is_empty():leak("choices during switch",mode())
	if not game.all_ages_enabled():leak("rating changed",current_target)

func fpath() -> String:
	var focus := get_window().gui_get_focus_owner()
	return str(focus.get_path()) if focus else ""

func snapshot(tag: String) -> void:
	var w := get_window()
	var state := {"tag":tag,"ms":elapsed(),"frame":frames,"fps":Engine.get_frames_per_second(),
		"viewport":str(w.size),"desktop":str(DisplayServer.screen_get_size(w.current_screen)),
		"scale":str(w.get_stretch_transform()),"canvas":str(w.global_canvas_transform),
		"focus":fpath(),"mode":game.progress_mode_state().active,"settings":game.settings_path(),
		"overlay":str(game._overlay.name) if is_instance_valid(game._overlay) else "",
		"story":game._playing,"product":game._current_product,"painting":painting(),
		"art_visible":art.is_visible_in_tree(),"geometry":geometry(),"voice_volume":game._ui.values.voice_volume,
		"master":game._ui.values.master_volume,"all_ages":game.all_ages_enabled()}
	if is_instance_valid(bridge):
		state.bridge = bridge.snapshot()
		var title = bridge.get_node_or_null("title")
		if title!=null and title.has_method("snapshot"):state.title=title.snapshot()
		var res_service = bridge.get_node_or_null("resources")
		if res_service!=null and res_service.has_method("stats"):state.resources=res_service.stats()
	data.states.append(state)
	report(false)

func wait_s(s:float) -> void:
	await get_tree().create_timer(s).timeout

func until(test:Callable,timeout_ms:=3500) -> bool:
	var end:=Time.get_ticks_msec()+timeout_ms
	while not done and Time.get_ticks_msec()<end:
		if test.call():return true
		await get_tree().process_frame
	return not done and test.call()

func snap(label:String) -> void:
	await RenderingServer.frame_post_draw
	if not check("capture_safe_"+label,game.all_ages_enabled() and not game._playing):return
	if grouped!=null:
		grouped.measure(label)
		return
	var filename:=label+".png"
	var frame:=get_window().get_texture().get_image()
	if check("image_"+label,frame!=null and not frame.is_empty() and not filename in data.screens and frame.save_png(folder.path_join(filename))==OK):
		data.screens.append(filename)

func move_to(pos: Vector2) -> Vector2:
	var w:=get_window()
	var xy:=w.get_stretch_transform()*w.global_canvas_transform*pos
	var motion:=InputEventMouseMotion.new()
	motion.position=xy
	motion.global_position=xy
	motion.relative=xy-last_pointer
	motion.screen_relative=motion.relative
	last_pointer=xy
	w.push_input(motion)
	return xy

func click(pos: Vector2, button:=MOUSE_BUTTON_LEFT) -> void:
	var xy:=move_to(pos)
	data.events.append([elapsed(),"mouse",button,str(xy),current_target])
	await get_tree().process_frame
	for down:bool in [true,false]:
		var e:=InputEventMouseButton.new()
		e.button_index=button
		e.position=xy
		e.global_position=xy
		e.pressed=down
		e.button_mask=0 if not down else (MOUSE_BUTTON_MASK_LEFT if button==MOUSE_BUTTON_LEFT else MOUSE_BUTTON_MASK_RIGHT)
		get_window().push_input(e)
		await get_tree().process_frame

func press(n:Control) -> bool:
	if not check("target_"+current_target,is_instance_valid(n) and n.is_visible_in_tree() and not (n is BaseButton and n.disabled)):return false
	data.events.append([elapsed(),"control",str(n.get_path()),current_target])
	await click(n.get_global_rect().get_center())
	return true

func key(code:Key,shift:=false,ctrl:=false,unicode:=0) -> void:
	data.events.append([elapsed(),"key",int(code),shift,ctrl,unicode,current_target])
	for down:bool in [true,false]:
		var e:=InputEventKey.new()
		e.keycode=code
		e.physical_keycode=code
		e.shift_pressed=shift
		e.ctrl_pressed=ctrl
		e.unicode=unicode if down else 0
		e.pressed=down
		get_window().push_input(e)
		await get_tree().process_frame

func settings_open() -> bool:
	return game._overlay==game._settings and prefs.is_visible_in_tree()

func menu() -> bool:
	return game._overlay==null and not game._playing and not game._confirm.visible and not game.has_node("SystemSheet") and art.is_visible_in_tree()

func nav(index:int) -> Button:
	return art.get_node("Menu/Button"+str(index))

func row(index:int,name_of_row:String) -> Control:
	return prefs._pages[index].find_child(name_of_row,true,false)

func choice() -> Button:
	return row(0,"motion_title").get_node("TitleChoice")

func sheet():
	return game.get_node_or_null("SystemSheet")

func mode() -> String:
	return str(game.progress_mode_state().active)

func select_page(index:int) -> bool:
	if not settings_open():return false
	if prefs._active!=index:await press(prefs._tabs[index])
	await wait_s(.24)
	return check("page_"+str(index),prefs._active==index and prefs._pages[index].is_visible_in_tree())

func open_settings(tag:String, keyboard:=false) -> bool:
	current_target=tag+"_enter"
	if not check("start_menu_"+tag,menu()):return false
	if keyboard:
		move_to(nav(6).get_global_rect().get_center())
		await get_tree().process_frame
		if not check("hover_focus_"+tag,nav(6).has_focus()):return false
		await key(KEY_ENTER)
	else:
		await press(nav(6))
	if not check("settings_"+tag,await until(settings_open)):return false
	await wait_s(.32)
	if not await select_page(0):return false
	return check("display_"+tag,prefs._active==0 and not game.has_node("SystemSheet") and not game._playing)

func close_settings(tag:String, keyboard:=false) -> bool:
	current_target=tag+"_leave"
	if not check("before_back_"+tag,settings_open() and sheet()==null): return false
	if keyboard:await key(KEY_ESCAPE)
	else:await press(prefs.get_node("Back"))
	if not check("left_"+tag,await until(menu)):return false
	await wait_s(.35)
	return check("stable_menu_"+tag,menu() and not prefs.is_visible_in_tree())

func old_history(returned:bool) -> Dictionary:
	var epoch:="interface-legacy"
	var visit:="visit-1"
	var source:="OTV:M09_02"
	var step:="line-20"
	old_key=JSON.stringify([epoch,visit,source,step])
	var marker:="fixture"
	var runtime:={"epoch":epoch,"visit_id":visit,"product_id":"main",
		"reference":{"source":"OTV","scene":"M09_02","step":step},
		"state":{"side":{"OTV":{"movie_returned":returned}}},"event":{"kind":"line","text":marker}}
	var bookmark:={"runtime":runtime,"presentation":{}}
	var entry:={"id":old_key,"node_id":source,"step":step,"speaker":"","text":marker,
		"segment":JSON.stringify([epoch,visit]),"bookmark":bookmark}
	return {"schema":"formal-navigation-history/1","visits":{},"traversed":[],"rows":[entry]}

func verify_legacy_history() -> void:
	if old_key.is_empty():return
	var h=game._navigation._history
	var read:Dictionary=h.read_confirmed_line_bookmark(old_key)
	var returned:Variant=read.get("runtime",{}).get("state",{}).get("side",{}).get("OTV",{}).get("movie_returned")
	var live:Dictionary=game._session.profile()
	var eligible:=which=="misaki-old"
	var claim:Variant=live.get("flow_good_end_returns_v1",{}).get("misaki",false)
	data.old_profile={"key":old_key,"movie_returned":returned,"persisted":data.seed_profile,"restored_claim":claim}
	check("history_loaded",old_key in h._order and not read.is_empty() and returned is bool and returned==eligible)
	check("migrated",claim is bool and claim==eligible)

func visual_title(id:String, tag:String) -> bool:
	current_target=tag+"_wait"
	var wanted := "" if id=="auto" else id
	if not wanted.is_empty() and not get_window().has_focus():
		# Private desktop does not always transfer input focus. Record this as an engine signal.
		if await until(func()->bool:return bridge.has_node("title"),1000):
			data.get_or_add("simulated_title_focus",[]).append([elapsed(),tag])
			get_window().focus_entered.emit()
	var restored:=await until(func()->bool:
		if not menu() or painting()!=wanted:return false
		if is_instance_valid(bridge):
			var snap_bridge:Dictionary=bridge.snapshot()
			if snap_bridge.get("title_id","")!=wanted:return false
			var t=bridge.get_node_or_null("title")
			if t!=null and t.has_method("snapshot"):
				var t_state:Dictionary=t.snapshot()
				if t_state.get("pending",false) or t_state.get("title_id","")!=wanted:return false
		return true,12000)
	await wait_s(.28)
	snapshot(tag)
	if not check("visible_"+tag,restored and menu() and painting()==wanted):return false
	if wanted.is_empty():
		check("default_"+tag,art.get_node("TwinCity").is_visible_in_tree())
	else:
		var layer:Control=game.get_node("Title/MotionPainting")
		check("transparent_"+tag,layer.mouse_filter==Control.MOUSE_FILTER_IGNORE and layer.focus_mode==Control.FOCUS_NONE)
		var service=bridge.get_node_or_null("title")
		if not check("clock_visible_"+tag,service!=null and service.has_method("snapshot")):return false
		var observed:Dictionary=data.states[-1]
		var bs:Dictionary=observed.bridge
		var rs:Dictionary=observed.get("resources",{})
		check("service_"+tag,bs.scope=="title" and bs.active.title==1 and not bs.paused and
			"title" in bs.modules and "resources" in bs.modules and rs.get("decoded",0)>0 and
			rs.get("rejected",-1)==0 and rs.get("worker_count",-1)==0 and rs.get("pending",-1)==0 and
			bs.ambient_hz=={"low":12,"standard":24,"high":30}.get(bs.mode,-1) and bs.ambient_hz==observed.title.hz)
		var stamp:Dictionary=service.snapshot()
		await wait_s(.27)
		var advanced:Dictionary=service.snapshot()
		data.states[-1].clock_after=advanced
		check("ticks_"+tag,advanced.title_id==id and not advanced.paused and float(advanced.clock)>float(stamp.clock))
	check("art_alignment_"+tag,alignment(id,tag))
	return true

func screen_boxes(root:Control,tag:String) -> void:
	var siblings:=[]
	var bad:=[]
	var metrics:=[]
	for b:Control in root.find_children("*","Control",true,false):
		if not b.is_visible_in_tree() or not (b is Button or b is Label):continue
		var r:=b.get_global_rect()
		if not Rect2(-1,-1,1282,962).encloses(r):bad.append([str(b.name),"canvas",str(r)])
		if b is Button:
			for other:Button in siblings:
				var intersection:=r.intersection(other.get_global_rect())
				if intersection.size.x>1.0 and intersection.size.y>1.0:bad.append([str(b.name),"hit",str(other.name)])
			siblings.append(b)
			if b is Button and not b.disabled and (b.focus_mode!=Control.FOCUS_ALL or b.mouse_filter==Control.MOUSE_FILTER_IGNORE):
				bad.append([str(b.name),"input"])
		var value:String=b.text
		if value.is_empty():continue
		var size:=b.get_theme_font_size("font_size")
		var font:=b.get_theme_font("font")
		var required:float=font.get_string_size(value,HORIZONTAL_ALIGNMENT_LEFT,-1,size).x
		if b is Button and b.icon:required+=float(b.icon.get_width())+b.get_theme_constant("h_separation")
		if b is Button:required+=b.get_theme_stylebox("normal").get_minimum_size().x
		var wraps:bool=b is Label and b.autowrap_mode!=TextServer.AUTOWRAP_OFF
		if not wraps and required>r.size.x+1.5:bad.append([str(b.name),"text",value,required,r.size.x])
		metrics.append([str(b.name),value,str(r),size,required,wraps])
	data.layout.append({"tag":tag,"metrics":metrics,"issues":bad})
	check("layout_"+tag,bad.is_empty())

func check_display(tag:String) -> void:
	var d:Control=prefs._pages[0]
	var old:=["window_mode","size","aspect","brightness","reference_effects","np_effects_enabled","vsync","frame_cap","movie_fit","subtitles","credits_presentation"]
	if not bridge_exempt:old.append_array(["motion_quality","motion_title"])
	var seen:=[]
	var problems:=[]
	for k:String in old:
		var r:=row(0,k)
		if not is_instance_valid(r) or d.find_children(k,"Control",true,false).size()!=1:
			problems.append([k,"missing or duplicate"])
			continue
		for prior:Control in seen:
			var overlap:=prior.get_global_rect().intersection(r.get_global_rect())
			if overlap.size.x>1 and overlap.size.y>1:problems.append([k,"row",str(prior.name)])
		seen.append(r)
		if k not in ["motion_quality","motion_title"]:continue
		for b:Button in r.find_children("*","Button",true,false):
			for lab:Label in r.find_children("*","Label",true,false):
				var overlap:=b.get_global_rect().intersection(lab.get_global_rect())
				if overlap.size.x>1.0 and overlap.size.y>1.0:problems.append([str(b.name),"label",lab.text])
		screen_boxes(r,tag+"_"+k)
	data.layout.append({"tag":tag+"_rows","issues":problems})
	check("retained_"+tag,problems.is_empty() and not prefs.has_node("Advanced") and not game.has_node("Settings/Card/NPSettings"))
	if bridge_exempt:return
	var r:=row(0,"motion_quality")
	for i in 4:
		var b:Button=r.get_node("Option"+str(i))
		check("quality_text_"+str(i),b.text==QUALITY_TEXT[i] and b.is_visible_in_tree() and not b.disabled)

func available() -> Array:
	return spec.all_ids if mode()=="cleared" else spec.expected

func shown_title() -> String:
	var id:String=game._ui.values.motion_title
	return id if id in available() else "auto"

func verify_ui(tag:String,quality:String,title:String,stored:bool) -> bool:
	var values:Dictionary=game._ui.values
	var ok:bool=values.motion_quality==quality and values.motion_title==title and prefs._values.motion_quality==quality and prefs._values.motion_title==title
	for i in 4:
		var b:Button=row(0,"motion_quality").get_node("Option"+str(i))
		ok=ok and b.button_pressed==(QUALITIES[i]==quality)
	var displayed:String=title if title in available() else "auto"
	ok=ok and choice().text==spec.labels[displayed] and choice().accessibility_name.contains(spec.labels[displayed])
	var cfg:=ConfigFile.new()
	var path:String=game.settings_path()
	var on_disk:={}
	if cfg.load(path)==OK:
		for k in ["motion_quality","motion_title","reduce_motion"]:
			if cfg.has_section_key("formal_ui",k):on_disk[k]=cfg.get_value("formal_ui",k)
	if stored:ok=ok and on_disk.get("motion_quality","auto")==quality and on_disk.get("motion_title","auto")==title
	data.events.append([elapsed(),"values",tag,values.motion_quality,values.motion_title,choice().text,path,on_disk])
	return check("ui_"+tag,ok)

func open_list(tag:String,keyboard:=false) -> bool:
	current_target=tag+"_list"
	if not check("can_select_"+tag,settings_open() and prefs._active==0 and not choice().disabled):return false
	if keyboard:
		if not check("picker_focus_"+tag,choice().has_focus()):return false
		await key(KEY_ENTER)
	else:
		await press(choice())
	if not check("modal_"+tag,await until(func()->bool:return sheet()!=null)):return false
	await wait_s(.25)
	var panel=sheet()
	var ids:=[]
	var wanted:=["auto"]
	wanted.append_array(available())
	var selected:=shown_title()
	var ok:bool=panel.card.get_node("Caption").text=="标题画面" and panel.cancel.text=="返回"
	var copy:=[]
	for b:Button in panel.card.find_children("Title_*","Button",true,false):
		var id:=str(b.name).trim_prefix("Title_")
		ids.append(id)
		copy.append([id,b.text,b.accessibility_name,b.has_focus()])
		ok=ok and b.is_visible_in_tree() and not b.disabled and b.text==spec.labels.get(id,"<invalid>")
		ok=ok and b.has_focus()==(id==selected) and b.accessibility_name.begins_with("已选")== (id==selected)
	data.labels.append({"tag":tag,"ids":ids,"selected":selected,"texts":copy,"domain":mode()})
	if tag=="first":
		check("first_list",ok and ids==wanted)
		screen_boxes(panel.card,"sheet_"+active_case)
		await snap("choices")
	return check("exact_choices_"+tag,ok and ids==wanted and settings_open())

func dismiss_list(tag:String,method:String) -> bool:
	current_target=tag+"_dismiss"
	var before:String=game._ui.values.motion_title
	match method:
		"esc":await key(KEY_ESCAPE)
		"right":await click(choice().get_global_rect().get_center(),MOUSE_BUTTON_RIGHT)
		"back":await press(sheet().cancel)
		"close":await press(sheet().card.get_node("Close"))
	await wait_s(.27)
	return check("restore_"+tag,sheet()==null and settings_open() and choice().has_focus() and game._ui.values.motion_title==before and not game._playing and not game._confirm.visible)

func select_from_list(id:String,tag:String,keyboard:=false) -> bool:
	current_target=tag+"_pick"
	var panel=sheet()
	if not check("exists_"+tag,panel!=null and panel.card.has_node("Title_"+id)):return false
	var target:Button=panel.card.get_node("Title_"+id)
	if keyboard:
		for i in 24:
			if target.has_focus():break
			await key(KEY_TAB)
			var focus:=get_window().gui_get_focus_owner()
			if not check("tab_locked_"+tag,focus!=null and panel.is_ancestor_of(focus)):return false
		if not check("tab_found_"+tag,target.has_focus()):return false
		await key(KEY_ENTER)
	else:
		await press(target)
	await wait_s(.21)
	if not check("selected_"+tag,sheet()==null and settings_open() and choice().has_focus() and not game._playing and not game._confirm.visible):return false
	return verify_ui(tag,game._ui.values.motion_quality,id,true)

func quality(value:String,tag:String) -> bool:
	current_target=tag+"_quality"
	var before:String=game._ui.values.motion_title
	if not await select_page(0):return false
	await press(row(0,"motion_quality").get_node("Option"+str(QUALITIES.find(value))))
	await wait_s(.2)
	var want:Dictionary={"high":["high"],"low":["low"],"off":["static"],"auto":["low","standard"]}
	var policy:Dictionary=bridge.snapshot()
	check("policy_"+tag,policy.mode in (["static"] if game._ui.values.reduce_motion else want[value]))
	return verify_ui(tag,value,before,true)

func reset_page(index:int,all_pages:bool,tag:String) -> bool:
	current_target=tag+"_reset"
	if not await select_page(index):return false
	await press(prefs.get_node("ResetAll") if all_pages else prefs._pages[index].get_node("ResetPage"))
	await wait_s(.24)
	if not check("reset_modal_"+tag,sheet()!=null and sheet().accept.is_visible_in_tree()):return false
	await press(sheet().accept)
	await wait_s(.48)
	return check("reset_return_"+tag,sheet()==null and settings_open())

func legacy(tag:String) -> bool:
	var v:Dictionary=game._ui.values
	var cfg:=ConfigFile.new()
	var ok:bool=cfg.load(game.settings_path())==OK and is_equal_approx(v.master_volume,.46) and is_equal_approx(v.voice_volume,.62) and int(v.text_size)==37 and is_equal_approx(v.note_duration,12.5) and is_equal_approx(v.note_interval,7.0)
	ok=ok and cfg.get_value("formal_ui","note_duration")==11.0 and cfg.get_value("formal_ui","note_interval")==5.5
	ok=ok and not game._continue_voice and game._credits_mode=="original" and game._np_settings.get("voice_enabled")==false and game._reference_effect_context.configuration().H9_0_6==0
	return check("legacy_"+tag,ok)

func alignment(id:String,tag:String) -> bool:
	var right:=id in ["asu21","miy01","miy05","hiy10a","ai_38","kob28a","kob27","mis76"]
	var ensemble:=id=="tl2_bg1"
	var hands:=id in ["hiy09","mis74a"]
	var origin:={"Menu":Vector2(23,385),"Products":Vector2(47,77),"StartRing":Vector2(430,398),
		"ContinueRing":Vector2(430,468),"Art/Brand":Vector2.ZERO,"Art/Quest":Vector2.ZERO,
		"Art/Version":Vector2(0,984),"Status":Vector2(207,984)}
	var errors:=[]
	for path:String in origin:
		var item:Control=art.get_node(path)
		var factor:=1.0
		var shift:=Vector2.ZERO
		if path in ["Menu","StartRing","ContinueRing"]:
			if right or ensemble:shift.x=960
			if hands or ensemble:
				factor=.9
				shift.y=527.-385.*factor
		if path in ["Products","Art/Brand","Art/Quest"]:
			if right or hands:shift.x=960
			if ensemble:factor=.66
		var expected:Vector2=origin[path]*factor+shift
		if item.position.distance_to(expected)>.05 or item.scale.distance_to(Vector2.ONE*factor)>.01:
			errors.append([path,str(item.position),str(expected),str(item.scale),factor])
	data.layout.append({"tag":tag+"_art","errors":errors})
	return errors.is_empty()

func menu_walk(tag:String,id:String) -> bool:
	current_target=tag+"_walk"
	var focus_ok:=true
	move_to(nav(6).get_global_rect().get_center())
	await get_tree().process_frame
	await key(KEY_HOME)
	focus_ok=focus_ok and nav(1).has_focus()
	for i in range(2,8):
		if nav(i).disabled:continue
		await key(KEY_DOWN)
		focus_ok=focus_ok and nav(i).has_focus()
	await key(KEY_DOWN)
	focus_ok=focus_ok and nav(1).has_focus()
	await key(KEY_TAB,true)
	focus_ok=focus_ok and art.get_node("Products").has_focus()
	await key(KEY_TAB)
	focus_ok=focus_ok and nav(1).has_focus()
	check("directional_"+tag,focus_ok)
	var target:String="" if id=="auto" else id
	await key(KEY_H)
	await wait_s(.32)
	check("view_"+tag,game._title._looking and not art.is_visible_in_tree() and painting()==target and game._overlay==null)
	await snap("view_"+tag)
	await key(KEY_ESCAPE)
	await wait_s(.3)
	if not check("restore_view_"+tag,menu() and not game._title._looking and painting()==target and nav(1).has_focus()):return false
	await press(art.get_node("Products"))
	await wait_s(.35)
	check("products_"+tag,game.get_node("Title/Card").is_visible_in_tree() and not art.is_visible_in_tree() and painting()==target and game._title._buttons.has("prelude-intake"))
	await snap("products_"+tag)
	await key(KEY_ESCAPE)
	await wait_s(.3)
	return check("products_return_"+tag,menu() and nav(1).has_focus() and painting()==target)

func exercise_modal() -> bool:
	current_target="modal_shield"
	var panel=sheet()
	var chosen:String=game._ui.values.motion_title
	var row_title:String=choice().text
	# A point on an underlying tab is outside the centred sheet card.
	var under:Button=prefs._tabs[7]
	var outside:Vector2=under.get_global_rect().get_center()
	if not check("shield_position",not panel.card.get_global_rect().has_point(outside)):return false
	await click(outside)
	await wait_s(.14)
	if not check("shield",sheet()==panel and settings_open() and prefs._active==0 and chosen==game._ui.values.motion_title and choice().text==row_title):return false
	for backward:bool in [true,false]:
		await key(KEY_TAB,backward)
		var owner:=get_window().gui_get_focus_owner()
		check("trap_"+str(backward),owner!=null and panel.is_ancestor_of(owner))
	if not await dismiss_list("cancel_esc","esc"):return false
	for method in ["right","back","close"]:
		if not await open_list("cancel_"+method,true):return false
		if not await dismiss_list("cancel_"+method,method):return false
	return true

func find_settings() -> bool:
	for k:String in ["motion_quality","motion_title"]:
		current_target="find_"+k
		var text: String="动态效果" if k=="motion_quality" else "标题画面"
		if not await select_page(3):return false
		await key(KEY_F,false,true)
		if not check("find_focus_"+k,prefs._search.has_focus()):return false
		for c in text.length():await key(KEY_NONE,false,false,text.unicode_at(c))
		await wait_s(.2)
		var target:Button
		for b:Button in prefs._found.get_children():
			if b.text=="画面　·　"+text:target=b
		if not check("find_target_"+k,target!=null and prefs._found.visible and prefs._search.text==text):return false
		await press(target)
		await wait_s(.24)
		var focus:=get_window().gui_get_focus_owner()
		if not check("find_row_"+k,prefs._active==0 and focus!=null and row(0,k).is_ancestor_of(focus) and not prefs._found.visible):return false
	return true

func write_text(value:String) -> void:
	await key(KEY_A,false,true)
	for i in value.length():
		var ch:int=value.unicode_at(i)
		if ch==120:await key(KEY_X,false,false,ch)
		else:await key(ch as Key,false,false,ch)

func window_size(size:Vector2i,custom:bool) -> bool:
	var tag:="win"+str(size.x)
	current_target=tag
	if not await select_page(0):return false
	if game._settings.mode_name()!="窗口":
		await press(row(0,"window_mode").get_node("Option0"))
		await wait_s(.65)
	if not check("windowed_"+tag,game._settings.mode_name()=="窗口" and not prefs._window_size.disabled):return false
	await press(prefs._window_size)
	await wait_s(.25)
	if not check("size_sheet_"+tag,sheet()!=null):return false
	var goal:Button
	for b:Button in sheet().find_children("*","Button",true,false):
		var hit:bool=b.text=="自定义尺寸" if custom else (b.text.contains(str(size.x)) and b.text.contains(str(size.y)))
		if hit and not b.disabled:goal=b
	if not check("size_button_"+tag,goal!=null):return false
	await press(goal)
	if custom:
		await wait_s(.3)
		if not check("editor_"+tag,sheet()!=null and is_instance_valid(sheet().input)):return false
		var editor:LineEdit=sheet().input
		await press(editor)
		await write_text("%dx%d"%[size.x,size.y])
		await wait_s(.1)
		if not check("typed_"+tag,editor.text=="%dx%d"%[size.x,size.y] and not sheet().accept.disabled):return false
		await press(sheet().accept)
	await wait_s(.72)
	var cfg:=ConfigFile.new()
	var valid:bool=cfg.load(game.settings_path())==OK and cfg.get_value("display","windowed_size")==size
	if not check("actual_"+tag,get_window().size==size and game._settings._windowed_size==size and valid):return false
	check_display(tag)
	snapshot(tag)
	await snap(tag+"_settings")
	if not await open_list(tag):return false
	screen_boxes(sheet().card,tag)
	await snap(tag+"_choices")
	if not await dismiss_list(tag,"esc"):return false
	if not await close_settings(tag):return false
	if not await visual_title("hiy09" if grouped!=null else spec.title,tag):return false
	await snap(tag+"_title")
	if custom and not await hiy09_pair(tag):return false
	return await open_settings(tag+"_again",true)

func hiy09_pair(label:String) -> bool:
	if not check("eyes_before_"+label,menu() and painting()=="hiy09"):return false
	await key(KEY_H)
	await wait_s(.32)
	if not check("eyes_hidden_"+label,game._title._looking and not art.is_visible_in_tree() and painting()=="hiy09"):return false
	await snap(label+"_view")
	await key(KEY_ESCAPE)
	await wait_s(.32)
	return check("eyes_back_"+label,menu() and painting()=="hiy09" and not game._title._looking)

func set_reduce(on:bool,tag:String) -> bool:
	current_target=tag
	if not await select_page(8):return false
	var buttons:=row(8,"reduce_motion").find_children("*","Button",true,false)
	if not check("toggle_"+tag,buttons.size()==1):return false
	await press(buttons[0])
	await wait_s(.3)
	var c:=ConfigFile.new()
	check("reduce_state_"+tag,game._ui.values.reduce_motion==on and c.load(game.settings_path())==OK and c.get_value("formal_ui","reduce_motion")==on)
	return await select_page(0)

func sizes() -> bool:
	var physical:Vector2=get_window().get_stretch_transform().get_scale()*art.scale*Vector2(1440,1080)
	data.native_plane=str(physical)
	check("native_1440",physical.distance_to(Vector2(1440,1080))<1.5)
	await snap("native_settings")
	for size:Vector2i in [Vector2i(1080,810),Vector2i(960,720),Vector2i(800,600)]:
		if not await window_size(size,size.x==1080):return false
	for v:String in ["low","off","auto","high"]:
		if not await quality(v,"set_"+v):return false
		if v=="off":
			if not await open_list("off_select"):return false
			if not await select_from_list("mis74a","off_select"):return false
		if not await close_settings(v):return false
		var active:String="auto" if v=="off" else ("hiy09" if v=="low" else "mis74a")
		if not await visual_title(active,v):return false
		if grouped!=null and v!="high":
			await snap({"low":"raw_active","off":"raw_static","auto":"raw_return"}[v])
		if not await open_settings("mode"+v):return false
		if not verify_ui("saved_"+v,v,"hiy09" if v=="low" else "mis74a",true):return false
	if not await set_reduce(true,"reduce_on"):return false
	if not check("reduce_static",bridge.snapshot().mode=="static" and choice().text==spec.labels.mis74a):return false
	if not await open_list("reduce_select"):return false
	if not await select_from_list("asu21","reduce_select"):return false
	if not await close_settings("reduce_static"):return false
	if not await visual_title("auto","reduce_static"):return false
	if not await open_settings("restore_motion"):return false
	if not await set_reduce(false,"reduce_off"):return false
	if not verify_ui("restore_selection","high","asu21",true):return false
	for i in [2,1]:
		await press(row(0,"window_mode").get_node("Option"+str(i)))
		await wait_s(.72)
		check("switch_style_"+str(i),game._settings.mode_name()==("全屏" if i==1 else "无边框") and prefs._window_size.disabled==(i==1))
		snapshot("style_"+str(i))
	if not await close_settings("restore_motion",true):return false
	if not await visual_title("asu21","restore_motion"):return false
	await snap("fullscreen")
	return await menu_walk("final","asu21")

func focus_pause(tag:String) -> bool:
	var t=bridge.get_node_or_null("title")
	if not check("can_pause_"+tag,t!=null):return false
	var one:Dictionary=t.snapshot()
	await wait_s(.25)
	var two:Dictionary=t.snapshot()
	data.events.append([elapsed(),"settings_clock",one,two])
	return check("frozen_settings_"+tag,two.paused and is_equal_approx(float(one.clock),float(two.clock)))

func probe_focus_signal() -> void:
	# Engine callbacks only. This does not move OS input focus or the user desktop.
	var t=bridge.get_node_or_null("title")
	if not is_instance_valid(t):return
	get_window().focus_exited.emit()
	await wait_s(.15)
	var before:Dictionary=t.snapshot()
	await wait_s(.24)
	var after:Dictionary=t.snapshot()
	get_window().focus_entered.emit()
	await wait_s(.22)
	var resumed:Dictionary=t.snapshot()
	data.simulated_window_callback=[before,after,resumed]
	check("simulated_focus",before.paused and after.paused and is_equal_approx(before.clock,after.clock) and not resumed.paused and resumed.clock>after.clock)

func stale_positions(tag:String,id:String) -> bool:
	var plane:Transform2D=art.get_global_transform()
	# Probe empty regions that held a live control before the switch.
	for point:Vector2 in [Vector2(171,770),Vector2(1131,770),Vector2(200,140),Vector2(1160,140)]:
		var p:=plane*point
		if art.get_node("Menu").get_global_rect().has_point(p) or art.get_node("Products").get_global_rect().has_point(p):continue
		current_target=tag+"_old"
		await click(p)
		await wait_s(.11)
		if not check("old_target_"+tag,menu() and painting()==id):return false
	return true

func gallery() -> bool:
	var plan:=["auto"]
	plan.append_array(APPROVED)
	for i in range(1,plan.size()+1):
		var id:String=plan[i%plan.size()]
		var tag:="scene_"+id
		if i>1:
			if not await open_settings(tag):return false
			if i==2:await focus_pause("panel")
			if not await open_list(tag):return false
		if not await select_from_list(id,tag,i==1):return false
		if not await close_settings(tag,i%2==0):return false
		if not await visual_title(id,tag):return false
		data.committed.append(id)
		await snap(tag)
		if id!="auto":
			if not await stale_positions(tag,id):return false
			if id=="asu21":await probe_focus_signal()
		if id in ["asu21","hiy09","mis74a","tl2_bg1","auto"]:
			if not await menu_walk(tag,id):return false
	return true

func switch_signal(state:Dictionary) -> void:
	if not switch_watch:return
	var visible_id:=painting()
	var options:Array=bridge_source.title_choices(game)
	var b:Dictionary=bridge.snapshot()
	data.events.append([elapsed(),"progress_signal",state.active,state.busy,visible_id,b,options.size()])
	if state.busy:
		signal_busy+=1
		if not options.is_empty():leak("busy choices signal",str(options.size()))
		if not visible_id.is_empty():leak("busy title signal",visible_id)
	elif state.active=="personal" and not visible_id.is_empty() and visible_id not in spec.expected:
		leak("stale commit",visible_id)

func switch_domain(target:String,label:String,accept:bool) -> bool:
	current_target=label+"_domain"
	if not await select_page(7):return false
	var before:=mode()
	var item:Button=row(7,"domain").get_node("Cleared" if target=="cleared" else "Personal")
	await press(item)
	await wait_s(.24)
	if not check("mode_ask_"+label,sheet()!=null and mode()==before and settings_open()):return false
	if not accept:
		await press(sheet().cancel)
		await wait_s(.3)
		return check("mode_no_"+label,mode()==before and settings_open() and not item.button_pressed)
	var start:=signal_busy
	switch_watch=true
	await press(sheet().accept)
	var settled:=await until(func()->bool:return not game._progress_modes.busy and mode()==target and menu(),22000)
	switch_watch=false
	active_case=mode()
	snapshot(label+"_mode")
	return check("mode_commit_"+label,settled and signal_busy==start+1 and game.settings_path()==("user://formal-saves-cleared/settings.cfg" if target=="cleared" else "user://settings.cfg"))

func domains() -> bool:
	game.progress_mode_changed.connect(switch_signal)
	if not await switch_domain("cleared","reject",false):return false
	if not await switch_domain("cleared","to_clear",true):return false
	if not await visual_title("auto","cleared"):return false
	if not await open_settings("clear"):return false
	if not verify_ui("new_domain","auto","auto",false):return false
	if not await quality("low","clear_low"):return false
	if not await open_list("cleared_all"):return false
	screen_boxes(sheet().card,"cleared_all")
	await snap("all_progress")
	var cleared_pick:="tl2_bg1"
	if not await select_from_list(cleared_pick,"cleared_pick"):return false
	if not await close_settings("clear"):return false
	if not await visual_title(cleared_pick,"cleared_active"):return false
	if not await open_settings("return_to_mine"):return false
	await focus_pause("switch")
	if not await switch_domain("personal","to_personal",true):return false
	if not await visual_title(spec.startup,"personal_restored"):return false
	if not await open_settings("personal_restored"):return false
	if not verify_ui("own_domain",spec.quality,spec.title,true):return false
	if not await open_list("restored_only"):return false
	await snap("own_progress")
	if not await dismiss_list("restored_only","right"):return false
	if not await switch_domain("cleared","again_clear",true):return false
	if not await visual_title(cleared_pick,"cleared_restored"):return false
	if not await open_settings("again_clear"):return false
	if not verify_ui("clear_restored","low",cleared_pick,true):return false
	if not await switch_domain("personal","again_personal",true):return false
	if not await visual_title(spec.startup,"last_personal"):return false
	var mine:=ConfigFile.new()
	var theirs:=ConfigFile.new()
	var loaded:bool=mine.load("user://settings.cfg")==OK and theirs.load("user://formal-saves-cleared/settings.cfg")==OK
	data.domain_observed={"busy_signals":signal_busy,"busy_frames":busy_frames}
	return check("domain_persist",loaded and signal_busy==4 and busy_frames>0 and mine.get_value("formal_ui","motion_quality")==spec.quality and mine.get_value("formal_ui","motion_title")==spec.title and theirs.get_value("formal_ui","motion_quality")=="low" and theirs.get_value("formal_ui","motion_title")==cleared_pick)

func accept_confirmation(tag:String) -> bool:
	await wait_s(.34)
	if sheet()!=null:await press(sheet().accept)
	elif game._confirm.visible:
		var ok:Button=game._confirm.get_ok_button()
		if not check("embedded_"+tag,ok.get_window()==get_window() or ok.get_window().is_embedded()):return false
		if ok.get_window()!=get_window():
			var w:=ok.get_window()
			for down:bool in [true,false]:
				var event:=InputEventKey.new()
				event.keycode=KEY_ENTER
				event.physical_keycode=KEY_ENTER
				event.pressed=down
				w.push_input(event)
				await get_tree().process_frame
		else:await press(ok)
	return true

func stories() -> bool:
	if not await close_settings("story_start"):return false
	for i in range(1,3):
		current_target="restore_"+str(i)
		if not check("can_continue_"+str(i),await until(func()->bool:return not nav(2).disabled)):return false
		expect_story=true
		await press(nav(2))
		if not await accept_confirmation("resume"+str(i)):return false
		var live:=await until(func()->bool:return game._playing and game._state.get("kind")=="line" and not game._h12_chapter.visible and game._overlay==null,22000)
		if not check("line_live_"+str(i),live):return false
		await wait_s(.45)
		var reference:Dictionary=game._reference(game._state)
		if not check("isolated_line_"+str(i),[reference.scene,reference.step]==STORY_LINE and painting().is_empty()):return false
		snapshot("body_"+str(i))
		if i==1:
			await press(game._ui.actions._buttons[8])
			await wait_s(.46)
			if not check("story_settings",settings_open() and painting().is_empty()):return false
			if not await select_page(0):return false
			if not verify_ui("in_story","low",spec.title,true):return false
			await press(prefs.get_node("Back"))
			await wait_s(.36)
			reference=game._reference(game._state)
			if not check("same_line",[reference.scene,reference.step]==STORY_LINE and not settings_open() and game._playing):return false
		current_target="return_"+str(i)
		await press(game._ui.actions._buttons[10])
		if not await accept_confirmation("home"+str(i)):return false
		if not check("return_"+str(i),await until(menu,12000)):return false
		expect_story=false
		if not await visual_title(spec.title,current_target):return false
		await snap("back_"+str(i))
	return true

func prelude(id:="asu21") -> bool:
	if settings_open() and not await close_settings("prelude"):return false
	if not await visual_title(id,"prelude_base"):return false
	current_target="product_picker"
	await press(art.get_node("Products"))
	await wait_s(.36)
	var button:Button=game._title._buttons.get("prelude-intake")
	if not check("prelude_button",button!=null and button.is_visible_in_tree() and not button.disabled):return false
	await snap("product_list")
	expect_story=true
	await press(button)
	var live:=await until(func()->bool:return game._playing and game._prelude_active() and game._current_product=="prelude-intake" and game.find_child("PreludeProductChapter3",true,false)!=null,22000)
	if not check("prelude_picker",live):return false
	for i in 6:
		var row_item:Button=game.find_child("PreludeProductChapter%d"%i,true,false)
		check("chapter_"+str(i),row_item!=null and row_item.is_visible_in_tree() and not row_item.disabled)
	var f:=get_window().gui_get_focus_owner()
	check("prelude_focus",f!=null and f.name==&"PreludeProductChapter0" and game.find_child("PreludeProductPrologue",true,false)!=null)
	for i in 15:
		await RenderingServer.frame_post_draw
		if not check("prelude_isolated",painting().is_empty() and not art.is_visible_in_tree() and not game._title.visible and bridge.snapshot().get("title_id","").is_empty()):return false
	snapshot("prelude_chapters")
	return true

func old_preferences() -> bool:
	if which=="old":
		if not legacy("before"):return false
		if not await quality("low","old_low"):return false
		if not await open_list("legacy_select"):return false
		if not await select_from_list("asu20","legacy_select"):return false
		if not await reset_page(5,false,"unrelated"):return false
		if not await select_page(0):return false
		if not legacy("after_change") or not verify_ui("unrelated_reset","low","asu20",true):return false
		if not await close_settings("legacy"):return false
		return await visual_title("asu20","legacy_saved")
	if which=="restart":
		if not legacy("reloaded"):return false
		if not await reset_page(0,false,"display"):return false
		if not verify_ui("display_reset","auto","auto",true):return false
		if not check("display_kept_voice",is_equal_approx(game._ui.values.voice_volume,.62) and not game._continue_voice):return false
		if not await quality("high","pre_all"):return false
		if not await open_list("all_select"):return false
		if not await select_from_list("asu21","all_select"):return false
		if not await reset_page(3,true,"all"):return false
		if not await select_page(0):return false
	if not verify_ui("after_reset","auto","auto",true):return false
	if not check("default_after",is_equal_approx(game._ui.values.voice_volume,.9) and game._continue_voice and is_equal_approx(game._ui.values.note_duration,9.5) and game.all_ages_enabled()):return false
	if not await close_settings("reset"):return false
	return await visual_title("auto","reset")

func general() -> bool:
	if not await open_settings("first",which in ["cold","baseline"]):return false
	check_display("first")
	snapshot("display")
	await snap("display")
	if bridge_exempt:
		check("old_display",row(0,"motion_title")==null and row(0,"motion_quality")==null and bridge==null)
		legacy("base")
		if not await close_settings("base"):return false
		return await menu_walk("base","auto")
	if not verify_ui("initial",spec.quality,spec.title,which in ["restart","story","domain","domain-empty","sizes","prelude"]):return false
	if not await open_list("first"):return false
	if grouped!=null:return await grouped.exercise()
	if which=="gallery":return await gallery()
	if which=="cold" or which=="locked":
		if not await exercise_modal():return false
		if which=="cold":
			if not await find_settings():return false
		else:
			if not await open_list("locked_to_auto"):return false
			if not await select_from_list("auto","locked_to_auto"):return false
		if not await close_settings(which,true):return false
		return await menu_walk(which,"auto")
	if which in ["asuka","kyo","hiyoko","naru","ai","kobato","misaki","misaki-old"]:
		var id:String=spec.expected[-1]
		if not await select_from_list(id,which,true):return false
		if not await close_settings(which):return false
		if not await visual_title(id,which):return false
		await snap("selected")
		if not await open_settings(which+"_repeat"):return false
		if not verify_ui("repeat","auto",id,true):return false
		if not await close_settings(which+"_repeat",true):return false
		return await visual_title(id,which+"_repeat")
	if not await dismiss_list("initial","esc"):return false
	match which:
		"old","restart","reset-restart":return await old_preferences()
		"flow-direct","flow-return":
			if not await close_settings("flow"):return false
			var flow_test=load("res://flow_probe.gd").new(self)
			return await flow_test.run(which=="flow-return")
		"gallery-help":
			if not await close_settings("help"):return false
			var help_test=load("res://help_probe.gd").new(self)
			return await help_test.run()
		"domain","domain-empty":return await domains()
		"story":return await stories()
		"prelude":return await prelude()
		"sizes":return await sizes()
		"early":
			if not await close_settings("late"):return false
			return await visual_title(spec.title,"late")
		"misaki-denied","malformed":
			if not await close_settings("denied"):return false
			return await visual_title("auto","denied")
	return false

func early_settings() -> bool:
	current_target="early_open"
	data.early={"pressed_ms":elapsed(),"player_present":is_instance_valid(game),"was_ready":is_instance_valid(game) and game.is_node_ready() and game._title_data_initialized}
	var button:=nav(6)
	data.early.accessible=button.is_visible_in_tree() and not button.disabled
	if not data.early.accessible:return true
	await press(button)
	var reached:=await until(func()->bool:
		return is_instance_valid(game) and game.is_node_ready() and game._ui!=null and game._ui.preferences!=null and game._ui.preferences.is_visible_in_tree(),32000)
	if not check("early_entry",reached):return false
	prefs=game._ui.preferences
	if not check("early_display",row(0,"motion_title")!=null and settings_open()):return false
	data.early.opened_ms=elapsed()
	data.early.ready_at_open=game._title_data_initialized
	data.early.first_text=choice().text
	data.early.first_disabled=choice().disabled
	data.early.first_detail=row(0,"motion_title").get_node("Detail").text
	data.early.first_focus=fpath()
	if not game._title_data_initialized:
		check("early_hidden",choice().text==spec.labels.auto and painting().is_empty() and choice().disabled and data.early.first_detail=="正在读取进度……")
		if not choice().disabled:
			data.early.clicked_before_ready=not game._title_data_initialized
			await press(choice())
			var ids:Array=[]
			if sheet()!=null:
				for b:Button in sheet().card.find_children("Title_*","Button",true,false):ids.append(str(b.name))
			data.early.initial_ids=ids
			if not game._title_data_initialized:check("early_locked",ids.is_empty() or ids==["Title_auto"])
			if sheet()!=null and not game._title_data_initialized:
				# A modal freezes its owner. Do not infer a race is fixed just because the parent was paused.
				var became_ready:=await until(func()->bool:return game._title_data_initialized,3000)
				data.early.ready_inside_sheet=became_ready
				if not became_ready and sheet()!=null:
					await key(KEY_ESCAPE)
					await wait_s(.2)
	return true

func early_handoff() -> bool:
	if not data.early.accessible:return true
	if not check("early_stays_open",settings_open()):return false
	data.early.after_ms=elapsed()
	data.early.after_text=choice().text
	data.early.after_disabled=choice().disabled
	data.early.after_detail=row(0,"motion_title").get_node("Detail").text
	data.early.after_focus=fpath()
	if not data.early.ready_at_open:
		check("early_focus",not choice().has_focus() and (data.early.first_focus.is_empty() or data.early.after_focus==data.early.first_focus))
	if sheet()!=null:
		var ids:=[]
		for b:Button in sheet().card.find_children("Title_*","Button",true,false):
			ids.append(str(b.name).trim_prefix("Title_"))
		data.early.after_ids=ids
		var wanted:=["auto"]
		wanted.append_array(spec.expected)
		check("early_list_after",ids==wanted)
		await snap("early_open_sheet")
		await key(KEY_ESCAPE)
		await wait_s(.22)
	snapshot("early_ready")
	await snap("early_unchanged_tab")
	check("early_row_updated",choice().text==spec.labels[spec.title] and not choice().disabled and data.early.after_detail=="当前进度已解锁 3 幅新画面。")
	if not await open_list("early_ready"):return false
	if not await dismiss_list("early_ready","back"):return false
	return await close_settings("early_ready")

func runtime_identity() -> bool:
	var actual:Dictionary={}
	for k:String in spec.runtime:
		actual[k]=FileAccess.get_sha256("res://"+k)
	data.runtime=actual
	data.asset_sha256=FileAccess.get_sha256(OS.get_executable_path().get_base_dir().path_join("WinglessMotion.assets"))
	data.diagnostic=FileAccess.file_exists("res://__diagnostic__/not_for_release.json")
	var scripts:=[]
	var base_script:Script=prefs.get_script()
	while base_script!=null:
		scripts.append(base_script.resource_path)
		base_script=base_script.get_base_script()
	data.preference_chain=scripts
	return check("runtime_identity",actual.size()>=7 and actual==spec.runtime and data.diagnostic==spec.diagnostic and data.asset_sha256==spec.asset_sha256 and
		bridge.get_script()==bridge_source and game.get_script().resource_path=="res://formal/player.gd" and "res://system/settings.gd" in scripts)

func drive() -> void:
	current_target="startup"
	if not check("startup_art",await until(func()->bool:return is_instance_valid(art),21000)):
		finish()
		return
	var identity:int=art.get_instance_id()
	if which=="early" and not await early_settings():
		finish()
		return
	if not check("ready",await until(func()->bool:return is_instance_valid(game) and game.is_node_ready() and game._title_data_initialized and game._available and not game._progress_modes.busy,34000)):
		finish()
		return
	prefs=game._ui.preferences
	bridge=game.get_node_or_null("MotionBridge")
	if not bridge_exempt:
		if not check("bridge",is_instance_valid(bridge) and bridge.has_method("snapshot")):
			finish()
			return
		bridge_source=load("res://motion/bridge.gd")
		if not runtime_identity():
			finish()
			return
	recording=true
	ready_for_monitor=true
	await wait_s(.68)
	check("safe",game.all_ages_enabled() and mode()==spec.domain)
	check("same_artwork",is_instance_valid(art) and game.get_node("Title/Artwork").get_instance_id()==identity)
	var labels:=[]
	for b:Button in art.get_node("Menu").get_children():labels.append(b.accessibility_name)
	check("buttons",labels==MENU and art.get_node("Art/Version").is_visible_in_tree() and art.get_node("Products").is_visible_in_tree())
	var adapter:=[FileAccess.get_sha256("res://window_settings.gd"),FileAccess.get_sha256("res://formal/ui/h12_sides.gdshader")]
	data.display_adapter=adapter
	check("display_1440",adapter==["0105888b13d99414c9b06e4974a35549f051636d9c6d6be870bf1df6e21eb327","69d07466141f046ef151f5c9931a9ad5d5dc567f4efafc36497bbc070d31cd88"])
	check("rings_present",data.rings.size()==2 and art.get_node("StartRing").mouse_filter==Control.MOUSE_FILTER_IGNORE and art.get_node("ContinueRing").mouse_filter==Control.MOUSE_FILTER_IGNORE)
	if which=="cold":
		var rules=load("res://endings_probe.gd")
		data.rules=rules.run()
		data.rules_scope="in-memory combinations, independent of the persisted legacy profile scenarios"
		check("rules",data.rules.ok and data.rules.checks>=128)
	verify_legacy_history()
	data.window_has_focus=get_window().has_focus()
	if which=="early" and not await early_handoff():
		finish()
		return
	if not await visual_title(spec.startup,"boot"):
		finish()
		return
	await snap("boot")
	if spec.get("probe_exit",false):
		var exits=load("res://exit_probe.gd").new(self)
		var finished:bool=await exits.run()
		mark_exit("finished" if finished else "failed")
		finish(finished)
		return
	if which in ["sizes","flow-return"] and not await hiy09_pair("native"):
		finish()
		return
	var complete:=await general()
	if complete:check("interface_sound",not data.cues.is_empty())
	finish(complete)
