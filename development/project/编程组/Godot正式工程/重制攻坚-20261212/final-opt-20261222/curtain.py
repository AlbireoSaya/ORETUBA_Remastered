"""Last-mile UI, first launch film, story endings and optional line playback."""
from paths import *
from overlay import read,edit,block,add
ROOT_WORK=HERE.parents[3]
FILM=ROOT_WORK/'编程组/视频超分_1080p60_H264_交付/02_OP_16比9_1280x720/np_makerlogo.mp4'
CLIP='Navel.mp4'
CLIP_SHA='07dcd548dbe0931ae06e3a028ebbf6901b7ea2f913f7b3a2e0be9ddd4353aa89'
CUE_SHA='485f1aaa1b4b979f235bc873b0f80a95556dc1f951fbc9d65206bc666d53d2d9'
CUE=ROOT_WORK/'资源组/游戏资源库/原始媒体/blobs/48'/(CUE_SHA+'.ogg')
def maker_assets():
    assert digest(FILM)==CLIP_SHA and digest(CUE)==CUE_SHA
    assert CLIP_SHA in read('maker.gdpart')
    return {'fast/maker.bin':CUE.read_bytes()}

def intro_input(t):
    start='func _input(event: InputEvent) -> void:\n'
    return edit(t,start,start+'''	if get_window().has_meta(&"wingless_maker"):
		if get_window().get_meta(&"wingless_maker").take(event):return
''')

def title(t):
    t=edit(t,'\t# A detached instance can be built', '''	if get_window().has_meta(&"wingless_maker") and get_window().get_meta(&"wingless_maker").hold_install():return
	# A detached instance can be built''')
    return edit(intro_input(t),'\t_title.product_selected.connect(_select_product)',
        '''	_title.product_selected.connect(_select_product)
	preload("res://fast/maker.gd").mount(self,settings)''')

def film(t):
    t=add(t,'const Edge=preload("res://fast/last_frame.gd")\n')
    t=edit(t,'_story_ending=story and external!=null and key in Library.PEOPLE',
        '''_story_ending=key in Library.PEOPLE
	if story and external==null:return {"ok":false,"status":"missing_story_owner"}
	if _story_ending:_edge=Edge.acquire(self,key)''')
    t=edit(t,'_automatic=not _own_player and options.get','_automatic=not _story_ending and not _own_player and options.get')
    t=edit(t,'\t\t_retire_controls()\n\t\tif reply.get("state")',
        '''		_retire_controls()
		if _story_ending:_end_release(reply)
		if reply.get("state")''')
    # A bad file is not a user skip. Allow a retry, but never put a
    # transport or a second skip mechanism over a playable ending.
    t=edit(t,'\t\tD.title(_bar,"文件不匹配" if reply.get("status")=="wrong_movie" else "请重试，或跳过这段影片。",Rect2(100,433,1080,48),23,Color("#d1dfeb"),"sans")',
        '''		var issue:="文件不匹配" if reply.get("status")=="wrong_movie" else "请重试，或跳过这段影片。"
		if _story_ending:
			issue=("片尾文件不匹配。" if reply.get("status")=="wrong_movie" else "")+"请重试，或单击鼠标右键继续。"
		D.title(_bar,issue,Rect2(100,433,1080,48),23,Color("#d1dfeb"),"sans")''')
    t=edit(t,'if _own_player:D.action(_bar,"返回"','if _own_player and not _story_ending:D.action(_bar,"返回"')
    t=edit(t,'if with_photo or not _own_player:D.action(_bar,"跳过片尾"','if not _story_ending and (with_photo or not _own_player):D.action(_bar,"跳过片尾"')
    t=edit(t,'\t\t_retire_controls()\n\t\tif not again:', '''		_retire_controls()
		if again and _story_ending:
			_density=0.
			_fade_request=-1
			_edge=Edge.acquire(self,key)
		if not again:''')
    t=edit(t,'\tif _failed:\n\t\tif event.is_action_pressed("ui_cancel"):', '''	if _failed:
		if _story_ending:
			if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT:
				if event.pressed and not event.is_canceled() and not event.is_echo():_decide(false)
				return true
			return event.is_action_pressed("ui_cancel")
		if event.is_action_pressed("ui_cancel"):''')
    t=edit(t,'\tif _story_ending:return\n\tvar now:=Time.get_ticks_msec()', '''	if _story_ending:
		_end_tick()
		return
	var now:=Time.get_ticks_msec()''')
    t=edit(t,'or (_mute_unfocused and _unfocused) else _volume','or (_mute_unfocused and _unfocused) else _volume+linear_to_db(maxf(.00001,1.-_density))')
    s=t.index('\tif _story_ending:\n\t\t# Consume both edges')
    e=t.index('\tif event is InputEventMouseMotion:',s)
    t=t[:s]+'''	if _story_ending:
		if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT and event.pressed and not event.is_canceled() and not event.is_echo():
			_end_skip()
		return true
'''+t[e:]
    t=edit(t,'func retire() -> void:\n','''func retire() -> void:
	if is_instance_valid(_edge):
		_edge.release()
		_edge=null
''')
    return t+'\n'+read('ed_tail.gdpart')

def photo(t):
    t=edit(t,'\tvar texture:=H.paper_texture()', '''	if key in Library.PEOPLE:
		preload("res://fast/last_frame.gd").acquire(self,key).unveil_photo()
	var texture:=H.paper_texture()''')
    return t

def manuscript(t):
    # Keep the read-only authority for save import and cue validation.
    # Only the OTA display copy changes. In OT this can be a screen name.
    from curtain_names import reviewed
    changes,options,_=reviewed()
    t=add(t,'const OTA_PERSON := '+json.dumps(changes)+'\nconst OTA_MENU_NAME := '+json.dumps(options)+'\n')
    t=edit(t,'\treturn record\n\nstatic func lookup', '''	if source=="OTA" and OTA_PERSON.has(record.id):
		var shown:Dictionary=record.duplicate(false)
		match OTA_PERSON[record.id]:
			1:shown.speaker="鹰志"
			2:shown.text=shown.text.replace("汰架示","鹰志")
		return shown
	return record

static func lookup''')
    t=edit(t,'\t# RC01 saved a manuscript ID', '''	if ref.get("source")=="OTA" and ref.get("scene") is String and ref.get("step") is String:
		var prior:Dictionary=_steps("OTA",ref.scene).get(ref.step,{})
		if prior.get("id")==record.id and prior.get("speaker")==event.speaker and prior.get("text")==event.text:
			return true
	# RC01 saved a manuscript ID''')
    t=edit(t,'static func menu(group: String)', 'static func menu(group: String, previous_ota:=false)')
    t=edit(t,'\treturn _groups.get(group, {}).duplicate(true)', '''	var shown:Dictionary=_groups.get(group, {}).duplicate(true)
	if not previous_ota and OTA_MENU_NAME.has(group) and shown.get("options",{}).get(OTA_MENU_NAME[group])=="汰架示":
		shown.options[OTA_MENU_NAME[group]]="鹰志"
	return shown''')
    t=edit(t,'static func localize_menu(event: Dictionary, branch: Dictionary = {})',
           'static func localize_menu(event: Dictionary, branch: Dictionary = {}, previous_ota:=false)')
    return edit(t,'\tvar copy := menu(group)','\tvar copy := menu(group, previous_ota)')

def ota_bookmark(t):
    return block(t,'\tvar localized := {"options": live.options.duplicate(true)', 'static func _blocked(', '''	# Compare whole option arrays including IDs, visibility and prompt.
	# A pre-update save can use exactly the old translation of this menu.
	for previous:bool in [false,true]:
		var localized := {"options": live.options.duplicate(true), "prompt": live.prompt}
		if Manuscript.localize_menu(localized, ref, previous) and event.get("options")==localized.options and event.get("prompt")==localized.prompt and event.get("prompt_speaker")==localized.get("prompt_speaker"):
			return true
	return false''')

def voices(t):
    t=edit(t,'var _continue_voice := true','var _extra_voice\nvar _continue_voice := true')
    t=edit(t,'\t_h12_chapter.attach(self)','\t_h12_chapter.attach(self)\n\t_extra_voice=preload("res://fast/extra_voice.gd").open()')
    t=edit(t,'\t_state = state\n\t_completion.stop()','\tif _extra_voice!=null:_extra_voice.clear()\n\t_state = state\n\t_completion.stop()')
    t=edit(t,'\t\t\t_show_line(state, restored)','''			_show_line(state, restored)
			if _extra_voice!=null and _presentation_is_full:_extra_voice.attach(self,state,restored)''')
    t=edit(t,'func _show_title(publish_title := true, save_progress := true) -> void:\n','''func _show_title(publish_title := true, save_progress := true) -> void:
	if _extra_voice!=null:
		_extra_voice.clear()
		_extra_voice.pause(false)
''')
    t=edit(t,'func _chapter_voice_busy() -> bool:\n','''func _chapter_voice_busy() -> bool:
	if _extra_voice!=null and _extra_voice.busy():return true
''')
    return edit(t,'\t_motion_bridge.pause_story(paused)','\t_motion_bridge.pause_story(paused)\n\tif _extra_voice!=null:_extra_voice.pause(paused)')

def voice_reader(t):
    t=edit(t,'func replay_voice()->void:\n','func replay_voice()->void:\n\tif host._extra_voice!=null and host._extra_voice.replay():return\n')
    return edit(t,'\tif not ui.values.get("auto_voice",true):return false','''	if not ui.values.get("auto_voice",true):return false
	if host._extra_voice!=null and host._extra_voice.busy():return true''')

def forward(t):
    t=intro_input(t)
    t=edit(t,'var _right_stopped_fast := false','var _fast_stop_buttons := {}')
    t=edit(t,'not _right_stopped_fast and','_fast_stop_buttons.is_empty() and',2)
    t=edit(t,'\tif _consume_fast_stop_click(event):\n\t\tget_viewport().set_input_as_handled()\n\t\treturn\n','')
    t=edit(t,'\tif _h12_chapter.consume(event):','''	# These edges belong to the fast-reading session, including clicks
	# over toolbar controls, dialogue, notes and the pillarbox margins.
	if _consume_fast_stop_click(event):
		get_viewport().set_input_as_handled()
		return
	if _h12_chapter.consume(event):''')
    t=edit(t,'\tstopped = stopped or not _force_skip_keys.is_empty() or not _np_fast_input.is_empty()',
        '''	stopped = stopped or not _force_skip_keys.is_empty() or not _np_fast_input.is_empty()
	stopped = stopped or (not _chapter_modifier_keys.is_empty() and (not _chapter_line.is_empty() or _age_chapter_input))''')
    t=block(t,'func _consume_fast_stop_click(', 'func _return_from_overlay(','''func _consume_fast_stop_click(event: InputEvent) -> bool:
	var click := event as InputEventMouseButton
	if click==null or click.button_index not in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT]:return false
	var edge:=Vector2i(click.device,click.button_index)
	if not click.pressed or click.is_canceled():
		return _fast_stop_buttons.erase(edge)
	if _fast_stop_buttons.has(edge):return true
	if not _playing or _overlay!=null or _confirm.visible or _completion.visible or _cinema_owns_input() or _quick_load_owner!=0 or _progress_modes.busy:return false
	if not _stop_story_fast_reading():return false
	_fast_stop_buttons[edge]=true
	_reading_click=""
	_right_click_context=-1
	_force_skip_delay=0.
	return true
''')
    t=edit(t,'\t\t_right_stopped_fast = false','\t\t_fast_stop_buttons.clear()')
    t=edit(t,'if _playing and _presentation.movie_active() and _ui.values.get("skip_seen_movies",false)',
           'if _playing and _completion._film==null and _presentation.movie_active() and _ui.values.get("skip_seen_movies",false)')
    return t

def prelude(t):
    # All nine authored rows are enabled in prelude_long_choices.gd.
    # Do not require a historic event just to preview a fixed row on an
    # unlocked card. Other sources and native traversal retain their gates.
    return edit(t,'var row := _row(site, id, option["id"], option["text"], true, true, cases)',
        'var row := _row(site, id, option["id"], option["text"], true, false, cases)')

def hint(t):
    label='_hint.text = "好结局提示 · " + ("开" if _view.get("story_guide",{}).get("enabled",false) else "关")'
    return edit(t,label,label+'\n\t_hint.accessibility_name=_hint.text\n\tUI.center_label(_hint)')

def help_text(t):
    t=edit(t,'再次点自动或快进可停止。','快进时单击任意位置的左键或右键即可停止。')
    t=edit(t,'选择已解锁的结局，查看结局画面或回放片尾。','重温结局时，单击鼠标右键可跳过片尾，进入结尾画面。')
    return t

def opening_check(t):
    t=edit(t,'static func preflight(plan:Dictionary,catalog) -> Dictionary:\n',read('opening_reserve.gdpart'))
    return edit(t,'\t\t\tvar stream:AudioStream=catalog.audio(path)\n','\t\t\tvar stream:AudioStream=catalog.audio(path)\n\t\t\trecordings[path]=stream\n')

def opening_movie(t):
    t=edit(t,'\t_op_mode=true\n','\t_opening_clips=media_receipt.get("opening_clips",{})\n\t_op_mode=true\n')
    t=edit(t,'var stream:AudioStream=catalog.audio(item.voice)','var stream:AudioStream=_clip_for(catalog,item.voice)')
    return edit(t,'\t_op_mode=false\n','\t_opening_clips={}\n\t_op_mode=false\n')

def clip_reader(t):
    t=edit(t,'var stream: AudioStream = catalog.audio(path)','var stream: AudioStream = _clip_for(catalog,path)')
    return t+'''
var _opening_clips:Dictionary={}
func _clip_for(catalog,path:String)->AudioStream:
	if _opening_clips.has(path):return _opening_clips[path]
	return catalog.audio(path)
'''

def install(src,new):
    updates={
        'formal/title_startup':title,
        'formal/ot_opening_source_wait':opening_check,
        'formal/ot_opening_movie':opening_movie,
        'formal/presentation_movie':clip_reader,
        'formal/player':lambda t:voices(forward(t)),
        'formal/ui/h12_reader':voice_reader,
        'formal/ui/player_ui':intro_input,
        'formal/ui/h12_chapter_picker':lambda t:edit(t,'选择章节从头阅读，或从已保存的位置继续。','六章均可独立阅读，点击章名从头开始。在本章存档后，可点右侧「继续」。'),
        'formal/ui/ending/film':film,
        'formal/ui/ending/photo':photo,
        'formal/manuscript':manuscript,
        'formal/ota_menu_boundary':ota_bookmark,
        'formal/flow_route_choices':prelude,
        'flowchart/flow_screen':hint,
        'system/help':help_text,
    }
    for name,action in updates.items():
        k=name+'.gd'
        original=(new[k] if k in new else src[k])
        data=action(original.decode('utf8')).encode('utf8')
        assert data!=original,name
        new[k]=data
    new.update(maker_assets())
    for item in ['maker','last_frame','extra_voice','title_buffer']:
        new['fast/'+item+'.gd']=read(item+'.gdpart').encode('utf8')
