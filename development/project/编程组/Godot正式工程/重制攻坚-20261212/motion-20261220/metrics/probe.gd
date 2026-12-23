extends Node
# Installed only by a separate QA host. No readback of pixels, text or audio.
const SECOND := 1000000
const FIRST := "s01_01a.sob/line-13"
const CH := "s01_02a.sob/line-"
const EVENT := "s04_13b.sob/line-"
var out := OS.get_environment("M_OUT").replace("\\","/").simplify_path()
var trial := OS.get_environment("M_CASE")
var user_sync := OS.get_environment("M_UI_SYNC")
var api_pair := OS.get_environment("M_PAIR_API")=="1"
var hold_ms := int(OS.get_environment("M_HOLD_MS"))
var level := OS.get_environment("M_LEVEL")
var limit := int(OS.get_environment("M_TTL")) * SECOND
var loops := int(OS.get_environment("M_LOOPS"))
var player
var title
var closed := false
var events := []
var frames := []
var lines := []
var runs := []
var calls := []
var samples := []
var failures := []
var marks := {}
var phase := "boot"
var configs := {}
var current := ""
var current_stage := ""
var first_change := 0
var state_at := 0
var last_seen := 0
var epoch := 0.0
var trigger := 0
var ttl := 0
var next_sample := 0
var first_stamp := 0
var detail_time := 0
const SOUND_AT := [0,100,250,500,1150,2000,3000,4000,5000,6000]
var sound_index := 0

func _enter_tree():
	var user := OS.get_user_data_dir().replace("\\","/").simplify_path()
	if not out.begins_with("X:/") or not out.contains("/Wingless-FullMotion-20261219/formal/metrics/") or user!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release") or AudioServer.get_driver_name()!="Dummy" or OS.get_executable_path().replace("\\","/").simplify_path()!=out.path_join("host/Wingless.exe"):
		get_tree().quit(9)
		return
	process_mode=Node.PROCESS_MODE_ALWAYS
	first_stamp=Time.get_ticks_usec()
	epoch=Time.get_unix_time_from_system()
	ttl=first_stamp+limit
	stamp("probe_enter")
	get_tree().node_added.connect(added)
	RenderingServer.frame_post_draw.connect(frame)
	drive.call_deferred()

func stamp(tag, data={}):
	var t=Time.get_ticks_usec()
	events.append([tag,t,Engine.get_process_frames(),data])
	if not marks.has(tag):
		marks[tag]=t

func added(node):
	if node.scene_file_path=="res://formal/title_startup.tscn":
		title=node.get_node("Title")
		stamp("startup_added")
	elif node.scene_file_path=="res://formal/player.tscn":
		player=node
		stamp("player_added")
		node.ready_to_play.connect(func(): stamp("ready_signal"))
		node.state_changed.connect(state_changed)
		node.presentation_completed.connect(presented)

func presented(receipt):
	if trigger>0 and level=="trace":
		stamp("present",{"status":str(receipt.get("status",""))})

func state_changed(data):
	if data.get("kind")=="line":
		state_at=Time.get_ticks_usec()
	if trigger>0 and level=="trace":
		stamp("state",{"kind":data.get("kind"),"at":step()})

func _process(_dt):
	if not closed and ttl>0 and Time.get_ticks_usec()>ttl:
		finish("timeout:"+phase)

func step():
	if not valid():
		return ""
	var st=player._state
	var ref=st.get("reference",{})
	return str(ref.get("scene",st.get("scene","")))+"/"+str(ref.get("step",st.get("step","")))

func valid():
	return is_instance_valid(player) and player.is_node_ready()

func menu_ready():
	return valid() and player._title_data_initialized and player._available and not player._progress_modes.busy

func line_visible():
	return valid() and player._playing and player._state.get("kind")=="line" and player._overlay==null and not player._h12_chapter.visible and player._message.is_visible_in_tree() and player._message.visible_characters!=0 and not player._message.text.is_empty()

func stage_info():
	var s=player._presentation._stage
	if not is_instance_valid(s):
		return ["",0]
	var tag=str(s._background_data.get("asset",{}).get("asset_key",""))
	var n=0
	for key in s._sprite_data:
		var node=s._sprite_nodes.get(key)
		if not is_instance_valid(node) or not node.is_visible_in_tree() or node.modulate.a<=0:
			continue
		var asset=str(s._sprite_data[key].get("asset",{}).get("asset_key",""))
		if asset.contains(":CHR.LPK/"):
			n+=1
		tag+="|"+str(key)+":"+asset
	return [tag,n]

func device():
	return {"fps_cap":Engine.max_fps,"physics_hz":Engine.physics_ticks_per_second,
		"max_physics_steps":Engine.max_physics_steps_per_frame,
		"vsync":DisplayServer.window_get_vsync_mode(),"window":str(get_window().size),
		"viewport":str(get_window().get_visible_rect().size),"focused":get_window().has_focus(),
		"low_processor_usage":OS.low_processor_usage_mode,"low_sleep_us":OS.low_processor_usage_mode_sleep_usec,
		"focus_throttle":ProjectSettings.get_setting("application/run/low_processor_mode",null),
		"frame_delay_ms":ProjectSettings.get_setting("application/run/frame_delay_msec",null),
		"cpu_count":OS.get_processor_count(),"rendering_method":RenderingServer.get_current_rendering_method(),
		"user_args":OS.get_cmdline_user_args().size(),"test_profile":OS.has_environment("WINGLESS_FORMAL_TEST_PROFILE"),
		"display_override":is_instance_valid(get_node_or_null("/root/WinglessDisplay1440")),
		"gpu":RenderingServer.get_video_adapter_name(),"driver":AudioServer.get_driver_name()}

func extra():
	var a={"frame":frames.size(),"t":Time.get_ticks_usec(),"phase":phase,"focus":get_window().has_focus(),
		"vsync":DisplayServer.window_get_vsync_mode(),"fps_cap":Engine.max_fps,"nodes":get_tree().get_node_count(),
		"static_B":OS.get_static_memory_usage(),"video_B":RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED),
		"textures_B":RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED)}
	if valid() and is_instance_valid(player._presentation):
		var track=player._presentation._audio.get("voice")
		a["voice_playing"]=is_instance_valid(track) and track.playing and not track.stream_paused
		a["voice_set"]=player._presentation.has_current_voice()
		var catalog=player._presentation._catalog
		if is_instance_valid(catalog):
			a["tex_count"]=catalog._textures.size()
			a["scenes"]=catalog._loaded_scenes.size()
			var p=catalog._pictures
			if is_instance_valid(p):
				a["pic_weak"]=p._textures.size()
				a["pic_held"]=p._recent.size()
				a["pic_scenes"]=p._loaded_scenes.size()
				a["base_B"]=p._composition_base_bytes
				a["preflight"]=p._preflight_decoded.size()
				if level=="trace":
					a["retained_B"]=p._retained_texture_bytes()
		var bridge=player.get_node_or_null("MotionBridge")
		if is_instance_valid(bridge) and bridge.has_method("snapshot"):
			var m=bridge.snapshot()
			a["bridge"]=[m.get("mode"),m.get("active"),m.get("paused"),m.get("seeking")]
			a["motion"]={"scope":m.get("scope"),"ambient_hz":m.get("ambient_hz"),
				"modules":m.get("modules"),"cache_bytes":m.get("cache_bytes")}
	samples.append(a)

func trace(label):
	if level!="trace" or not valid():
		return
	var systems={"session":player._session,"store":player._session._store,
		"history":player._navigation._history,"pictures":player._presentation._catalog._pictures}
	var peek={}
	for key in systems:
		if is_instance_valid(systems[key]) and systems[key].has_method("metrics_peek"):
			peek[key]=systems[key].metrics_peek()
	stamp("diagnostic",{"tag":label,"at":step(),"peek":peek})

func first_when(key,ok):
	if ok and not marks.has(key):
		stamp(key)

func initial_title():
	if not (is_instance_valid(title) and title.is_node_ready()):
		return
	var host=title.get_parent()
	if host and host.scene_file_path=="res://formal/title_startup.tscn":
		first_when("prepare_script",host._opening._scripts.has("res://formal/main_opening_preparation.gd"))
		first_when("session_script",host._opening._scripts.has("res://formal/session.gd"))
		first_when("player_request",host._player_requested)
		first_when("title_work",host._title_work!=null)
		first_when("staged_player",host._staged_player!=null)
	var a=title.get_node_or_null("Artwork")
	if not is_instance_valid(a) or not a.is_node_ready() or not a.is_visible_in_tree():
		return
	var b=a.get_node_or_null("Menu/Button2")
	if is_instance_valid(b):
		var notice=title.has_method("startup_notice_active") and title.startup_notice_active()
		var clear=b.is_visible_in_tree() and not b.disabled and not notice
		first_when("continue_enabled",clear)
		first_when("continue_admitted",clear and not a._busy[1] and menu_ready())
	for i in min(a._rings.size(),2):
		var key="ring"+str(i)
		first_when(key+"_busy",a._busy[i])
		if marks.has(key+"_busy"):
			first_when(key+"_ready",not a._busy[i])
			first_when(key+"_hidden",not a._rings[i].visible and not a._busy[i])

func audio_identity(t):
	if sound_index>=SOUND_AT.size() or t-last_seen<SOUND_AT[sound_index]*1000:
		return
	var bus=player._presentation
	var channels={}
	for name in bus._audio_paths:
		if name!="voice" and not str(name).begins_with("bgm"):
			continue
		var path=str(bus._audio_paths[name])
		var track=bus._audio.get(name)
		var data={"basename":path.get_file(),"path_sha256":path.sha256_text()}
		if is_instance_valid(track):
			data["playing"]=track.playing
			data["paused"]=track.stream_paused
			data["offset"]=track.get_playback_position() if track.playing else null
			data["start"]=track.get_meta("start_frame",-1)
		channels[name]=data
	stamp("event_audio",{"target_ms":SOUND_AT[sound_index],"actual_us":t-last_seen,
		"voice_set":bus.has_current_voice(),"channels":channels,"at":current})
	sound_index+=1

func frame():
	if closed:
		return
	var t=Time.get_ticks_usec()
	if frames.is_empty():
		stamp("first_draw")
	if level!="light" and not marks.has("first_line"):
		initial_title()
	if not marks.has("menu_draw") and is_instance_valid(title) and title.is_node_ready():
		var b=title.get_node_or_null("Artwork/Menu/Button1")
		var notice=title.has_method("startup_notice_active") and title.startup_notice_active()
		if is_instance_valid(b) and b.is_visible_in_tree() and not b.disabled and not notice:
			stamp("menu_draw")
			configs["menu"]=device()
	if not marks.has("full_menu") and marks.has("menu_draw") and menu_ready() and title.is_visible_in_tree():
		stamp("full_menu")
		configs["menu_full"]=device()
	if level!="light" and t>=next_sample:
		extra()
		next_sample=t+SECOND
	if level!="light" and trigger>0 and first_change==0 and valid():
		var stage=stage_info()
		if stage[0]!=current_stage:
			first_change=t
	if line_visible():
		var pos=step()
		if pos!=current:
			var s=stage_info()
			current=pos
			current_stage=s[0]
			var v=player._presentation
			var track=v._audio.get("voice")
			var playing=is_instance_valid(track) and track.playing and not track.stream_paused
			var voice_start=int(track.get_meta("start_frame",-1)) if is_instance_valid(track) else -1
			lines.append({"t":t,"at":pos,"actors":s[1],"stage":s[0],"phase":phase,
				"history":player._navigation.history_size(),"voice_set":v.has_current_voice(),
				"voice_playing":playing,"voice_frame":voice_start,"frame":Engine.get_process_frames(),
				"state":state_at})
			if not marks.has("first_line"):
				stamp("first_line",{"at":pos})
				configs["body"]=device()
			last_seen=t
			sound_index=0
		if trial=="event" and current==EVENT+"89":
			audio_identity(t)
	var elapsed=Time.get_ticks_usec()-t
	detail_time+=elapsed
	frames.append([t,phase,elapsed,Engine.get_frames_drawn()])

func finish(reason=""):
	if closed:
		return
	closed=true
	var t=Time.get_ticks_usec()
	var end_epoch=Time.get_unix_time_from_system()
	var result={"case":trial,"pid":OS.get_process_id(),"level":level,"ok":reason.is_empty() and failures.is_empty(),
		"reason":reason,"failures":failures,"phase":phase,"at":step(),"config":configs,
		"first_us":first_stamp,"first_unix":epoch,"last_us":t,"last_unix":end_epoch,
		"frames":frames,"calls":calls,"samples":samples,"lines":lines,"runs":runs,
		"marks":marks,"events":events,"observer_us":detail_time}
	var f=FileAccess.open(out.path_join("timing.json"),FileAccess.WRITE)
	f.store_string(JSON.stringify(result,"",true,true))
	f.close()
	get_tree().quit(0 if result.ok else 4)

func wait_ms(ms):
	await get_tree().create_timer(float(ms)/1000.0).timeout

func idle(tag,ms):
	phase=tag+"_warmup"
	await wait_ms(450)
	phase=tag
	await wait_ms(ms)

func mouse(pos,button=MOUSE_BUTTON_LEFT,view=null):
	var win=get_window() if view==null else view
	var move=InputEventMouseMotion.new()
	move.position=pos
	move.global_position=pos
	win.push_input(move,true)
	for down in [true,false]:
		var e=InputEventMouseButton.new()
		e.position=pos
		e.global_position=pos
		e.pressed=down
		e.button_index=button
		e.button_mask=(1<<(button-1)) if down else 0
		win.push_input(e,true)

func press(control):
	mouse(control.get_global_transform_with_canvas()*(control.size*.5),MOUSE_BUTTON_LEFT,control.get_viewport())

func key(code):
	for down in [true,false]:
		var e=InputEventKey.new()
		e.keycode=code
		e.physical_keycode=code
		e.pressed=down
		get_window().push_input(e,true)

func confirm(tag):
	var control
	if player.has_node("SystemSheet"):
		control=player.get_node("SystemSheet").accept
	elif player._confirm.visible:
		control=player._confirm.get_ok_button()
	if not is_instance_valid(control):
		return false
	await wait_ms(220)
	stamp(tag+"_confirm")
	press(control)
	return true

func drive():
	while not marks.has("menu_draw"):
		await get_tree().process_frame
	if trial=="opening":
		await begin_main()
	else:
		while not marks.has("full_menu"):
			await get_tree().process_frame
		if trial=="title":
			await idle("title",maxi(1000,20550-int((Time.get_ticks_usec()-marks["menu_draw"])/1000)))
			finish()
			return
		if trial in ["trip","history"]:
			await wait_ms(260)
			await begin_main()
		else:
			await idle("title",1500)
			if not user_sync.is_empty():
				if not await set_display_ui(user_sync=="on",false):
					finish("settings control")
					return
			await resume()
	if closed:
		return
	trace("first")
	if trial=="trip":
		await reference_trip()
	elif trial=="history":
		await long_test()
	elif trial=="opening":
		await idle("intro",1200)
		await click_next()
	elif trial=="page":
		await idle("page",1200)
		await back()
	elif trial=="cap":
		if not await walking(CH+"95"):
			return
		await cadence_diagnostic()
	elif trial=="event":
		await idle("before_event",1200)
		await slot_loop(EVENT+"81",EVENT+"89")
		await back()
	elif trial=="scene":
		await idle("before_scene",1200)
		await slot_loop(CH+"14",CH+"79")
		await back()
	elif trial=="noise":
		if not await walking(CH+"95"):
			return
		await idle("noise",5200)
		await slot_loop(CH+"95",CH+"105")
		await back()
	elif trial=="pair":
		await idle("pair",maxi(4500,hold_ms))
		await slot_loop(CH+"938",CH+"942")
		if api_pair and not closed:
			await direct_pair()
		await back()
	else:
		await idle("intro",1200)
		await slot_loop(FIRST,"s01_01a.sob/line-53")
		await reading_modes()
		await back()
	if not closed and not user_sync.is_empty():
		if not await set_display_ui(true,true):
			finish("display restoration")
			return
	if not closed:
		trace("end")
		finish()

# Reach the same controls as the user. Only a fresh isolated test profile is admitted.
func set_display_ui(want,restore):
	phase="sync_restore" if restore else "sync_set"
	var panel=player._ui.preferences
	var open_btn=title.get_node_or_null("Artwork/Menu/Button6")
	if not is_instance_valid(open_btn) or not open_btn.is_visible_in_tree() or open_btn.disabled:
		return false
	if not restore and (Engine.max_fps!=60 or DisplayServer.window_get_vsync_mode()!=DisplayServer.VSYNC_ENABLED):
		return false
	stamp(phase+"_before",device())
	press(open_btn)
	await wait_ms(420)
	if not panel.is_visible_in_tree() or panel._active!=0:
		return false
	var vs=panel.find_child("vsync",true,false)
	var caps=panel.find_child("frame_cap",true,false)
	if not is_instance_valid(vs) or not is_instance_valid(caps):
		return false
	var toggle
	for c in vs.get_children():
		if c is Button:
			toggle=c
	var sixty=caps.get_node_or_null("Option1")
	if not is_instance_valid(toggle) or not is_instance_valid(sixty) or not toggle.is_visible_in_tree() or not sixty.is_visible_in_tree() or toggle.disabled or sixty.disabled:
		return false
	if panel._values.vsync!=want:
		press(toggle)
		await wait_ms(210)
	press(sixty)
	await wait_ms(210)
	var accepted=panel._values.vsync==want and panel._values.frame_cap==60 and player._ui.values.vsync==want
	press(panel.get_node("Back"))
	await wait_ms(430)
	var dev=device()
	stamp(phase+"_done",{"device":dev,"via_ui":accepted,"closed":not panel.is_visible_in_tree()})
	return accepted and not panel.is_visible_in_tree() and title.is_visible_in_tree() and dev.focused and dev.fps_cap==60 and dev.vsync==(1 if want else 0)

func begin_main():
	phase="opening"
	var b=title.get_node("Artwork/Menu/Button1")
	b.pressed.connect(func():stamp("start_pressed"),CONNECT_ONE_SHOT)
	stamp("start_input")
	press(b)
	await RenderingServer.frame_post_draw
	stamp("start_post")
	var skip=0
	while not marks.has("first_line"):
		var holder=title.get_parent()
		var display=holder._opening._presentation if holder.has_method("_try_opening") else holder._presentation
		if display and display.movie_active() and Time.get_ticks_msec()-skip>650:
			if display._movie._op_mode and not marks.has("opening_wait"):
				if not display._movie._op_wait_live:
					await get_tree().process_frame
					continue
				stamp("opening_wait")
				await wait_ms(500)
			stamp("skip_opening")
			mouse(Vector2(420,360),MOUSE_BUTTON_RIGHT)
			skip=Time.get_ticks_msec()
		await get_tree().process_frame
	if current!=FIRST or not marks.has("start_pressed"):
		finish("unexpected opening")
		return
	await wait_ms(900)

func row_focus(control):
	if not control is Button:
		return
	var ui=player._ui.storage
	var ix=ui._rows.find(control)
	if ix>=0:
		stamp("row_focus",{"bank":ui.bank,"page":1+ui._page_index(),"row":ix+1,
			"index":ui._selected,"key":ui.key_at(ui._selected)})

func resume():
	phase="continue"
	var b=title.get_node("Artwork/Menu/Button2")
	if b.disabled:
		finish("continue unavailable")
		return
	if trial=="page":
		player._ui.storage.get_viewport().gui_focus_changed.connect(row_focus)
	b.pressed.connect(func():stamp("continue_pressed"),CONNECT_ONE_SHOT)
	stamp("continue_input")
	press(b)
	await RenderingServer.frame_post_draw
	stamp("continue_post")
	await wait_ms(720)
	await confirm("continue")
	while not marks.has("first_line"):
		await get_tree().process_frame
	stamp("continue_done")
	if trial=="page":
		var ui=player._ui.storage
		var selected=ui.key_at(ui._selected)
		ui.get_viewport().gui_focus_changed.disconnect(row_focus)
		var focused=false
		for e in events:
			if e[0]=="row_focus" and e[3].key==selected and e[3].row==1+ui._selected%6:
				focused=true
		stamp("page_result",{"bank":ui.bank,"page":1+ui._page_index(),"key":selected,"focus":focused})
		if not focused or ui.bank!=0 or 1+ui._page_index()!=20 or selected not in ["slot-119","slot-120"]:
			failures.append("page selection or row focus")
	var expected={"pair":CH+"938","noise":CH+"83","cap":CH+"83","scene":CH+"14","event":EVENT+"81"}.get(trial,FIRST)
	if current!=expected or not marks.has("continue_pressed"):
		finish("wrong fixture")
		return
	if trial=="pair" and lines.back().actors<2:
		failures.append("pair count")

func at(tag):
	return valid() and player._state.get("kind")=="line" and step()==tag

func click_next():
	await get_tree().process_frame
	if not line_visible():
		return
	var before=current
	var old_stage=current_stage
	var reveal=player._message.visible_characters>=0
	trace("click_before")
	first_change=0
	trigger=Time.get_ticks_usec()
	mouse(Vector2(420,360))
	var pushed=Time.get_ticks_usec()
	await RenderingServer.frame_post_draw
	var post=frames.back()[0]
	var deadline=trigger+15*SECOND
	while current==before and (not line_visible() or player._state.get("kind")!="line" or step()!=before):
		if Time.get_ticks_usec()>deadline:
			finish("advance wait")
			return
		await RenderingServer.frame_post_draw
	if current!=before:
		calls.append({"input":trigger,"dispatch":pushed-trigger,"post":post-trigger,
			"draw":last_seen-trigger,"state":state_at-trigger if state_at>=trigger else null,
			"stage_draw":first_change-trigger if first_change>0 else null,
			"from":before,"to":current,"changed":current_stage!=old_stage,"phase":phase,
			"actors":lines.back().actors,"voice":lines.back().voice_playing,
			"new_voice":lines.back().voice_playing and lines.back().voice_set})
	else:
		calls.append({"input":trigger,"dispatch":pushed-trigger,"post":post-trigger,"from":before,"same":true,"revealing":reveal,"phase":phase})
	trigger=0
	first_change=0
	if before!=current:
		trace("line:"+current)

func walking(want):
	phase="manual"
	for i in 400:
		if closed:
			return false
		if line_visible():
			var loc=step().split("/line-")
			var goal=want.split("/line-")
			if loc.size()!=2 or loc[0]!=goal[0] or int(loc[1])>int(goal[1]):
				finish("unexpected line")
				return false
		if at(want) and line_visible():
			if player._message.visible_characters>=0:
				await click_next()
			await wait_ms(160)
			if not at(want):
				finish("target moved")
				return false
			return true
		if not line_visible():
			await RenderingServer.frame_post_draw
			continue
		if player._state.get("kind")!="line":
			finish("unexpected input gate")
			return false
		await click_next()
	finish("target not reached")
	return false

func quick(op,target):
	phase=op
	var before=step()
	var ref=player._ui.system_hub.latest_quick()
	trace("before_"+op)
	var st=Time.get_ticks_usec()
	key(KEY_F7 if op=="save" else KEY_F8)
	var key_end=Time.get_ticks_usec()
	await RenderingServer.frame_post_draw
	var first=frames.back()[0]
	var confirm_start=Time.get_ticks_usec()
	var had=await confirm(op)
	if had:
		confirm_start=events.back()[1]
	var returned=Time.get_ticks_usec()
	await RenderingServer.frame_post_draw
	while player._storage_busy or player._ui.pending_quick_load!=null or not line_visible():
		await RenderingServer.frame_post_draw
	var draw=frames.back()[0]
	var after=player._ui.system_hub.latest_quick()
	var ok=(after!=ref and not after.is_empty()) if op=="save" else (at(target) and before!=target)
	runs.append({"op":"ui_"+op,"from":before,"to":step(),"begin":st,"key_us":key_end-st,
		"first_us":first-st,"confirm":had,"direct_us":returned-confirm_start if had else key_end-st,
		"post_us":draw-confirm_start if had else first-st,"total_us":draw-st,"verified":ok})
	if not ok:
		finish("UI "+op+" failed")
		return
	trace(op)
	await wait_ms(180)

func slot_loop(start,end):
	phase="prepare"
	if not await walking(start):
		return
	for i in loops:
		await quick("save",start)
		if closed or not await walking(end):
			return
		if trial=="event":
			if not current_stage.to_lower().contains("ot:pic.lpk/ai_07.elg"):
				finish("approved event inactive")
				return
			stamp("event_seen",{"at":current,"loop":i})
			if i==0:
				await idle("event",maxi(6000,hold_ms))
		if trial=="pair" and i==0:
			await idle("pair_voice",4200)
		await quick("load",start)
		if closed:
			return

# Direct loads run separately from F8. Both use the same 938 quick save.
func direct_pair():
	for i in loops:
		if not await walking(CH+"942"):
			return
		await wait_ms(510)
		phase="pair_api_load"
		var start=Time.get_ticks_usec()
		var state=player.request_quick_storage("load")
		var direct=Time.get_ticks_usec()-start
		await RenderingServer.frame_post_draw
		var delta=frames.back()[0]-start
		var ok=state.get("status")=="loaded" and at(CH+"938") and current==CH+"938" and line_visible()
		runs.append({"op":"pair_api_load","from":CH+"942","to":step(),"direct_us":direct,"post_us":delta,"verified":ok})
		if not ok:
			finish("pair direct load failed")
			return
		await wait_ms(450)

func reading_modes():
	if closed:
		return
	phase="auto"
	key(KEY_A)
	await RenderingServer.frame_post_draw
	var active_auto=player._ui.mode=="自动"
	var before=current
	var start=Time.get_ticks_usec()
	while current==before and active_auto and Time.get_ticks_usec()-start<12*SECOND:
		await RenderingServer.frame_post_draw
	if player._ui.mode=="自动":
		key(KEY_A)
	stamp("auto_cycle",{"active":active_auto,"from":before,"to":current,"elapsed":Time.get_ticks_usec()-start})
	if not active_auto or before==current:
		failures.append("auto")
	await wait_ms(300)
	phase="skip"
	before=current
	start=Time.get_ticks_usec()
	key(KEY_S)
	await RenderingServer.frame_post_draw
	var active_skip=player._ui.mode=="快进"
	var n=lines.size()
	while lines.size()-n<8 and player._ui.mode=="快进" and Time.get_ticks_usec()-start<4*SECOND:
		await RenderingServer.frame_post_draw
	if player._ui.mode=="快进":
		key(KEY_S)
	stamp("skip_cycle",{"active":active_skip,"from":before,"to":current,"elapsed":Time.get_ticks_usec()-start})
	if not active_skip or before==current:
		failures.append("skip")
	await wait_ms(300)

func back():
	if closed:
		return
	phase="return"
	stamp("return_input")
	press(player._ui.actions._buttons[10])
	await RenderingServer.frame_post_draw
	stamp("return_post")
	await confirm("return")
	await RenderingServer.frame_post_draw
	while player._playing or not title.is_visible_in_tree() or not menu_ready():
		await RenderingServer.frame_post_draw
	stamp("returned")
	await idle("returned_title",1200)

# r10 comparison path. Calls to the game API are kept out of the UI latency series.
func fast_until(want):
	phase="r10_advance"
	for i in 6500:
		if at(want):
			if player._message.visible_characters>=0:
				player._advance()
			await wait_ms(620)
			stamp("point",{"at":step(),"history":player._navigation.history_size()})
			return true
		if player._h12_chapter.visible:
			player._h12_chapter.release()
		elif player._state.get("kind") in ["blocked","choice","age_intermission"] or player._overlay!=null or player._state.get("scene","") not in ["", "s01_01a.sob", "s01_02a.sob"]:
			break
		elif player._state.get("kind")=="line":
			player._advance()
		await get_tree().process_frame
	finish("r10 point missed")
	return false

func slot_call(op,target):
	phase="r10_"+op
	var before=step()
	trace("before_api_"+op)
	var start=Time.get_ticks_usec()
	var r=player.request_quick_storage(op)
	var actual=Time.get_ticks_usec()-start
	var ok=r.get("status")==("saved" if op=="save" else "loaded") and at(target)
	runs.append({"op":"api_"+op,"from":before,"to":step(),"begin":start,"direct_us":actual,"verified":ok})
	trace("api_"+op)
	if not ok:
		finish("direct "+op+" failed")
	elif op=="load":
		await wait_ms(450)

func log_jump(tag):
	var nav=player._navigation
	phase="log_open"
	var t=Time.get_ticks_usec()
	player._open_navigation(false)
	var opened=Time.get_ticks_usec()-t
	await wait_ms(350)
	var token=tag.split("/")
	var want=token[0]+'","'+token[1]
	for i in nav.history_size():
		var id=nav._history.log_row_id(i)
		if want in id:
			nav._choose_line(id)
			await wait_ms(160)
			if not nav.has_confirmation():
				break
			phase="log_jump"
			trace("before_log")
			t=Time.get_ticks_usec()
			nav._confirm_jump()
			var direct=Time.get_ticks_usec()-t
			await wait_ms(760)
			runs.append({"op":"log_jump","open_us":opened,"direct_us":direct,"verified":at(tag),"to":step()})
			trace("log")
			if at(tag):
				return true
			break
	finish("log jump failed")
	return false

func reference_trip():
	if not await fast_until(CH+"10") or not await fast_until(CH+"14"):
		return
	await slot_call("save",CH+"14")
	if closed or not await fast_until(CH+"83"):
		return
	await slot_call("load",CH+"14")
	if closed or not await fast_until(CH+"83"):
		return
	await slot_call("save",CH+"83")
	if closed or not await fast_until(CH+"95"):
		return
	await slot_call("load",CH+"83")
	if closed or not await fast_until(CH+"95") or not await log_jump(CH+"14") or not await fast_until(CH+"95"):
		return
	phase="flow_open"
	var nav=player._navigation
	player._open_navigation(true)
	await wait_ms(240)
	if nav.cleared_catalog_available():
		nav.set_cleared_catalog_expanded(true)
	var target="OT:s01_02a.sob"
	var slot=nav._catalog_slot(target) if nav.cleared_catalog_available() else nav._history.route_slot(target)
	nav._choose_slot(slot)
	await wait_ms(130)
	if not nav.has_confirmation():
		finish("flow unavailable")
		return
	phase="flow_jump"
	trace("before_flow")
	var t=Time.get_ticks_usec()
	nav._confirm_jump()
	var direct=Time.get_ticks_usec()-t
	await wait_ms(820)
	runs.append({"op":"flow_jump","direct_us":direct,"verified":at(CH+"10"),"to":step()})
	trace("flow")
	if not at(CH+"10"):
		finish("flow entry")
		return
	if not await fast_until(CH+"95"):
		return
	phase="cadence95"
	var samples_us=[]
	var previous=Time.get_ticks_usec()
	for i in 48:
		await RenderingServer.frame_post_draw
		var now=Time.get_ticks_usec()
		samples_us.append(now-previous)
		previous=now
	stamp("cadence",{"at":step(),"intervals":samples_us})
	await fast_until(CH+"105")

func cap_process():
	if phase.begins_with("capture_"):
		stamp("p")

func cap_pre():
	if phase.begins_with("capture_"):
		stamp("pre")

func cap_round(k,n,v):
	phase="settle_"+k
	Engine.max_fps=n
	DisplayServer.window_set_vsync_mode(v)
	await wait_ms(650)
	var dev=device()
	stamp("cap_start",{"label":k,"device":dev,"expected":[n,v],"at":step()})
	if dev.fps_cap!=n or dev.vsync!=v or not dev.focused or step()!=CH+"95":
		failures.append("cap "+k+" not applied")
	phase="capture_"+k
	var times=[]
	var prev=0
	for i in 73:
		await RenderingServer.frame_post_draw
		var now=frames.back()[0]
		stamp("post",{"tick":now,"drawn":Engine.get_frames_drawn(),"focus":get_window().has_focus()})
		if i>0:
			times.append(now-prev)
		prev=now
	stamp("cap_end",{"label":k,"device":device(),"intervals":times,"at":step()})
	times.sort()
	return times[35]

func cadence_diagnostic():
	var n=Engine.max_fps
	var v=DisplayServer.window_get_vsync_mode()
	if n!=60 or v!=DisplayServer.VSYNC_ENABLED:
		failures.append("unexpected initial settings")
		return
	get_tree().process_frame.connect(cap_process)
	RenderingServer.frame_pre_draw.connect(cap_pre)
	phase="cadence_warm"
	await wait_ms(1700)
	var a=await cap_round("A",n,v)
	var b=await cap_round("B",0,v)
	var c=await cap_round("C",n,DisplayServer.VSYNC_DISABLED)
	var repeat_a=await cap_round("A2",n,v)
	if failures.is_empty() and abs(b-a)<=a*.05 and abs(c-a)<=a*.05 and abs(repeat_a-a)<=a*.05:
		await cap_round("D",0,DisplayServer.VSYNC_DISABLED)
	phase="restored"
	Engine.max_fps=n
	DisplayServer.window_set_vsync_mode(v)
	await wait_ms(400)
	stamp("restored",device())
	get_tree().process_frame.disconnect(cap_process)
	RenderingServer.frame_pre_draw.disconnect(cap_pre)

func long_test():
	if not await fast_until(CH+"889"):
		return
	await slot_call("save",CH+"889")
	if closed or not await fast_until(CH+"895"):
		return
	await slot_call("load",CH+"889")
	if closed or not await fast_until(CH+"895") or not await log_jump(CH+"889"):
		return
	await fast_until(CH+"895")
