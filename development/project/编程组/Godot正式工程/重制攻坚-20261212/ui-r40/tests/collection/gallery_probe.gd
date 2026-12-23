extends Node
## Isolated cleared-domain release only. Capture gallery screens with all-ages enabled.
var host
var gallery
var out:=""
var results:={"ok":false,"tests":{},"screens":[]}
var failed:=""
var changed_age:=false

func _enter_tree() -> void:
	process_mode=Node.PROCESS_MODE_ALWAYS
	out=OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
	if out.is_empty():return
	get_tree().node_added.connect(_added)
	_drive.call_deferred()

func _added(n:Node) -> void:
	if n.has_method("_finish_gallery_recall") and n.has_method("_show_title"):host=n

func _save() -> void:
	var f:=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(results,"\t"))
		f.close()

func _quit(detail:String="") -> void:
	if changed_age and not host.request_age_mode(true):failed="could not restore isolated age policy"
	results.ok=detail.is_empty() and failed.is_empty()
	results.reason=detail if detail!="" else failed
	_save()
	get_tree().quit(0 if results.ok else 1)

func _test(label:String,value:bool) -> void:
	results.tests[label]=value
	if not value and failed.is_empty():failed=label
	_save()

func _shot(id:String) -> void:
	if not host._all_ages or host._gallery_recall.active():
		failed="invalid capture state"
		return
	await get_tree().create_timer(.32).timeout
	await RenderingServer.frame_post_draw
	var frame:=get_viewport().get_texture().get_image()
	if frame==null or frame.is_empty() or frame.save_jpg(out.path_join(id+".jpg"),.91)!=OK:
		failed="capture "+id
	else:results.screens.append(id+".jpg")

func _wait_for(fn:Callable,seconds:float) -> bool:
	var limit:=Time.get_ticks_msec()+roundi(1000.*seconds)
	while Time.get_ticks_msec()<limit:
		if fn.call():return true
		await get_tree().process_frame
	return false

func _key(code:Key) -> void:
	var e:=InputEventKey.new()
	e.keycode=code
	e.pressed=true
	gallery.handle_input(e)

func _drive() -> void:
	_save()
	if not await _wait_for(func():return is_instance_valid(host) and host._title_data_initialized and host._available and host._title.visible and not host._progress_modes.busy,60.):
		_quit("title not ready")
		return
	await get_tree().create_timer(.65).timeout
	gallery=host._ui.gallery
	var user_path:=ProjectSettings.globalize_path("user://").replace("\\","/").to_lower()
	if not user_path.begins_with(out.to_lower().trim_suffix("/")+"/"):
		_quit("isolated profile not under output")
		return
	host._ui._title_action(4)
	await get_tree().process_frame
	if not gallery.visible or gallery._domain!="cleared" or not host._all_ages:
		_quit("requires isolated cleared all-ages gallery")
		return
	await _shot("cg")
	results.groups=gallery._items.size()
	for mode:String in ["multi","single"]:
		var index:=-1
		for i in gallery._items.size():
			var count:int=gallery._items[i].variants.size()
			if count>0 and (count>1)==(mode=="multi"):
				index=i
				break
		if index<0:
			_quit("missing "+mode)
			return
		gallery._view().page=floori(index/9.)
		gallery._refresh()
		await get_tree().process_frame
		var tile=gallery._content.get_node("Card%d"%(index%9))
		tile.grab_focus()
		tile.pressed.emit()
		await get_tree().process_frame
		var v=gallery._viewer
		if not is_instance_valid(v) or v._picture.texture==null:
			_quit("missing texture "+mode)
			return
		await _shot(mode)
		_test(mode+"-controls",v._bar.has_node("prev")==(mode=="multi"))
		var id:String=gallery._items[index].id
		var before:bool=gallery._favorite(id)
		v._zoom_step(1,Vector2(177,110))
		var pan:Vector2=v._pan
		var texture=v._picture.texture
		v._heart.pressed.emit()
		_test(mode+"-like",gallery._favorite(id)!=before and v._pan==pan and v._zoom==1.25 and v._picture.texture==texture)
		_key(KEY_H)
		_test(mode+"-hide",not v._bar.visible and v._pan==pan)
		_key(KEY_H)
		v._heart.pressed.emit()
		_test(mode+"-restore-favorite",gallery._favorite(id)==before)
		if mode=="multi":
			_key(KEY_RIGHT)
			await _shot("variant")
			_test("right",v._variant==1 and v._zoom==1.25 and v._pan==pan)
			_key(KEY_LEFT)
			await get_tree().process_frame
			_test("left",v._variant==0 and v._zoom==1.25)
		_key(KEY_0)
		_test(mode+"-reset",v._zoom==1. and v._pan==Vector2.ZERO)
		_key(KEY_ESCAPE)
		await get_tree().process_frame
		await get_tree().process_frame
		_test(mode+"-return",gallery._viewer==null and gallery._view().picked==id and gallery._restore_focus.has_focus())
	gallery._tab_click("music")
	await _shot("music")
	var audio=gallery._sound
	results.music_count=audio._rows.size()
	if audio._rows.size()<2:
		_quit("no playable music")
		return
	audio._choose(0)
	await get_tree().create_timer(.8).timeout
	_test("play",audio._active() and audio._player.get_playback_position()>0.)
	audio._choose(0)
	_test("pause",audio._player.stream_paused)
	audio._choose(0)
	audio._cycle()
	_test("single-loop",audio._loop==1)
	audio._step(1)
	await get_tree().create_timer(.3).timeout
	_test("next",audio._index==1 and audio._active())
	audio._cycle()
	_test("list-loop",audio._loop==2)
	var music_id:String=audio._rows[1].id
	var liked:bool=gallery._favorite(music_id)
	audio._star(1)
	_test("song-like",gallery._favorite(music_id)!=liked)
	audio._star(1)
	_test("song-like-restore",gallery._favorite(music_id)==liked)
	gallery._volume("music_volume")
	await _shot("volume")
	var modal=host.get_node_or_null("SystemSheet")
	if not is_instance_valid(modal):
		_quit("volume sheet not found")
		return
	modal.dismiss()
	await get_tree().process_frame
	gallery._tab_click("voice")
	await _shot("voice")
	_test("music-stop",audio._player.stream==null)
	gallery._tab_click("recall")
	await _shot("recall_filtered")
	results.filtered_recalls=gallery._items.size()
	_test("blocked",gallery.recall_entry("recall:OT:s03_24.sob").is_empty())
	changed_age=host.request_age_mode(false)
	if not changed_age:
		_quit("isolated age toggle")
		return
	gallery._filter("other")
	await get_tree().process_frame
	var target:="recall:OT:s03_24.sob"
	var slot:=-1
	for i in gallery._items.size():
		if gallery._items[i].id==target and not gallery._items[i].variants.is_empty():
			slot=i
			break
	if slot<0:
		_quit("shared interlude unavailable")
		return
	gallery._view().page=floori(slot/9.)
	gallery._refresh()
	await get_tree().process_frame
	var profile:Dictionary=host._session.profile().duplicate(true)
	var entry=gallery._content.get_node("Card%d"%(slot%9))
	entry.grab_focus()
	entry.pressed.emit()
	await get_tree().process_frame
	var confirm=host.get_node_or_null("SystemSheet")
	if not is_instance_valid(confirm):
		_quit("recall confirmation not found")
		return
	confirm.resolve()
	if not await _wait_for(func():return host._gallery_recall.active() and host._playing,6.):
		_quit("recall did not start")
		return
	_test("recall-start",host._gallery_recall._entry.id==target and host._replay_projection_active())
	await get_tree().create_timer(.8).timeout
	host._finish_gallery_recall()
	await get_tree().process_frame
	await get_tree().process_frame
	_test("recall-return",not host._gallery_recall.active() and host._overlay==gallery and gallery._tab=="recall" and gallery._view().filter=="other" and gallery._view().picked==target and gallery._restore_focus.has_focus())
	_test("read-only",host._session.profile()==profile)
	_test("restore-age",host.request_age_mode(true) and gallery._all_ages and gallery.recall_entry(target).is_empty())
	changed_age=not host._all_ages
	_quit()
