extends SceneTree
## Standalone release probe. The fixture exposes the full catalog only inside this process.
const Completion=preload("res://formal/ui/story_completion.gd")
const H=preload("res://formal/ui/h12.gd")
# A read-only result-card fixture. It never opens a session or receives a live profile.
var _navigation
var _route_atlas:Dictionary
var _profile_dirty:=false
var _ui:={"values":{"reduce_motion":true}}
func entry_by_id(id:String) -> Dictionary:return {"id":id} if not id.is_empty() else {}
func _flow_entry_available(entry:Dictionary) -> bool:return not entry.is_empty()
func age_chapter_locked(_target:String) -> bool:return false
func _node_id(_ref:Dictionary) -> String:return ""

func _results(base:Control) -> void:
	var catalog:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(L.Paths.root().path_join("流程图/route-atlas-r01.json")))
	var views:={}
	for page:Dictionary in catalog.views:views[page.id]=page
	_route_atlas={"_views":views}
	_navigation=self
	var results:=Completion.new()
	base.add_child(results)
	results.size=Vector2(1280,960)
	results._host=self
	results.show()
	var old:=H.reduced
	H.reduced=true
	for key:String in ["asuka","ai"]:
		results._hero=key
		results._stamp=key
		results._heading=L.NAMES[key]
		results._benefits()
		await _frames(2)
		var card:=results._page.get_node("Card") as Control
		checks["result_"+key]=card.size==Vector2(1120,632 if key=="asuka" else 532) and card.has_node("Photo")
		if target.x==1280:await _capture("clear_"+key)
		if key=="asuka":
			var extras:=results._extras()
			checks["real_extra_targets"]=extras.size()==4 and extras[0].target=="OTA:11_1a" and extras[3].source=="np"
			if not extras.is_empty():
				results._unlock(extras[0],results._benefits)
				await _frames(2)
				if target.x==1280:await _capture("extra")
	results._rewards()
	await _frames(2)
	if target.x==1280:await _capture("rewards")
	results._stamp="bad"
	results._terminal="OTA:24_5c"
	results._heading="我的泪啊，传达给谁"
	results._other()
	await _frames(2)
	checks["locked_previous"]=results._page.get_node("Card").get_children().any(func(b):return b is Button and b.text=="上一个选择" and b.disabled)
	if target.x==1280:await _capture("other")
	for key:String in ["normal","bad","after"]:
		results._show_photo(key)
		results._photo._paint(4.)
		await _frames(2)
		checks["end_"+key]=results._photo.frozen and not results._photo._error
		if target.x==1280:await _capture("still_"+key)
	H.reduced=old
	results.stop()
	results.queue_free()
	await _frames(2)

const Gallery=preload("res://formal/ui/gallery.gd")
const Canvas=preload("res://formal/ui/h12_canvas.gd")
const L=preload("res://formal/ui/ending/library.gd")
const Slot=preload("res://formal/slot_progress.gd")
var checks:={}
var details:={}
var folder:=OS.get_environment("A1_OUT")
var rendered:=DisplayServer.get_name()!="headless"
var gallery:Gallery
var domain:="personal"
var profile:={}
var reveal_assets:=false
var target:=Vector2i(1280,960)

func _initialize() -> void:
	call_deferred("_run")

func _frames(n:int) -> void:
	for i in n:await process_frame

func _press() -> void:
	var key:=InputEventKey.new()
	key.keycode=KEY_ENTER
	key.pressed=true
	gallery.handle_input(key)

func _is_native_image() -> bool:
	var viewer:=gallery._viewer
	var picture:=viewer._picture
	var pixels:=picture.size*picture.get_screen_transform().get_scale()
	return viewer._source and is_equal_approx(viewer._zoom,1.0) and viewer._pan==Vector2.ZERO \
			and pixels.is_equal_approx(picture.texture.get_size())

func _viewer_key(code:Key) -> void:
	var event:=InputEventKey.new()
	event.keycode=code
	event.pressed=true
	gallery.handle_input(event)

func _capture(id:String) -> void:
	if not rendered or folder.is_empty():return
	await RenderingServer.frame_post_draw
	var image:=root.get_texture().get_image()
	checks["render_"+id]=image!=null and not image.is_empty() and image.save_png(folder.path_join(id+".png"))==OK

func _run() -> void:
	var size_arg:=OS.get_environment("A1_SIZE").split("x")
	if size_arg.size()==2:target=Vector2i(int(size_arg[0]),int(size_arg[1]))
	var base:=Control.new()
	root.add_child(base)
	Canvas.install(base)
	root.size=target
	await _frames(3)
	checks["client_size"]=not rendered or root.size==target
	gallery=Gallery.new()
	base.add_child(gallery)
	gallery.bind_profile(func():return profile,func():return domain,func(_key):return reveal_assets)
	gallery.bind_age_mode(func():return true)
	gallery.open_gallery()
	await _frames(4)
	checks["real_catalog"]=gallery.visible and gallery._rows.size()>100
	checks["empty_locks"]=gallery._items.size()>5 and gallery._items.all(func(e):return e.variants.is_empty())
	if target.x==1280 and rendered:
		await create_timer(.3).timeout
		await _capture("sealed")
	gallery._tab_click("shelf")
	checks["new_profile"]=gallery._shelf=="" and not L.cleared("ai",profile,domain)
	gallery.close()
	domain="cleared"
	gallery.select_entry("cg","asuka")
	gallery.open_gallery()
	await _frames(4)
	var first:=-1
	for i in gallery._items.size():
		if gallery._items[i].variants.size()>1:
			first=i
			break
	checks["grouped_variants"]=first>=0
	if first>=0:
		gallery._view().page=floori(first/9.0)
		gallery._refresh()
		await _frames(3)
		await _capture("gallery")
		var card:=gallery._content.get_node("Card0") as Button
		var rail:=gallery._content.get_node("Filter_asuka") as Button
		checks["rail_right"]=card.position.x<100 and rail.position.x>1000 and card.size==Vector2(296,213)
		var original_page:int=gallery._view().page
		gallery._step_page(1)
		await _frames(2)
		checks["page_forward"]=gallery._view().page==original_page+1
		gallery._step_page(-1)
		await _frames(2)
		checks["page_back"]=gallery._view().page==original_page
		gallery._select(first)
		await _frames(2)
		if target.x==1280:await _capture("viewer")
		gallery._viewer._zoom_step(1)
		checks["step_zoom"]=is_equal_approx(gallery._viewer._zoom,1.25)
		var size_button:Button
		for child in gallery._viewer._bar.get_children():
			if child is Button and child.text=="原图" and child.is_visible_in_tree():
				size_button=child
				break
		if size_button!=null:size_button.pressed.emit()
		checks["original_button_from_fit_125"]=size_button!=null and _is_native_image()
		_viewer_key(KEY_0)
		gallery._viewer._zoom_step(1)
		_viewer_key(KEY_1)
		checks["original_key_from_fit_125"]=_is_native_image()
		gallery._viewer._zoom_step(-1)
		var reduced:bool=gallery._viewer._source and is_equal_approx(gallery._viewer._zoom,.75)
		_viewer_key(KEY_1)
		checks["original_key_from_source_75"]=reduced and _is_native_image()
		gallery._viewer._zoom_step(1)
		_viewer_key(KEY_1)
		checks["original_key_from_source_125"]=_is_native_image()
		_viewer_key(KEY_1)
		checks["original_toggle_back_to_fit"]=not gallery._viewer._source and is_equal_approx(gallery._viewer._zoom,1.0)
		gallery._viewer._fit()
		var original:Texture2D=gallery._viewer._picture.texture
		var current=gallery._viewer
		var original_resolver:Callable=current._resolve
		current._resolve=func(_row):return null
		current._show(current._group,current._variant)
		await _frames(2)
		var warning=base.get_node_or_null("SystemSheet")
		checks["missing_modal"]=warning!=null and not current.visible and gallery._content.visible
		if warning!=null:
			current._resolve=original_resolver
			warning.resolve()
			await _frames(2)
		checks["missing_retry"]=current.visible and current._picture.texture!=null and not gallery._content.visible
		gallery._viewer._switch(1)
		gallery._viewer._scale_toggle()
		await _frames(2)
		checks["full_source"]=original!=null and gallery._viewer._picture.texture!=null and gallery._viewer._picture.texture!=original and gallery._viewer._source
		gallery._viewer.returned.emit()
		await _frames(3)
		checks["returned_selection"]=gallery._tab=="cg" and gallery._view().filter=="asuka" and gallery._view().page==floori(first/9.0) and gallery._highlights[gallery._items[first].id]==1
	for tab:String in ["recall","music","voice","movies","shelf"]:
		gallery._tab_click(tab)
		await _frames(3)
		checks["tab_"+tab]=gallery._tab==tab and gallery._content.visible
		if tab=="music":
			var identifiers:={}
			for track:Dictionary in gallery._sound._rows:identifiers[track.id]=true
			details.music_count=identifiers.size()
			checks["music_alias_once"]=identifiers.size()==gallery._sound._rows.size() and identifiers.size()>100
		if tab in ["music","movies","recall","voice"] and target.x==1280:await _capture(tab)
		if tab=="music":
			checks["record_photo"]=gallery._sound._platter.texture!=null and gallery._sound._platter.size.x==413
			gallery._sound.step_page(1)
			await _frames(2)
			checks["music_scrolled"]=gallery._sound._scroll.scroll_vertical>0
			gallery._only_favorites()
			await _frames(2)
			checks["empty_music"]=gallery._sound._rows.is_empty()
			if target.x==1280:await _capture("music_empty")
		if tab=="movies":
			checks["movies_six"]=gallery._content.find_children("Movie_*","Button",false,false).size()==6
			gallery._step_page(1)
			await _frames(2)
			gallery._step_page(1)
			await _frames(2)
			checks["movies_tail"]=gallery._view().page==2 and gallery._content.has_node("Movie_misaki")
	gallery._pick_ending("hiyoko")
	await _frames(4)
	await _capture("shelf")
	for key:String in L.PEOPLE+["all"]:
		gallery._show_photo(key)
		await _frames(4)
		var photo:=gallery._photo
		checks["image_"+key]=photo.first_frame>=0 and not photo._error
		if key!="all":
			photo._paint(2.625)
			if key=="hiyoko" and target.x==1280:
				photo.set_process(false)
				await _capture("hiyoko_half")
			checks["half_"+key]=is_equal_approx(float(photo._ink.get_shader_parameter("phase")),.78125) and photo._stamp.modulate.a==0
		_press()
		checks["frozen_"+key]=is_instance_valid(gallery._photo) and photo.frozen and is_equal_approx(photo._stamp.modulate.a,1.0)
		if target.x==1280:await _capture("still_"+key)
		_press()
		await _frames(2)
		checks["return_"+key]=gallery._photo==null and gallery._content.visible and gallery._shelf=="hiyoko"
	if rendered:
		var media:=["hiyoko"] if target.x!=1280 else L.PEOPLE
		for key:String in media:
			gallery._play_movie(key,true)
			var limit:=Time.get_ticks_msec()+9000
			while gallery._movie!=null and not gallery._movie._failed and not gallery._movie._decoder._started and Time.get_ticks_msec()<limit:
				await process_frame
			var ok:bool=gallery._movie!=null and not gallery._movie._failed and gallery._movie._decoder._started
			checks["first_frame_"+key]=ok
			if not ok:
				gallery._resume()
				continue
			gallery._movie._pause()
			checks["paused_"+key]=gallery._movie._decoder._video.paused
			gallery._movie._pause()
			gallery._movie._skip()
			await _frames(10)
			checks["return_from_ed_"+key]=gallery._movie==null and gallery._photo!=null
			if gallery._photo!=null:
				_press()
				_press()
			await _frames(2)
	checks["replay_no_writes"]=profile.is_empty()
	var actual:Array=[]
	for key:String in L.PEOPLE:
		if key!="ai":L.mark(profile,L.Progress.BANK,key)
		var offer:=L.mark_once(profile,"personal",key,key=="ai",actual)
		checks["grant_"+key]=offer.write and offer.grand==(key=="misaki")
		actual=L.unlocked(profile,"personal")
		var repeat:=L.mark_once(profile,"personal",key,key=="ai",actual)
		checks["idempotent_"+key]=not repeat.write and not repeat.grand
	checks["legacy_union"]=L.unlocked(Slot.merge(profile,{L.BRANCH:{"ai":false}}),"personal").size()==7
	checks["unqualified_rejected"]=not L.mark_once({},"personal","ai",false,[]).write
	gallery.close()
	await _frames(3)
	await _results(base)
	var result:={"ok":not checks.values().has(false),"checks":checks,"size":[root.size.x,root.size.y],"detail":details}
	print("FINALE_R12 "+JSON.stringify(result))
	if not folder.is_empty():
		var output:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
		if output!=null:
			output.store_string(JSON.stringify(result,"  "))
			output.close()
	quit(0 if result.ok else 1)
