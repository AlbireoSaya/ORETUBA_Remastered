extends Node
## External isolated autoload. It never invokes a motion service or writes pixel/audio data.
var folder:=OS.get_environment("STORY_OUT").replace("\\","/").simplify_path()
var scenario:=OS.get_environment("STORY_CASE")
var run_mode:=OS.get_environment("STORY_MODE")
var game
var armed:=false
var sealed:=false
var deadline:int
var data:={"ok":false,"checks":{},"cards":[],"errors":[]}

func _enter_tree()->void:
	if not folder.begins_with("X:/") or not folder.contains("/Wingless-FullMotion-20261219/formal/regression/") \
			or not folder.ends_with("/"+scenario) or FileAccess.file_exists(folder.path_join("result.json")) \
			or OS.get_executable_path().replace("\\","/").simplify_path()!=folder.get_base_dir().path_join("host/Wingless.exe") \
			or OS.get_user_data_dir().replace("\\","/").simplify_path()!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") \
			or AudioServer.get_driver_name()!="Dummy" or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release") \
			or run_mode not in ["base","off","live","missing"] or OS.get_environment("STORY_PIN").length()!=64:
		get_tree().quit(10)
		return
	data.merge({"mode":run_mode,"case":scenario,"pin":OS.get_environment("STORY_PIN")})
	process_mode=Node.PROCESS_MODE_ALWAYS
	get_tree().node_added.connect(func(n:Node)->void:
		if n.scene_file_path=="res://formal/player.tscn":game=n)
	deadline=Time.get_ticks_msec()+320000
	drive.call_deferred()

func _process(_dt:float)->void:
	if deadline==0:return
	if sealed:
		if Time.get_ticks_msec()>deadline:get_tree().quit(16)
		return
	if Time.get_ticks_msec()>deadline:
		check(false,"timeout")
		finish()
	elif armed and not game.all_ages_enabled():
		check(false,"age-changed")
		finish()
	elif armed and game._playing and (game._state.get("kind")=="blocked" or game._status.is_visible_in_tree()):
		check(false,"blocked")
		finish()

func report()->void:
	var file:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	if file==null:
		get_tree().quit(12)
		return
	file.store_string(JSON.stringify(data,"\t",true,true))
	file.close()

func check(ok:bool,label:String)->bool:
	if data.checks.has(label):ok=false
	data.checks[label]=ok
	if not ok:data.errors.append(label)
	report()
	return ok

func finish()->void:
	if not deadline:return
	deadline=0
	data.ok=data.errors.is_empty()
	report()
	get_tree().quit(0 if data.ok else 11)

# Same real window inputs as ui-r40/tests/reading/actions_probe.gd.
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

func _ref()->Dictionary:
	return game._reference(game._state)

func _scene()->String:
	var r:=_ref()
	return str(r.get("source",""))+":"+str(r.get("scene",""))

func _step()->String:
	return str(_ref().get("step",""))

func _line()->bool:
	return game._playing and game._state.get("kind")=="line" and game._overlay==null

func _location()->Array:
	var r:=_ref()
	return [r.get("source",""),r.get("scene",""),r.get("step","")]

func _channel(player)->Dictionary:
	if not is_instance_valid(player) or player.stream==null:return {}
	return {"stream":str(player.stream.get_instance_id()),"playing":player.playing,"paused":player.stream_paused,"bus":str(player.bus),
		"seconds":player.get_playback_position(),"duration":player.stream.get_length(),"start":player.get_meta("start_frame",-1)}

func voice_state()->Dictionary:
	if game._prelude_active():
		return _channel(game._prelude_opening._audio.player("5"))
	return _channel(game._presentation._audio.get("voice"))

func _audio()->Dictionary:
	var tracks:={}
	for channel:String in game._presentation._audio_paths:
		if channel=="voice" or channel.begins_with("bgm"):
			tracks[channel]=game._presentation._audio_paths[channel]
	return tracks

func _asset(item:Dictionary)->String:
	var asset:Dictionary=item.get("asset",{})
	return str(asset.get("asset_key",asset.get("path",asset.get("asset_path",""))))

func _module(node:Node)->Dictionary:
	if is_instance_valid(node) and node.has_method("snapshot"):
		return node.call("snapshot")
	return {}

func _pose()->Dictionary:
	var service=game.get_node_or_null("MotionBridge/actors")
	var dump:=_module(service)
	var entries:Array=dump.get("actors",[])
	var signals:={}
	var ready:=0
	for a:Dictionary in entries:
		var name_id:=str(a.get("key",""))+"@"+str(a.get("id",""))
		if not a.get("ready",false) or a.get("mode")!="dynamic" or int(a.get("vertices",0))<=0:continue
		ready+=1
		signals[name_id]=[a.get("breath"),a.get("blink"),a.get("mouth")]
	var visible_count:=0
	var bindings:=[]
	for holder:Node in get_tree().get_nodes_in_group("_formal_portrait_candidates"):
		var node=holder.get_node_or_null("MotionPortrait")
		if node is CanvasItem and node.is_visible_in_tree() and not node.is_queued_for_deletion() and node.modulate.a>0.0 \
				and holder is CanvasItem and holder.modulate.a>0.0 and holder.self_modulate.a<.001:
			visible_count+=1
			var link:Dictionary=holder.get_meta("_formal_portrait_request",{})
			bindings.append({"kind":link.get("kind",""),"key":link.get("key",""),"asset":_asset(link),
				"request_hash":JSON.stringify(link.get("asset",{}),"",true,true).sha256_text(),
				"texture_size":str(holder.get("texture").get_size()) if holder.get("texture") else "",
				"parent_index":holder.get_index(),"node":node.get_class()})
	return {"actor_count":int(dump.get("count",0)),"live_nodes":visible_count,"active_mesh":mini(visible_count,ready),
		"signals":signals,"actors":entries.duplicate(true),"bindings":bindings}

func _digest()->String:
	# The central upper story region excludes dialogue, next-page indicator and HUD.
	var image:=get_window().get_texture().get_image()
	if image==null or image.is_empty():return ""
	var size:=image.get_size()
	var area:=Rect2i(roundi(.15*size.x),roundi(.1*size.y),roundi(.7*size.x),roundi(.5*size.y))
	var hash:=HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(image.get_region(area).get_data())
	return hash.finish().hex_encode()

func _allowed(stage_state:Dictionary)->bool:
	return game.all_ages_enabled() and not game._age_rating.stage_has_protected_asset(stage_state) \
		and (not game._playing or (not game.age_reference_locked(_ref()) and not game._age_rating.scene_locked(_ref())))

func mark(tag:String,observe:=false)->bool:
	var stage=game._presentation._stage
	var state:Dictionary=stage.snapshot()
	if not _allowed(state):return check(false,"not-allowed-"+tag)
	var layers:=[]
	var slots:Array=state.layers.keys()
	slots.sort()
	for slot:String in slots:
		var item:Dictionary=state.layers[slot]
		var rect:=[]
		for coord in item.rect:rect.append(snappedf(float(coord),.01))
		layers.append({"slot":slot,"key":_asset(item),"z":item.z,"alpha":snappedf(float(item.opacity),.001),"rect":rect})
	var order:=slots.duplicate()
	order.sort_custom(func(a:String,b:String)->bool:return stage._sprite_nodes[a].get_index()<stage._sprite_nodes[b].get_index())
	var bridge=game.get_node_or_null("MotionBridge")
	var policy:=_module(bridge)
	var resources:=_module(game.get_node_or_null("MotionBridge/resources"))
	var motion_voice:=_module(game.get_node_or_null("MotionBridge/voice"))
	var card:={"tag":tag,"position":_location(),"kind":game._state.get("kind",""),"age_ok":_allowed(state),
		"body":str(game._ui.reader.pages.full()).sha256_text(),"cursor":game._ui.reader.pages.cursor(),
		"background":_asset(state.background),"layers":layers,"order":order,"voice":voice_state(),"audio_keys":_audio(),
		"motion_audio":bridge.find_children("*","AudioStreamPlayer",true,false).size() if bridge!=null else 0,
		"bridge_mode":policy.get("mode","absent"),"policy":policy,"resources":resources,"motion_voice":motion_voice,
		"frame_hash":"","pixels_changed":false,"moving":0}
	card.merge(_pose())
	if observe:
		var moved:={}
		card.samples=[]
		for i in (15 if tag=="kur279" else 4):
			if i!=0:await wait_s(.13)
			await RenderingServer.frame_post_draw
			if _location()!=card.position or not _allowed(stage.snapshot()):return check(false,"unstable-"+tag)
			var image_hash:=_digest()
			if image_hash.is_empty():return check(false,"viewport-"+tag)
			if i==0:card.frame_hash=image_hash
			elif image_hash!=card.frame_hash:card.pixels_changed=true
			var pose:=_pose()
			for actor:String in pose.signals:
				if card.signals.has(actor) and pose.signals[actor]!=card.signals[actor]:moved[actor]=true
			var mouths:={}
			for subject:Dictionary in pose.actors:
				mouths[str(subject.get("character_id",""))]=subject.get("mouth",0.0)
			card.samples.append({"frame":Engine.get_frames_drawn(),"hash":image_hash,"pose":pose.signals,
				"mouths":mouths,"voice":voice_state(),"motion_voice":_module(game.get_node_or_null("MotionBridge/voice"))})
		card.moving=moved.size()
	data.cards.append(card)
	report()
	return true

func drive()->void:
	var loaded:=await wait_until(func()->bool:return is_instance_valid(game) and game.is_node_ready() and game._title_data_initialized and game._available and not game._progress_modes.busy,60000)
	if not check(loaded,"initialized"):
		finish()
		return
	await wait_s(.45)
	data.profile=game._navigation._history.progress_mode
	data.all_ages=game.all_ages_enabled()
	armed=true
	if not check(data.all_ages and data.profile==("personal" if scenario=="duet" else "cleared"),"profile"):
		finish()
		return
	var ui=game._ui
	var pre:=scenario=="prelude"
	var prefs:={"text_size":40,"line_spacing":22,"text_speed":1.0,"auto_delay":.8,"auto_voice":pre,
		"auto_length":false,"skip_read_only":pre,"skip_speed":.45 if pre else .25,
		"read_tint":true,"show_read":true,"ask_quick":true,"reduce_motion":false}
	if run_mode!="base":prefs["motion_quality"]="off" if run_mode=="off" else "high"
	ui.preferences.apply_settings(prefs)
	ui.values=ui.preferences.settings_snapshot()
	ui._apply_preferences()
	await wait_s(.25)
	match scenario:
		"front":await opening()
		"anchors":await anchors()
		"duet":await duet()
		"prelude":await prelude()
		"branch":await branch()
		"sources":await sources()
		"poses":await poses()
		_:check(false,"bad-case")
	if data.errors.is_empty() and not data.checks.has("home"):check(false,"home-not-reached")
	var extra:=OS.get_environment("STORY_ACTORS_QA")
	if not extra.is_empty() and data.errors.is_empty():
		await _after_story(extra)
		return
	finish()

func _after_story(pin:String)->void:
	# Only the explicit isolated poses trial may load the secondary test.
	var qa:=folder.path_join("actors-qa.json")
	var script_path:=OS.get_executable_path().get_base_dir().path_join("actors_qa.gd")
	if run_mode!="live" or scenario!="poses" or pin.length()!=64 or FileAccess.get_sha256(script_path)!=pin \
			or FileAccess.file_exists(qa) or not game.all_ages_enabled() or game._playing or game._overlay!=null \
			or not game._ui.artwork.is_visible_in_tree() or data.cards.back().tag!="home" \
			or data.cards.back().actor_count or data.cards.back().live_nodes:
		check(false,"extra-guard")
		finish()
		return
	data.ok=true
	report()
	sealed=true
	var prior:=FileAccess.get_sha256(folder.path_join("result.json"))
	var script=load("res://actors_qa.gd")
	if script==null:
		get_tree().quit(17)
		return
	var result:Dictionary=await script.new().execute(self,game)
	var file:=FileAccess.open(qa,FileAccess.WRITE)
	if file==null:
		get_tree().quit(18)
		return
	file.store_string(JSON.stringify({"script":pin,"prior":prior,"test":result,"all_ages":game.all_ages_enabled()},"\t",true,true))
	file.close()
	get_tree().quit(0 if result.get("ok",false) and game.all_ages_enabled() else 19)

func home(use_button:=false)->bool:
	if use_button:
		await press(game._ui.actions._buttons[10])
		if game._confirm.visible:await press(game._confirm.get_ok_button())
	else:
		game._show_title()
	var reached:=await wait_until(func()->bool:return not game._playing and game._title.visible,8000)
	await wait_s(.3)
	if game._overlay==game._navigation:game._close_overlay()
	await wait_s(.45)
	if not check(reached and game._ui.artwork.is_visible_in_tree() and game._overlay==null and not voice_state().get("playing",false),"home"):return false
	return await mark("home")

func opening()->void:
	var ui=game._ui
	var actions=ui.actions
	var pages=ui.reader.pages
	await press(ui.artwork.get_node("Menu/Button1"))
	var cutoff:=Time.get_ticks_msec()+25000
	while not _line() and Time.get_ticks_msec()<cutoff:
		if game._presentation.movie_active():
			await wait_s(.55)
			if game._presentation.movie_active():await click(Vector2(640,421),MOUSE_BUTTON_RIGHT)
		elif game._h12_chapter.visible:await click(Vector2(640,421))
		await wait_s(.25)
	await wait_s(.4)
	if not check(_line() and _location()==["OT","s01_01a.sob","line-13"],"opening"):return
	if not await mark("first"):return
	var initial:String=pages.full()
	await press(actions._buttons[2])
	var started:bool=ui.mode=="自动"
	var changed:=await wait_until(func()->bool:return _line() and pages.full()!=initial,6000)
	if ui.mode=="自动":await press(actions._buttons[2])
	if not check(started and changed and ui.mode=="","automatic"):return
	for i in 14:
		if _line() and pages.more():break
		await click(Vector2(640,425))
		await wait_s(.24)
	await wait_s(.24)
	if not check(_line() and pages.more(),"multipage"):return
	if not await mark("page1"):return
	var reference:=_ref()
	var line:String=pages.full()
	var count:int=game._navigation.history_size()
	var cursor:int=pages.cursor()
	var before:=voice_state()
	await click(Vector2(640,421))
	await wait_s(.21)
	var after:=voice_state()
	var anchor:int=pages.cursor()
	var updated:int=game._navigation.history_size()
	var last:Dictionary=game._navigation._age_log_row(updated-1,false) if updated>0 else {}
	data.page_audio=[before,after]
	if not check(anchor>cursor and _ref()==reference and pages.full()==line and updated-count in [0,1] and last.get("text","")==line \
		and before.get("playing",false) and after.get("playing",false) and before.stream==after.stream and before.start==after.start \
		and after.seconds>=before.seconds,"page-voice"):return
	if not await mark("page2"):return
	await choose_action(6)
	var quick:String=ui.system_hub.latest_quick()
	if not check(not quick.is_empty() and game._read_slot(quick).get("payload",{}).get("bookmark",{}).get("h12_cursor",-1)==anchor,"page-saved"):return
	await click(Vector2(640,425))
	await wait_s(.35)
	await choose_action(7)
	await wait_s(.35)
	if not check(pages.full()==line and pages.cursor()==anchor and _location()==data.cards.back().position,"quick"):return
	if not await mark("page2-return"):return
	var favorite:String=ui._favorite_key()
	if not ui.favorites.has(favorite):await press(actions._buttons[1])
	if not check(ui.favorites.has(favorite),"favorite"):return
	await click(actions._buttons[3].get_global_rect().get_center())
	var fast:bool=ui.mode=="快进"
	var advanced:=await wait_until(func()->bool:return _line() and pages.full()!=line,4000)
	if ui.mode=="快进":await click(actions._buttons[3].get_global_rect().get_center())
	if ui.mode=="快进":ui.stop_fast_reading()
	await wait_s(.33)
	if not check(fast and advanced and ui.mode=="","skip"):return
	if not await home(true):return
	await press(ui.artwork.get_node("Menu/Button5"))
	var gallery=ui.gallery
	if not check(gallery.is_visible_in_tree() and gallery._domain=="cleared" and gallery._all_ages,"gallery"):return
	gallery._tab_click("recall")
	await wait_s(.35)
	var locked_id:="recall:OT:s03_24.sob"
	if not check(gallery._tab=="recall" and gallery._items.is_empty() and not gallery._originals.recall(locked_id).is_empty() \
		and gallery.recall_entry(locked_id).is_empty() \
		and game.age_recall_locked(locked_id) and not game._playing,"age-recall"):return
	var tab:=find_button(gallery,"语音收藏")
	if not check(tab!=null,"voice-tab"):return
	await press(tab)
	var built:=await wait_until(func()->bool:return find_button(gallery,"查看收藏台词")!=null,8000)
	if not check(built and gallery._voice_entries.size()>0,"archive"):return
	await press(find_button(gallery,"查看收藏台词"))
	var log_ui=game._navigation._speech_log
	await wait_until(func()->bool:return not log_ui._scanning,8000)
	check(ui._history_from_gallery and log_ui.visible and log_ui._favorites_only and log_ui.total>0 and not game._playing,"voice-history")

func _live_pre()->bool:
	return _line() and game._prelude_active() and not game._prelude_confirm_inflight

func prelude()->void:
	var ui=game._ui
	var reader=ui.reader
	var pages=reader.pages
	var actions=ui.actions
	var archive=game._navigation._history
	await press(ui.artwork.get_node("Products"))
	var product:Button=game._title._buttons.get("prelude-intake")
	if not check(product!=null and product.is_visible_in_tree() and not product.disabled,"product"):return
	await press(product)
	var ready:=await wait_until(func()->bool:return get_tree().root.find_child("PreludeProductChapter3",true,false)!=null,21000)
	var chapter:Button=get_tree().root.find_child("PreludeProductChapter3",true,false)
	if not check(ready and chapter.is_visible_in_tree() and not chapter.disabled,"chapter"):return
	await press(chapter)
	var first:=await wait_until(_live_pre,23000)
	await wait_s(.36)
	if not check(first and _step()=="pc:388" and archive.prelude_log_size()==0,"first-pre"):return
	if not check(not reader.seen and not reader.can_skip(),"unread"):return
	if not await mark("pre-first"):return
	var channel:AudioStreamPlayer=game._prelude_opening._audio.player("5")
	if not check(is_instance_valid(channel) and channel.stream!=null and reader.prelude_has_voice() and not actions._buttons[0].disabled,"native-slot5"):return
	await wait_s(.38)
	var before:=_channel(channel)
	await press(actions._buttons[0])
	var after:=_channel(channel)
	data.replay=[before,after]
	if not check(after.playing and after.seconds<before.seconds and after.duration==before.duration,"replay"):return
	await press(actions._buttons[2])
	await wait_s(.72)
	if not check(ui.mode=="自动" and _step()=="pc:388" and reader.wait_for_voice(),"auto-voice"):return
	await press(actions._buttons[2])
	for i in 23:
		if _live_pre() and pages.more():break
		var last:=_step()
		await click(Vector2(640,422))
		await wait_until(func()->bool:return _live_pre() and (_step()!=last or pages.more()),1300)
		await wait_s(.08)
		if not _live_pre():break
	if not check(_live_pre() and pages.more() and archive.prelude_log_size()>0,"pre-multi"):return
	var loc:=_location()
	var body:String=pages.full().sha256_text()
	var count:int=archive.prelude_log_size()
	await click(Vector2(640,422))
	await wait_s(.22)
	var anchor:int=pages.cursor()
	if not check(_location()==loc and anchor>0 and archive.prelude_log_size()==count,"pre-page2"):return
	if not await mark("pre-save"):return
	await choose_action(6)
	var quick:String=ui.system_hub.latest_quick()
	if not check(not quick.is_empty(),"prelude-save"):return
	for i in 20:
		if not pages.more():break
		await click(Vector2(640,422))
		await wait_s(.15)
	await click(Vector2(640,422))
	var next_line:=await wait_until(func()->bool:return _live_pre() and _location()!=loc,4500)
	if not check(next_line and archive.prelude_log_size()==count+1,"pre-advance"):return
	var following:=_location()
	await choose_action(7)
	await wait_s(.3)
	if not check(_live_pre() and _location()==loc and pages.cursor()==anchor and pages.full().sha256_text()==body \
		and reader.seen and reader.can_skip() and actions._read.visible,"prelude-load"):return
	if not await mark("pre-back"):return
	await click(actions._buttons[3].get_global_rect().get_center())
	var stopped:=await wait_until(func()->bool:return _live_pre() and _location()!=loc and ui.mode=="",3800)
	if not check(stopped and _location()==following and not reader.seen and not reader.can_skip(),"stop-unread"):return
	if not await mark("pre-unread"):return
	if not await home():return
	check(not is_instance_valid(channel) or not channel.playing,"released-prelude")

# The following navigation paths keep player validation and confirmation intact.
func _to_chapter(target:String)->bool:
	if game.age_chapter_locked(target):return false
	var nav=game._navigation
	if game._playing:game._open_navigation(true)
	else:game._open_title_flow("common")
	await wait_s(.3)
	if not nav.cleared_catalog_available():return false
	nav.set_cleared_catalog_expanded(true)
	var slot:Dictionary=nav._catalog_slot(target)
	if not slot.get("chapter_start_available",false) or slot.get("locked",true) or slot.get("age_locked",false):return false
	nav._choose_slot(slot)
	await wait_s(.15)
	if not nav.has_confirmation():return false
	nav._confirm_jump()
	var until:=Time.get_ticks_msec()+29000
	while Time.get_ticks_msec()<until:
		if game._h12_chapter.visible:game._h12_chapter.release()
		elif _line() and _scene()==target:
			await wait_s(.52)
			return _line() and _scene()==target and not game.age_reference_locked(_ref())
		elif game._state.get("kind") in ["blocked","age_intermission"]:return false
		await wait_s(.08)
	return false

func _advance_to(target:String,want:String,delay:=.55)->bool:
	var until:=Time.get_ticks_msec()+45000
	while Time.get_ticks_msec()<until:
		if game._h12_chapter.visible:game._h12_chapter.release()
		elif game._state.get("kind") in ["blocked","age_intermission"] or game._overlay!=null:return false
		elif game._state.get("kind")=="choice":
			if game._ui.reader.pending_choice():
				game._advance()
			else:
				await wait_s(.42)
				return want=="native-choice-15612" and _scene()==target and _step()==want and game._choice.is_visible_in_tree()
		elif _line():
			if _scene()!=target or game.age_reference_locked(_ref()):return false
			if _step()==want:
				if game._message.visible_characters>=0:game._advance()
				await wait_s(delay)
				return _line() and _scene()==target and _step()==want
			game._advance()
		await get_tree().process_frame
	return false

func _log_jump(target:String,want:String)->bool:
	var nav=game._navigation
	game._open_navigation(false)
	await wait_s(.35)
	for i in nav.history_size():
		var row:String=nav._history.log_row_id(i)
		var fields=JSON.parse_string(row)
		if not fields is Array or not fields.has(target) or not fields.has(want):continue
		nav._choose_line(row)
		await wait_s(.16)
		if not nav.has_confirmation():return false
		nav._confirm_jump()
		var reached:=await wait_until(func()->bool:return _line() and _scene()==target and _step()==want,6500)
		await wait_s(.42)
		return reached and _step()==want and not game.age_reference_locked(_ref())
	return false

func anchors()->void:
	var target:="OT:s01_02a.sob"
	if not check(await _to_chapter(target),"start02a"):return
	if not check(await _advance_to(target,"line-14"),"anchor14"):return
	if not await mark("anchor14"):return
	var old:=_location()
	var line:String=game._ui.reader.pages.full()
	var saved:Dictionary=game.request_quick_storage("save")
	if not check(saved.get("status")=="saved","save14"):return
	if not check(await _advance_to(target,"line-83"),"anchor83"):return
	if not await mark("anchor83"):return
	var loaded:Dictionary=game.request_quick_storage("load")
	await wait_s(.65)
	if not check(loaded.get("status")=="loaded" and _location()==old and game._ui.reader.pages.full()==line,"quick-return"):return
	if not await mark("quick-return"):return
	if not check(await _advance_to(target,"line-95"),"anchor95"):return
	if not await mark("anchor95"):return
	var after:String=game._ui.reader.pages.full()
	if not check(await _log_jump(target,"line-14"),"log-return"):return
	if not check(_location()==old and game._ui.reader.pages.full()==line,"same14"):return
	if not await mark("log-return"):return
	if not check(await _advance_to(target,"line-95"),"return95"):return
	if not check(game._ui.reader.seen and game._ui.reader.pages.full()==after,"reread"):return
	if not await mark("reread"):return
	await home()

func _end_of_voice()->bool:
	var quiet:=await wait_until(func()->bool:return not voice_state().get("playing",false),35000)
	await wait_s(.46)
	var audio:=_module(game.get_node_or_null("MotionBridge/voice"))
	var pose:=_pose()
	data.voice_end={"actors":pose.actors,"voice":voice_state(),"driving":audio}
	if not quiet or audio.get("active",false) or float(audio.get("level",0))>.01:return false
	for actor:Dictionary in pose.actors:
		if float(actor.get("mouth",0))>.01:return false
	return true

func _pause_resume()->bool:
	var before:=voice_state()
	var where:=_location()
	game._open_navigation(false)
	await wait_s(.16)
	if game._overlay!=game._navigation:return false
	var held:=voice_state()
	var motion_a:=_pose()
	var policy:=_module(game.get_node_or_null("MotionBridge"))
	await wait_s(.32)
	var still:=voice_state()
	var motion_b:=_pose()
	game._close_overlay()
	await wait_s(.22)
	var resumed:=voice_state()
	data.pause={"audio":[before,held,still,resumed],"policy":policy,"signals":[motion_a.signals,motion_b.signals]}
	return _line() and _location()==where and before.get("playing",false) and held.get("paused",false) \
		and still.get("paused",false) and not resumed.get("paused",true) and before.stream==held.stream \
		and before.stream==still.stream and before.stream==resumed.stream and before.start==resumed.start \
		and absf(held.seconds-still.seconds)<.06 and motion_a.signals==motion_b.signals \
		and (run_mode!="live" or policy.get("paused",false))

func duet()->void:
	var target:="OT:s01_02a.sob"
	var restored:bool=game._restore_slot("quick-02",game._read_slot("quick-02"))
	await wait_s(.65)
	if not check(restored and _scene()==target and _step()=="line-1181","legacy"):return
	if not check(await _log_jump(target,"line-889"),"log889"):return
	if not await mark("solo889",true):return
	var first:Dictionary=data.cards.back()
	if not check(first.voice.get("playing",false) and first.audio_keys.get("voice","")=="res://media/29/294a204f5266d77f8b2a6a35c6f12977c57eb708458dc8142e323bef939f9433.ogg","spoken889"):return
	if not check(await _advance_to(target,"line-895"),"solo895"):return
	if not await mark("solo895",true):return
	if not check(await _advance_to(target,"line-938"),"two938"):return
	if not await mark("two938",true):return
	var slot:String=game.Storage.slot_key(1)
	var saved:Dictionary=game._write_slot(slot,game._bookmark())
	if not check(saved.get("status")=="saved","manual-save"):return
	if not check(await _advance_to(target,"line-942",.33),"change942"):return
	if not await mark("change942",true):return
	var spoken:Dictionary=data.cards.back()
	if not check(spoken.voice.get("playing",false) and spoken.audio_keys.get("voice","")=="res://media/75/7515be082d9b32dab99929821cd0f4d71fdcf41ec605d24a854b7dfff255d353.ogg","spoken942"):return
	restored=game._restore_slot(slot,game._read_slot(slot))
	await wait_s(.7)
	if not check(restored and _line() and _scene()==target and _step()=="line-938","restored938"):return
	if not await mark("restored938",true):return
	if not check(await _advance_to(target,"line-942",.33),"again942"):return
	if not await mark("again942",true):return
	var again:Dictionary=data.cards.back()
	if not check(again.voice.get("playing",false) and again.audio_keys.get("voice")==spoken.audio_keys.get("voice"),"same-voice942"):return
	if not check(await _pause_resume(),"pause-resume"):return
	if not check(await _end_of_voice(),"silence"):return
	await home()

func _menu()->bool:
	if game._state.get("kind")!="choice" or not game._choice.is_visible_in_tree() or game._choice_rows.get_child_count()!=2:return false
	for i in 2:
		var row:Button=game._choice_rows.get_child(i)
		if row.get_meta("option_id","")!="row-"+str(i) or not row.is_visible_in_tree() or row.disabled:return false
	return true

func _pick(row:int,target:String)->bool:
	if not _menu():return false
	await press(game._choice_rows.get_child(row))
	var arrived:=await wait_until(func()->bool:return _line() and _scene()==target,9000)
	await wait_s(.35)
	return arrived and _step()=="line-14" and not game.age_reference_locked(_ref())

func branch()->void:
	var target:="OT:s01_02c.sob"
	if not check(await _to_chapter(target),"start02c"):return
	if not check(await _advance_to(target,"native-choice-15612"),"at-choice"):return
	if not check(_menu(),"menu"):return
	if not await mark("choice"):return
	var first:=_location()
	if not check(await _pick(0,"OT:s01_02d1.sob"),"branch0"):return
	if not await mark("row0"):return
	var back:Button=game._ui.actions._choice_jumps[0]
	if not check(back.is_visible_in_tree() and not back.disabled and game._navigation.reached_choices.can_jump(-1),"previous-enabled"):return
	await press(back)
	var returned:=await wait_until(func()->bool:return game._state.get("kind")=="choice" and _location()==first,5500)
	if returned and game._ui.reader.pending_choice():game._advance()
	await wait_s(.35)
	if not check(returned and _menu() and _location()==first,"back-key"):return
	if not await mark("choice-back"):return
	if not check(await _pick(1,"OT:s01_02d2.sob"),"branch1"):return
	if not await mark("row1"):return
	await home()

func sources()->void:
	var points:={"OTV":"M01_01","OTR":"s03c_06a.tob","OTA":"11_1a","NP":"np-v101-bgi1539:data01100.arc:a01_a0"}
	for source:String in points:
		var target:String=source+":"+str(points[source])
		var moved:=await _to_chapter(target)
		if not check(moved and _line() and _scene()==target and not game._ui.reader.pages.full().is_empty(),source):return
		if not await mark(source):return
	await home()

func poses()->void:
	var points:={"kur":["OT:s01_04c.sob","line-239","kur01d"],"asu":["OT:s01_04d.sob","line-42","asu02"]}
	for tag:String in points:
		var pair:Array=points[tag]
		if not check(await _to_chapter(pair[0]),"start-"+tag):return
		if not check(await _advance_to(pair[0],pair[1]),tag):return
		if not await mark(tag,true):return
		var layers:Array=data.cards.back().layers
		if not check(layers.any(func(item:Dictionary)->bool:return str(item.key).to_lower()=="ot:chr.lpk/"+pair[2]+".elg"),"original-"+tag):return
		if tag=="kur":
			if not check(await _advance_to(pair[0],"line-279",.31),"kur279"):return
			if not await mark("kur279",true):return
			var actual:Array=data.cards.back().layers
			if not check(actual.any(func(item:Dictionary)->bool:return str(item.key).to_lower()=="ot:chr.lpk/kur01c.elg"),"native-kur01c"):return
	await home()
