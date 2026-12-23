extends Node
## Isolated release autoload. Gallery route only. No change to actual clear flags.
var host
var gallery
var out:=""
var results:={"ok":false,"events":[],"tests":[],"screens":[]}
var current:={}
var fail:=""
var run_id:=0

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
	results.ok=detail.is_empty() and fail.is_empty()
	results.reason=detail if detail!="" else fail
	_save()
	get_tree().quit(0 if results.ok else 1)

func _shot(id:String) -> void:
	await RenderingServer.frame_post_draw
	var frame:=get_viewport().get_texture().get_image()
	if frame==null or frame.is_empty() or frame.save_jpg(out.path_join(id+".jpg"),.91)!=OK:
		fail="capture "+id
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

func _receipt(result:Dictionary,row:Dictionary) -> void:
	row.receipts.append(result.duplicate(true))
	_save()

func _play(key:String,skip:bool,photo:bool=true) -> bool:
	var begin:=Time.get_ticks_msec()
	run_id+=1
	var event:={"hero":key,"skip":skip,"photo":photo,"receipts":[],"ok":false,"index":run_id}
	results.tests.append(event)
	_save()
	if photo:
		gallery._pick_ending(key)
		await get_tree().process_frame
		if gallery._shelf!=key:return false
		var selected:=false
		for child in gallery._content.get_children():
			if child is Button and child.visible and child.text=="重温结局" and not child.disabled:
				child.pressed.emit()
				selected=true
				break
		if not selected:return false
	else:
		var button=gallery._content.get_node_or_null("Movie_"+key)
		if button==null or button.disabled:return false
		button.pressed.emit()
	var film=gallery._movie
	if not is_instance_valid(film) or film._failed or film._key!=key:return false
	var decoder=film._decoder
	decoder.finished.connect(_receipt.bind(event))
	var online:=await _wait_for(func():return gallery._movie==null or gallery._movie._failed or gallery._movie._decoder._frame_submissions>=3,15.)
	if not online or not is_instance_valid(film) or film._failed:return false
	event.expected_seconds=film._seconds
	if skip:
		_key(KEY_S)
		_key(KEY_S)
	else:
		await get_tree().create_timer(3.5).timeout
		await _shot("playing_"+key)
	var closed:=await _wait_for(func():return gallery._movie==null or gallery._movie._failed,15. if skip else float(event.expected_seconds)+35.)
	event.elapsed=(Time.get_ticks_msec()-begin)*.001
	if not closed or event.receipts.size()!=1:return false
	var receipt:Dictionary=event.receipts[0]
	if receipt.get("state")!=("cancelled" if skip else "ended") or not receipt.get("did_start") or not receipt.get("released") or receipt.get("texture_submissions",0)<3:return false
	if not skip and event.elapsed<event.expected_seconds*.95:return false
	if photo:
		if not is_instance_valid(gallery._photo) or gallery._photo._error or gallery._photo._key!=key:return false
		var ready:=await _wait_for(func():return gallery._photo.frozen,6.)
		if not ready:return false
		if not skip:await _shot("still_"+key)
		event.stamp=gallery._photo._stamp.get_child(0).text
		if event.stamp!="~ Fin ~":return false
		_key(KEY_ENTER)
	await get_tree().process_frame
	await get_tree().process_frame
	event.returned=gallery._tab
	event.ok=gallery._content.visible and gallery._movie==null and gallery._photo==null and event.receipts.size()==1 and ((gallery._tab=="shelf" and gallery._shelf==key) if photo else gallery._tab=="movies")
	_save()
	return event.ok

func _drive() -> void:
	_save()
	if not await _wait_for(func():return is_instance_valid(host) and host._title_data_initialized and host._available and host._title.visible and not host._progress_modes.busy,60.):
		_quit("title not ready")
		return
	await get_tree().create_timer(.65).timeout
	gallery=host._ui.gallery
	host._ui._title_action(4)
	await get_tree().process_frame
	if not gallery.visible or gallery._domain!="cleared":
		_quit("gallery not in cleared domain")
		return
	results.domain=gallery._domain
	results.all_ages=gallery._all_ages
	var keys:=OS.get_environment("BACKEND_CASE").split(",",false)
	if keys.is_empty():
		_quit("no keys")
		return
	gallery._tab_click("shelf")
	await get_tree().create_timer(.5).timeout
	await _shot("shelf")
	for key in keys:
		var skip_only:=key.begins_with("skip-")
		key=key.trim_prefix("skip-")
		if key not in gallery.ORDER:
			_quit("unknown route "+key)
			return
		for skip:bool in ([true] if skip_only else [true,false]):
			if not await _play(key,skip):
				_quit("ED "+key+" skip="+str(skip))
				return
	var selected:String=gallery._shelf
	var all_button=gallery._content.get_node("AllClear")
	if all_button.disabled:
		_quit("all clear disabled")
		return
	all_button.grab_focus()
	all_button.pressed.emit()
	if not await _wait_for(func():return gallery._photo!=null and gallery._photo.frozen,6.):
		_quit("no final card")
		return
	await _shot("birds")
	results.birds=gallery._photo._birds.size()
	_key(KEY_ENTER)
	await get_tree().process_frame
	await get_tree().process_frame
	results.back=gallery._tab=="shelf" and gallery._shelf==selected and gallery._photo==null and gallery._content.visible and all_button.has_focus()
	if not results.back or results.birds!=7:
		_quit("birds return")
		return
	gallery._tab_click("movies")
	await get_tree().process_frame
	await _shot("movies")
	if not await _play(selected,true,false):
		_quit("standalone movie")
		return
	_quit()
