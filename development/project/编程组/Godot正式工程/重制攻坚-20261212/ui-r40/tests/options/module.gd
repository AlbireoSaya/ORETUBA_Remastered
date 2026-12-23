extends SceneTree
var delta: String
var scripts : Array[String] = []
func pack(dir: String,p: PCKPacker) -> void:
	for sub in DirAccess.get_directories_at(dir):
		pack(dir.path_join(sub),p)
	for f in DirAccess.get_files_at(dir):
		var path := dir.path_join(f)
		var k := path.trim_prefix(delta+"/")
		if k.begins_with("system/") or k.begins_with("r40/") or k.begins_with("formal/ui/h12") or k in ["dialogue/h12_pages.gd","dialogue/dialogue_controls.gd","formal/player_storage.gd","formal/ui/audio_sheet.gd","formal/ui/preferences.gd","formal/ui/interface_audio.gd","formal/ui/storage.gd","formal/chapter01_visual.gd","formal/np_r10_presentation.gd","formal/ota_original_stage.gd","formal/otr_aya_camera_jobs.gd","formal/r24_stage.gd","formal/presentation_movie.gd"]:
			p.add_file("res://"+k,path)
			if k.ends_with(".gd"): scripts.append("res://"+k)
func _initialize() -> void:
	if DisplayServer.get_name()!="headless" or not "r40native/options/" in OS.get_user_data_dir().replace("\\","/"):
		quit(6)
		return
	var args:=OS.get_cmdline_user_args()
	delta=args[1].replace("\\","/")
	var file:=ProjectSettings.globalize_path("res://delta.pck")
	var p:=PCKPacker.new()
	p.pck_start(file)
	pack(delta,p)
	p.flush()
	if not ProjectSettings.load_resource_pack(args[0]) or not ProjectSettings.load_resource_pack(file):
		quit(1)
		return
	scripts.reverse()
	for path in scripts:
		var src=load(path)
		if src==null or not src.can_instantiate():
			print("FAILED ",path)
			quit(2)
			return
	print("Compiled ",scripts.size()," scripts")
	run.call_deferred()
class TestStage extends Control:
	var _layers := Control.new()
	var _background := TextureRect.new()
	var aya_camera_shift := Vector2.ZERO
	func _init() -> void:
		size=Vector2(800,600)
		add_child(_background)
		add_child(_layers)
	func _scaled_rect(source: Rect2,_canvas: Vector2) -> Rect2:
		return source
	func layout() -> void:
		pass

var tests := {}
func check(label: String,ok: bool) -> void:
	tests[label]=ok
	if not ok: print("FAILED: ",label)

func output_test() -> void:
	var v = load("res://system/visual_options.gd")
	var s = TestStage.new()
	root.add_child(s)
	var ot = load("res://formal/chapter01_visual.gd").new(s)
	ot._quake_state={"progress":0.0}
	ot._place_shake(.133,Vector2(30,50),false)
	check("ot_on",not s._layers.position.is_zero_approx())
	v.shake=false
	ot._place_shake(.257,Vector2(30,50),false)
	check("ot_off_clock",s._layers.position.is_zero_approx() and is_equal_approx(ot._quake_state.progress,.257))
	var r = load("res://formal/r24_stage.gd").new()
	r._stage=s
	v.shake=true
	r._set_quake(Vector2(9,10))
	check("r24_on",s._background.position.is_equal_approx(Vector2(9,10)))
	v.shake=false
	r._set_quake(Vector2(32,8))
	check("r24_off",s._background.position.is_zero_approx() and s._layers.position.is_zero_approx())
	var camera = load("res://formal/otr_aya_camera_jobs.gd").new(s)
	camera.screen_quake={"started":0,"pc":125,"recipe":{"kind":"screen_quake","lifecycle":"start","duration_ms":570,"amplitude":Vector2i(24,12)}}
	v.shake=true
	camera._update_quakes(19,s)
	check("otr_on",not s.aya_camera_shift.is_zero_approx())
	v.shake=false
	camera._update_quakes(38,s)
	check("otr_off",s.aya_camera_shift.is_zero_approx() and not camera.screen_quake.is_empty())
	camera._update_quakes(590,s)
	check("otr_finished",camera.screen_quake.is_empty())
	var ota=load("res://formal/ota_original_stage.gd").new(s)
	ota._mix=ShaderMaterial.new()
	var shader:=Shader.new()
	shader.code="shader_type canvas_item;uniform int quake_history;uniform bool quake_black_border;"
	ota._mix.shader=shader
	ota._quake=load("res://formal/ota_stage_screen_quake.gd").new(98,12,1000)
	ota._quake.tick(16.0)
	v.shake=true
	ota._present_quake()
	check("ota_on",int(ota._mix.get_shader_parameter("quake_history"))>0)
	v.shake=false
	ota._present_quake()
	check("ota_off",int(ota._mix.get_shader_parameter("quake_history"))==0 and not ota._quake.history().is_empty())
	var np=load("res://formal/np_r10_presentation.gd").new()
	np._layers=s._layers
	np._background_image=s._background
	np._quake_state={"amplitude":[16,17],"elapsed_ms":0.0,"duration_ms":500.0}
	v.shake=true
	np._process(.013)
	check("np_on",not s._layers.position.is_zero_approx())
	v.shake=false
	np._process(.017)
	check("np_off_clock",s._layers.position.is_zero_approx() and is_equal_approx(np._quake_state.elapsed_ms,30.0))
	np._process(.55)
	check("np_done",np._quake_state.is_empty())
	v.shake=true
	np.free()
	s.queue_free()
	var movie=load("res://formal/presentation_movie.gd").new()
	movie.size=Vector2(1280,960)
	v.fill_video=false
	check("movie_fit",movie._video_bounds(Vector2(1920,1080))==Rect2(0,120,1280,720))
	v.fill_video=true
	check("movie_fill",movie._video_bounds(Vector2(1920,1080))==Rect2(0,0,1280,960))
	v.fill_video=false
	movie.free()

func owner_test() -> void:
	var Store=load("res://formal/player_storage.gd")
	var mode: String=Store.active_mode()
	var key: String=Store.slot_key(114)
	var one: Dictionary=Store.slot_expectation(key,Store.metadata(key,mode,false),mode)
	var two: Dictionary=Store.slot_expectation(key,Store.metadata(key,mode,false),mode)
	check("race_vacant",one.vacant and two.vacant and Store.write(key,{"marker":1},{},mode,one))
	check("race_stale_create",not Store.write(key,{"marker":2},{},mode,two) and Store.read(key,mode).marker==1)
	one = Store.slot_expectation(key,Store.metadata(key,mode,false),mode)
	two = Store.slot_expectation(key,Store.metadata(key,mode,false),mode)
	check("race_update",not one.vacant and one==two and Store.write(key,{"marker":3},{},mode,one))
	var disk: Array[String]=[Store._path(key,"a",Store.save_root()),Store._path(key,"b",Store.save_root()),Store.save_root().path_join(key+".marks.cfg")]
	check("race_mark",Store.annotate(key,"starred",true,Store.metadata(key).sequence,mode))
	var before:=disk.map(func(path):return FileAccess.get_sha256(path))
	check("race_stale_overwrite",not Store.write(key,{"marker":4},{},mode,two) and Store.read(key,mode).marker==3)
	check("race_unchanged",not before.has("") and before==disk.map(func(path):return FileAccess.get_sha256(path)))
	var fresh: Dictionary=Store.slot_expectation(key,Store.metadata(key,mode,false),mode)
	check("race_other_key",not Store.write(Store.slot_key(113),{"marker":4},{},mode,fresh))
	check("race_delete",Store.annotate(key,"remove",true,fresh.sequence,mode) and not Store.write(key,{"marker":5},{},mode,fresh))
	var empty: Dictionary=Store.slot_expectation(key,Store.metadata(key,mode,false),mode)
	check("race_recreate",empty.vacant and Store.write(key,{"marker":6},{},mode,empty) and Store.metadata(key).sequence>fresh.sequence)
	var forged: Dictionary=Store.slot_expectation(key,Store.metadata(key,mode,false),mode)
	forged.hash = fresh.hash
	check("race_same_seq_other_hash",not Store.write(key,{"marker":7},{},mode,forged) and Store.read(key,mode).marker==6)

class SkipHost extends Control:
	var _force_skip_keys := {}
	var _np_fast_input := {}
	var _chapter_modifier_keys := {}
	var _reference := {}
	var _state := {"kind":"line"}
	var _overlay
	var _playing := true
	var _story_ui_hidden := false
	var _confirm := {"visible":false}
	var _completion := {"visible":false}
	var _progress_modes := {"busy":false}
	var _opening_handoff := {}
	var _chapter_skip_menu := {}
	var _slots = "slots"
	var _storage_busy := false
	var pending_quick_load
	var reader
	func pending_choice() -> bool: return true
	var values := {"bindings":{"keyboard":[-1,-1,-1,KEY_K],"gamepad":[-1,-1,-1,JOY_BUTTON_RIGHT_SHOULDER]}}
	func _cinema_owns_input() -> bool: return false
	func _observe_reference_input(key: InputEventKey) -> void:
		if key.pressed: _reference[key.device]=true
		else: _reference.erase(key.device)
	func _input(key: InputEvent) -> void:
		if not key is InputEventKey or key.keycode!=KEY_CTRL: return
		_observe_reference_input(key)
		var side := Vector2i(key.device,key.location)
		if key.pressed:
			_force_skip_keys[side]=true
			_np_fast_input[side]=true
			_chapter_modifier_keys["%d:%d"%[key.device,key.location]]=true
		else:
			_force_skip_keys.erase(side)

func release_test() -> void:
	var stand:=SkipHost.new()
	stand.reader=stand
	root.add_child(stand)
	var h=load("res://system/hub.gd").new()
	h.host=stand
	h.ui=stand
	stand.add_child(h)
	var key:=InputEventKey.new()
	key.keycode = KEY_K
	key.pressed = true
	var pad:=InputEventJoypadButton.new()
	pad.button_index = JOY_BUTTON_RIGHT_SHOULDER
	pad.pressed = true
	stand._state.kind="choice"
	stand.values.bindings.keyboard=[KEY_K]
	stand.values.bindings.gamepad=[JOY_BUTTON_RIGHT_SHOULDER]
	check("choice_down",not h.consume(key) and not h.consume(pad))
	key.pressed=false
	pad.pressed=false
	check("choice_up",not h.consume(key) and not h.consume(pad))
	stand._state.kind="line"
	stand.values.bindings.keyboard=[-1,-1,-1,KEY_K]
	stand.values.bindings.gamepad=[-1,-1,-1,JOY_BUTTON_RIGHT_SHOULDER]
	key.pressed=true
	pad.pressed=true
	check("k_down",h.consume(key) and stand._force_skip_keys.size()==1)
	check("rb_down",h.consume(pad) and stand._force_skip_keys.size()==2)
	stand._state.kind="action"
	key.pressed=false
	check("k_up_in_action",h.consume(key) and stand._force_skip_keys.size()==1 and stand._reference.size()==1)
	pad.pressed=false
	check("rb_up_in_action",h.consume(pad) and stand._force_skip_keys.is_empty() and stand._reference.is_empty() and stand._np_fast_input.is_empty() and stand._chapter_modifier_keys.is_empty())
	stand._state.kind="line"
	key.pressed=true
	h.consume(key)
	stand.process_mode=Node.PROCESS_MODE_DISABLED
	check("paused_release",h._skip_holds.is_empty() and stand._force_skip_keys.is_empty() and stand._reference.is_empty())
	stand.queue_free()

class PreferenceHost extends Control:
	var _overlay
	var _confirm := {"visible":false}
	var feedback := Label.new()
	var _reference_effect_skip_toggle := CheckButton.new()
	var _continue_voice_setting := CheckButton.new()
	var _windowed_size := Vector2i(1280,960)
	var _settings
	var host
	var motion
	var receipt: String
	var values := {}
	var domain: String="user://isolated/settings.cfg"
	func settings_path() -> String: return domain
	func _show_feedback(message: String,_sticky: bool,_detail: Array) -> void: receipt=message
	func _format_size(_size: Vector2i) -> String: return "1280 × 960"
	func _is_fullscreen() -> bool: return false
	func _select_size(_value: int) -> void: pass

func preference_test(prefs) -> void:
	var stand:=PreferenceHost.new()
	stand._settings=stand
	stand._overlay=stand
	stand.add_child(stand.feedback)
	stand.host=stand
	stand.add_child(stand._reference_effect_skip_toggle)
	stand.add_child(stand._continue_voice_setting)
	root.add_child(stand)
	var h=load("res://system/hub.gd").new()
	h.host=stand
	h.ui=stand
	stand.add_child(h)
	var path:=stand.settings_path()
	var cfg:=ConfigFile.new()
	check("retry_voice",not h.write_settings({"reading":{"continue_voice":false}}))
	check("retry_effect",not h.write_settings({"ot_reference_effects":{"H9_0_0":1},"ot_source_se":{"app_EB8":1}}))
	check("retry_retained",h._retry_values.size()==3 and h._retry_prompt)
	check("recover_folder",DirAccess.make_dir_recursive_absolute(path.get_base_dir())==OK)
	h._retry_settings(path)
	check("retry_receipt",h._retry_values.is_empty() and stand.receipt=="设置已保存")
	check("retry_keys",cfg.load(path)==OK and cfg.get_value("reading","continue_voice",true)==false and cfg.get_value("ot_reference_effects","H9_0_0",0)==1 and cfg.get_value("ot_source_se","app_EB8",0)==1)
	check("no_master",not cfg.has_section_key("audio","master_volume"))
	h._ensure_master_key(100.)
	check("persist_100",cfg.load(path)==OK and cfg.get_value("audio","master_volume",0)==100 and cfg.has_section_key("reading","continue_voice"))
	h.write_setting("text_size",34)
	check("write_key",cfg.load(path)==OK and cfg.get_value("formal_ui","text_size",0)==34)
	cfg.clear()
	check("erase_key",h.write_settings({"formal_ui":{"text_size":null}}) and cfg.load(path)==OK and not cfg.has_section_key("formal_ui","text_size"))
	stand.domain="user://different/new.cfg"
	check("stale_retry_queued",not h.write_settings({"reading":{"continue_voice":true}}))
	stand.domain=path
	h.write_setting("text_size",31)
	check("stale_retry_ignored",cfg.load(path)==OK and cfg.get_value("reading","continue_voice",true)==false)
	# On Windows the open destination denies replacement after staging.
	var original:=FileAccess.get_sha256(path)
	var held:=FileAccess.open(path,FileAccess.READ)
	var denied: bool=not h.write_settings({"reading":{"continue_voice":true},"ot_reference_effects":{"H9_0_0":0}})
	held.close()
	check("locked_target",denied and not original.is_empty() and FileAccess.get_sha256(path)==original)
	h._offer_retry(path)
	var prompt=stand.get_node_or_null("SystemSheet")
	check("retry_sheet",prompt!=null and prompt.is_visible_in_tree() and prompt.accept.text=="重新保存")
	if prompt: prompt.resolve()
	cfg.clear()
	check("retry_after_lock",h._retry_values.is_empty() and cfg.load(path)==OK and cfg.get_value("reading","continue_voice",false)==true and cfg.get_value("ot_reference_effects","H9_0_0",1)==0 and cfg.get_value("formal_ui","text_size",0)==31)
	h.write_settings({"audio":{"master_volume":0}})
	h.write_settings({"reading":{"continue_voice":false}})
	cfg.clear()
	check("old_mute",cfg.load(path)==OK and load("res://window_settings.gd").read_master_volume(cfg)==0)
	prefs.hub=stand
	prefs._activate(2)
	stand._reference_effect_skip_toggle.button_pressed=true
	prefs._ask_reset(false)
	prefs.get_node("SystemSheet").dismiss()
	check("effect_cancel_reset",stand._reference_effect_skip_toggle.button_pressed)
	prefs._reset(false)
	check("effect_page_reset",not stand._reference_effect_skip_toggle.button_pressed)
	stand._reference_effect_skip_toggle.button_pressed=true
	prefs._activate(6)
	prefs._reset(true)
	check("effect_full_reset",not stand._reference_effect_skip_toggle.button_pressed and stand._continue_voice_setting.button_pressed)
	prefs.hub=null
	stand.queue_free()

func volume_domain_test() -> void:
	var Store=load("res://formal/player_storage.gd")
	var Domain=load("res://formal/progress_domain.gd")
	var Adapter=load("res://window_settings.gd")
	var stand:=PreferenceHost.new()
	stand._settings=stand
	stand._overlay=stand
	stand.add_child(stand.feedback)
	stand.add_child(stand._continue_voice_setting)
	stand.add_child(stand._reference_effect_skip_toggle)
	root.add_child(stand)
	var h=load("res://system/hub.gd").new()
	h.host=stand
	h.ui=stand
	stand.add_child(h)
	var cfg:=ConfigFile.new()
	var origin: String=Store.active_mode()
	var target: String="cleared" if origin=="personal" else "personal"
	var old: String=Domain.settings_path()
	stand.domain=old
	check("domain_mute_setup",h.write_settings({"audio":{"master_volume":0},"display":{"windowed_size":Vector2i(1024,768)}}))
	var adapter=Adapter.new()
	adapter.use_progress_domain=true
	var panel:=Panel.new()
	panel.name="Card"
	adapter.add_child(panel)
	var controls:Dictionary={"WindowMode":OptionButton.new(),"WindowSize":OptionButton.new(),"Close":Button.new(),"MasterVolume":HSlider.new(),"VolumePercent":Label.new()}
	for k in controls:
		controls[k].name=k
		panel.add_child(controls[k])
	root.add_child(adapter)
	controls.MasterVolume.value_changed.connect(h._ensure_master_key)
	var muted:=FileAccess.get_sha256(old)
	check("domain_explicit_mute",controls.MasterVolume.value==0 and not muted.is_empty())
	var ticket: Dictionary=Store.prepare_mode_switch(target)
	check("audio_switch",not ticket.is_empty() and Store.commit_mode_switch(ticket))
	var fresh: String=Domain.settings_path()
	stand.domain=fresh
	check("audio_empty_domain",fresh!=old and not FileAccess.file_exists(fresh))
	h.prepare_domain_audio()
	adapter.reload_progress_domain()
	check("audio_new_domain",cfg.load(fresh)==OK and Adapter.read_master_volume(cfg)==80 and controls.MasterVolume.value==80 and FileAccess.get_sha256(old)==muted)
	check("audio_geometry",adapter._windowed_size==Vector2i(1024,768))
	controls.MasterVolume.value=100
	var explicit:=FileAccess.get_sha256(fresh)
	h.prepare_domain_audio()
	cfg.clear()
	check("domain_explicit_100",cfg.load(fresh)==OK and Adapter.read_master_volume(cfg)==100 and FileAccess.get_sha256(fresh)==explicit)
	ticket=Store.prepare_mode_switch(origin)
	check("audio_switch_back",not ticket.is_empty() and Store.commit_mode_switch(ticket))
	stand.domain=Domain.settings_path()
	h.prepare_domain_audio()
	adapter.reload_progress_domain()
	check("domain_kept_mute",controls.MasterVolume.value==0 and FileAccess.get_sha256(old)==muted and FileAccess.get_sha256(fresh)==explicit)
	adapter.queue_free()
	stand.domain="user://isolated/retry.cfg"
	h.write_setting("text_size",38)
	var before:=FileAccess.get_sha256(stand.domain)
	var pin:=FileAccess.open(stand.domain,FileAccess.READ)
	h.prepare_domain_audio()
	pin.close()
	check("audio_retry_queued",h._retry_default_volume and FileAccess.get_sha256(stand.domain)==before)
	var persist=load("res://system/persist.gd")
	check("alternate_volume",persist.set_option(stand.domain,"audio","master_volume",0))
	var recovered:=FileAccess.get_sha256(stand.domain)
	h._retry_settings(stand.domain)
	check("audio_retry_preserved",not h._retry_default_volume and FileAccess.get_sha256(stand.domain)==recovered and recovered!=before)
	stand.queue_free()

func storage_test(storage) -> void:
	var Store=load("res://formal/player_storage.gd")
	var mode: String=Store.active_mode()
	var key: String=Store.slot_key(120)
	check("write_first",Store.write(key,{"marker":1},{"line":"first"},mode))
	var item: Dictionary=Store.metadata(key)
	if item.is_empty(): return
	var rev: int=item.sequence
	var memo: String="注释".repeat(25)
	check("memo",Store.annotate(key,"memo",memo,rev,mode))
	check("star",Store.annotate(key,"starred",true,rev,mode))
	check("lock",Store.annotate(key,"protected",true,rev,mode))
	check("lock_blocks_write",not Store.write(key,{"marker":2},{},mode))
	check("lock_blocks_delete",not Store.annotate(key,"remove",true,rev,mode))
	check("unlock",Store.annotate(key,"protected",false,rev,mode))
	check("overwrite",Store.write(key,{"marker":3},{"line":"next"},mode))
	item=Store.metadata(key)
	check("marks_after_rewrite",item.memo==memo.left(48) and item.starred and Store.read(key).get("marker")==3)
	check("guard_old_revision",not Store.annotate(key,"remove",true,rev,mode))
	check("guard_other_domain",not Store.annotate(key,"starred",false,item.sequence,"personal" if mode=="cleared" else "cleared"))
	check("auto",Store.write("auto-06",{"marker":4},{},mode))
	check("auto_readonly",not Store.annotate("auto-06","remove",true,Store.metadata("auto-06").sequence,mode))
	check("quick_12",Store.write("quick-12",{"marker":5},{"saved_msec":50},mode))
	storage.open_storage("load",[])
	storage._switch_bank(1)
	storage._change_page(1)
	storage._choose_row(5)
	check("quick_range",storage._selected==11 and storage.key_at(11)=="quick-12" and Store.read(storage.key_at(11)).get("marker")==5)
	storage._switch_bank(0)
	storage._change_page(19)
	storage._choose_row(5)
	check("numbered_120",storage.key_at(storage._selected)==key)
	storage.close()
	check("remove",Store.annotate(key,"remove",true,item.sequence,mode) and not Store.has_revision(key))
	check("removed_marker",not Store.annotate(key,"memo","",item.sequence,mode))

func recovery_test() -> void:
	var Store=load("res://formal/player_storage.gd")
	var key: String=Store.slot_key(118)
	var mode: String=Store.active_mode()
	var other := "cleared" if mode=="personal" else "personal"
	var domain: String=ProjectSettings.globalize_path(Store.save_root()).replace("\\","/")
	var home:=OS.get_user_data_dir().replace("\\","/")
	if not domain.begins_with(home+"/") or not home.contains("/r40native/options/") or Store.has_revision(key):
		check("disposable_only",false)
		return
	check("recovery_write",Store.write(key,{"marker":1},{"line":"first"},mode) and Store.write(key,{"marker":2},{"line":"second"},mode))
	var item: Dictionary=Store.metadata(key)
	if item.is_empty() or item.sequence!=2: return
	var path: String=ProjectSettings.globalize_path(item.path).replace("\\","/")
	if not path.begins_with(domain+"/"):
		check("disposable_slot",false)
		return
	var file := FileAccess.open(path,FileAccess.READ_WRITE)
	file.seek_end(-1)
	var byte := file.get_8()
	file.seek_end(-1)
	file.store_8(byte^1)
	file.close()
	check("fallback",Store.read(key).get("marker")==1 and Store.metadata(key).get("backup_recovered")==true)
	check("invalid_new_save",not Store.write(key,{}, {},mode) and Store.read(key).get("marker")==1)
	var ticket: Dictionary=Store.prepare_mode_switch(other)
	check("other_domain",not ticket.is_empty() and Store.commit_mode_switch(ticket))
	if Store.active_mode()!=other: return
	check("domain_isolation",not Store.has_revision(key) and Store.metadata(key).is_empty())
	check("stale_writer",not Store.write(key,{"marker":4},{},mode))
	check("independent_slot",Store.write(key,{"marker":5},{},other))
	ticket=Store.prepare_mode_switch(mode)
	check("restore_domain",not ticket.is_empty() and Store.commit_mode_switch(ticket))
	check("domain_read_back",Store.read(key).get("marker")==1 and Store.read(key,other).get("marker")==5)

func run() -> void:
	var hub = load("res://system/hub.gd")
	check("thumbnail_16x9",hub.thumbnail_region(Vector2i(1920,1080),true)==Rect2i(240,0,1440,1080))
	check("thumbnail_4x3",hub.thumbnail_region(Vector2i(1440,1080),true)==Rect2i(0,0,1440,1080))
	check("thumbnail_tall",hub.thumbnail_region(Vector2i(800,900),true)==Rect2i(0,150,800,600))
	check("thumbnail_no_frame",hub.thumbnail_region(Vector2i(1920,1080),false)==Rect2i(0,0,1920,1080))
	var prefs = load("res://formal/ui/preferences.tscn").instantiate()
	root.add_child(prefs)
	prefs.open_settings()
	check("fresh_80",is_equal_approx(prefs._values.master_volume,.8) and is_equal_approx(prefs._values.ui_volume,.8))
	for i in 10:
		prefs._activate(i)
		check("tab_"+str(i),prefs._pages[i].is_visible_in_tree())
		await process_frame
		for row in prefs._pages[i].find_children("*","Control",true,false):
			if row.get_parent() is Panel and row.size.x>445 and row.get_child_count()>=2:
				var prior: Control
				for child in row.get_children():
					if child is Button or child is Label or child is HSlider:
						if child.position.x+child.size.x>row.size.x+1:
							print("overflow ",i," ",row.name," ",child.name," ",child.get_rect())
						if prior and prior.get_rect().intersection(child.get_rect()).get_area()>1:
							print("overlap ",i," ",row.name," ",prior.name," ",prior.get_rect()," ",child.name," ",child.get_rect())
						prior=child
	prefs.apply_settings({"dialogue_notes":false,"master_volume":.35,"text_size":90})
	check("legacy",prefs._values.note_mode=="关闭" and prefs._values.text_size==40 and is_equal_approx(prefs._values.master_volume,.35))
	prefs._change("note_mode","仅图标")
	check("switch_sync",prefs._values.dialogue_notes)
	prefs._apply_range("dialogue_transparency",59.0)
	check("opacity",is_equal_approx(prefs._values.dialogue_transparency,.41))
	prefs._search_for("气泡")
	check("search",prefs._found.visible and prefs._found.get_child_count()>1)
	prefs._end_search()
	var fx=load("res://formal/ui/interface_audio.gd")
	for key in fx.TONES:
		var sample=fx.sample(key)
		check("sample_"+key,sample!=null and sample.mix_rate==32000 and sample.data.size()>1000 and sample==fx.sample(key))
	for row in prefs.CHARACTERS:
		var character: String = row[1]
		var key: String = prefs._character_key("volume",character)
		prefs._audition_for(key,character)
		if row[0]=="bird":
			check("other_chime",prefs._audition.playing and prefs._audition.stream==fx.sample("ok"))
		else:
			check("actor_"+row[0],prefs._audition.playing and prefs._audition.stream==load("res://system/assets/samples/"+row[0]+".wav"))
		prefs._toggle(prefs._character_key("muted",character))
		check("muted_"+row[0],not prefs._audition.playing)
	preference_test(prefs)
	prefs.close()
	var storage=load("res://formal/ui/storage.tscn").instantiate()
	root.add_child(storage)
	storage_test(storage)
	owner_test()
	release_test()
	output_test()
	recovery_test()
	volume_domain_test()
	storage.queue_free()
	prefs.queue_free()
	await process_frame
	print(JSON.stringify(tests))
	print("RESULT ",tests.size()," checked, passed ",tests.values().count(true))
	quit(0 if tests.size()>=138 and not false in tests.values() else 4)
