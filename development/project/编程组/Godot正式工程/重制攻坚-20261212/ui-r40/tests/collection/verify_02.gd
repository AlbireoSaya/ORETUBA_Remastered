extends SceneTree
## Run headlessly against a read-only r10 PCK plus r40 delta, passing --formal-data-root.
var overlay:String
var passed:=0
var failures:Array=[]
var profile:={}
var domain:="cleared"
var ages:=true
var count:=0
var missing_cases:={}
var files:Array[String]=[]

func include_dir(pk:PCKPacker,dir:String) -> void:
	for sub in DirAccess.get_directories_at(dir):
		include_dir(pk,dir.path_join(sub))
	for leaf in DirAccess.get_files_at(dir):
		var path:=dir.path_join(leaf)
		var key:=path.trim_prefix(overlay+"/")
		if key.begins_with("gallery/") or key.begins_with("formal/ui/ending/") or key in ["formal/gallery_catalog.gd","formal/ui/gallery.gd","formal/ui/story_completion.gd","formal/ota_notice_view.gd"] or key.begins_with("r40/reading/") or key.begins_with("r40/marks/") or key.begins_with("formal/ui/h12") or key in ["formal/ui/interface_audio.gd","formal/ui/log_voice.gd","system/sheet.gd","system/system_ui.gd"]:
			pk.add_file("res://"+key,path)
			if leaf.ends_with(".gd"):files.append("res://"+key)

func _initialize() -> void:
	var args:=OS.get_cmdline_user_args()
	overlay=args[1].replace("\\","/")
	var pk:=PCKPacker.new()
	var temp:=ProjectSettings.globalize_path("res://gallery-test.pck")
	pk.pck_start(temp)
	include_dir(pk,overlay)
	pk.flush()
	if not ProjectSettings.load_resource_pack(args[0]) or not ProjectSettings.load_resource_pack(temp):
		quit(1)
		return
	for path in files:
		var item=load(path)
		check(item!=null and item.can_instantiate(),path)
	check(load(args[2]).can_instantiate(),"ed_probe")
	check(load(args[2].get_base_dir().path_join("gallery_probe.gd")).can_instantiate(),"gallery_probe")
	run.call_deferred()

func check(value:bool,label:String) -> void:
	if value:passed+=1
	else:
		failures.append(label)
		push_error(label)

class TestHost extends Control:
	var _ui:Dictionary={"values":{"reduce_motion":true},"favorites":{}}
	var _profile_dirty:=false
	func toggle(id:String) -> bool:
		if _ui.favorites.has(id):_ui.favorites.erase(id)
		else:_ui.favorites[id]=true
		return true
	func _node_id(_ref:Dictionary) -> String:return ""
	func _ready() -> void:
		_ui["_progress_favorites"]=self
		set_anchors_and_offsets_preset(PRESET_FULL_RECT)

func run() -> void:
	var host:=TestHost.new()
	root.add_child(host)
	var g=load("res://formal/ui/gallery.gd").new()
	host.add_child(g)
	g.bind_player(host)
	g.bind_profile(func():return profile,func():return domain)
	g.bind_age_mode(func():return ages)
	g.open_gallery()
	await process_frame
	check(g._all_ages and g._items.size()>9 and not g._cache.is_empty(),"catalog")
	var index:=-1
	var single:=-1
	for i in g._items.size():
		if g._items[i].variants.size()>1 and index<0:index=i
		if g._items[i].variants.size()==1 and single<0:single=i
	check(index>=0 and single>=0,"real multi and single")
	for i in [index,single]:
		if i<0:continue
		g._select(i)
		await process_frame
		var v=g._viewer
		check(v._picture.texture!=null and v._bar.has_node("prev")==(i==index),"tools "+str(i))
		var wash=v._bar.get_child(0).texture
		check(wash.gradient.get_point_count()==3 and wash.gradient.sample(1.).a==0.,"caption fades to transparent")
		var first=v._picture.texture
		v._zoom_step(1,Vector2(200,80))
		var saved:Vector2=v._pan
		v._toggle()
		check(v._picture.texture==first and v._zoom==1.25 and v._pan==saved and g._favorite(g._items[i].id),"favorite "+str(i))
		v._hide_bar()
		v._hide_bar()
		check(v._pan==saved and v._bar.visible,"bar")
		if i==index:
			v._switch(-1)
			await process_frame
			check(v._variant==g._items[i].variants.size()-1 and v._zoom==1.25 and v._pan==saved,"wrap previous + zoom")
			v._switch(1)
			await process_frame
			check(v._variant==0 and v._zoom==1.25,"wrap next + zoom")
		for n in 16:v._zoom_step(1)
		check(v._zoom==4. and v._more.disabled,"max")
		v._pan=Vector2(-10000,10000)
		v._position()
		check(v._pan.abs().x<=maxf(0.,(v._picture.size.x-1280.)*.5),"bound")
		v._fit()
		check(v._zoom==1. and v._pan==Vector2.ZERO and v._less.disabled,"reset")
		g._leave_view()
		await process_frame
	g._only_favorites()
	await process_frame
	check(g._items.size()==2,"favorite filter")
	g._select(0)
	g._viewer._zoom_step(1)
	g._viewer._toggle()
	check(is_instance_valid(g._viewer) and g._viewer._zoom==1.25,"remove while zoomed")
	g._leave_view()
	await process_frame
	check(g._items.size()==1,"filter refreshed")
	await _missing_media(g,host)
	g._tab_click("music")
	await process_frame
	check(g._sound._rows.size()>0 and is_instance_valid(g._sound._platter),"tracks")
	var songs:int=g._sound._rows.size()
	g._sound._star(0)
	g._only_favorites()
	await process_frame
	check(g._sound._rows.size()==1,"music filter")
	g._sound._cycle()
	g._sound._cycle()
	check(g._sound._loop==2,"list loop")
	g._sound._cycle()
	check(g._sound._loop==0,"sequential")
	g._tab_click("movies")
	await process_frame
	check(g._items.size()==13 and g._content.has_node("Movie_misaki"),"ED page")
	g._step_page(1)
	await process_frame
	check(g._content.has_node("Movie_op03"),"OP page")
	g._tab_click("shelf")
	await process_frame
	g._pick_ending("misaki")
	await process_frame
	var all_btn=g._content.get_node("AllClear")
	check(not all_btn.disabled,"all available")
	all_btn.grab_focus()
	all_btn.pressed.emit()
	await process_frame
	check(g._photo._birds.size()==7,"seven birds")
	g._photo._accept()
	await process_frame
	check(g._tab=="shelf" and g._shelf=="misaki" and all_btn.has_focus(),"return from all")
	g._tab_click("recall")
	await process_frame
	var open_count:=0
	for row:Dictionary in g._items:
		if not row.variants.is_empty():
			check(not g.recall_entry(row.id).is_empty(),"recall "+row.id)
			open_count+=1
	var visible_count:int=g._items.size()
	check(g.recall_entry("recall:OT:s03_24.sob").is_empty(),"all ages blocks non-admitted recall")
	ages=false
	g.age_mode_changed()
	await process_frame
	check(g._items.size()==27,"full recall catalog")
	for row:Dictionary in g._items:
		if not row.variants.is_empty():
			check(not g.recall_entry(row.id).is_empty(),"recall "+row.id)
			open_count+=1
	check(open_count>0,"full recall available")
	g._filter("other")
	await process_frame
	check(g._view().filter=="other","recall category")
	g.close()
	domain="personal"
	ages=true
	g.open_gallery()
	await process_frame
	g._tab_click("shelf")
	await process_frame
	check(g._content.get_node("AllClear").disabled and g._shelf=="","personal lock")
	g._show_photo("all")
	check(g._photo==null,"direct lock")
	host._ui.favorites.clear()
	g._tab_click("voice")
	await process_frame
	check(g._voice_entries.is_empty(),"voice empty")
	g.close()
	var lib=load("res://formal/ui/ending/library.gd")
	var completion=load("res://formal/ui/story_completion.gd").new()
	host.add_child(completion)
	completion._host=host
	completion.completed.connect(func():count+=1)
	for key:String in lib.PEOPLE:
		check(lib.photo(key)!=null and lib.film(key).file!="","assets "+key)
		var bank:={}
		for hero:String in lib.PEOPLE:
			if hero!="ai":bank[hero]=true
		var before:Array=lib.PEOPLE.duplicate()
		before.erase(key)
		var flags:={lib.Progress.BANK:bank,lib.BRANCH:{"ai":key!="ai"}}
		var award:Dictionary=lib.mark_once(flags,"personal",key,key=="ai",before)
		check(award.grand and not lib.mark_once(flags,"personal",key,key=="ai",before).grand,"once "+key)
		completion.show()
		completion._grand=award.grand
		completion._show_photo(key)
		check(completion._photo._stamp.get_child(0).text=="~ Fin ~","Fin "+key)
		completion._photo._accept()
		var last=completion._photo
		check(last._key=="all" and last._birds.size()==7,"last "+key)
		last._accept()
		last._accept()
		completion.stop()
		await process_frame
	check(count==7,"one completion per final route")
	for kind:String in ["normal","bad","after"]:
		completion.show()
		completion._stamp=kind
		completion._heading=kind
		completion._show_photo(kind)
		completion._photo._accept()
		check(completion._page!=null,"result "+kind)
		completion.stop()
		await process_frame
	var notice=load("res://formal/ota_notice_view.gd").new()
	host.add_child(notice)
	notice.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var data=load("res://formal/ota_notice_data.gd")
	var receipts:=[]
	notice.resolved.connect(func(receipt:Dictionary):receipts.append(receipt))
	for scene:String in data.ROWS:
		var raw:String=data.ROWS[scene].caption
		check(notice._layout_notice(raw,scene),"OTA layout "+scene)
		var title=notice._canvas.get_node("Card/Chapter")
		var detail=notice._canvas.get_node("Card/Detail")
		check(title.text.replace("\n","")+"\n"+detail.text==raw,"OTA names "+scene)
		notice._live=true
		notice._ready_for_input=true
		var click:=InputEventMouseButton.new()
		click.button_index=MOUSE_BUTTON_LEFT
		click.pressed=true
		click.position=notice._button.get_global_rect().get_center()
		notice.request_input(click)
		check(notice._live,"OTA press "+scene)
		click.pressed=false
		notice.request_input(click)
		check(not notice._live and receipts.back().native_result==1,"OTA release "+scene)
	check(receipts.size()==data.ROWS.size(),"OTA resolutions")
	print(JSON.stringify({"missing":missing_cases,"ota_notices":receipts.size(),"assertions":passed,"failures":failures,"all_ages_recalls":visible_count,"all_ratings_open_recalls":open_count,"songs":songs,"completed_events":count}))
	host.queue_free()
	await process_frame
	quit(0 if failures.is_empty() else 1)

func _missing_media(g,host) -> void:
	# Replace the relative filename on a deep copy of a verified row only.
	# The authorized originals, catalog and test output directory stay untouched.
	var unique:Dictionary={}
	var multi:Array[Dictionary]=[]
	g._view().only=false
	for item:Dictionary in g._collection():
		if item.variants.size()>1 and multi.is_empty():
			for row:Dictionary in item.variants:multi.append(row.duplicate(true))
		elif item.variants.size()==1 and item.variants[0].label=="ORE07A":
			unique=item.variants[0].duplicate(true)
	check(not unique.is_empty() and multi.size()>=2,"real all-ages missing-media controls")
	if unique.is_empty() or multi.size()<2:return
	var absent:="gallery-catalog/objects/nonexistent-isolated-gallery-test.png"
	var original:String=unique.image.file
	missing_cases.single=original.get_file()
	unique.image.file=absent
	var rows:Array[Dictionary]=[unique]
	var before:Dictionary=host._ui.favorites.duplicate()
	var catalog=g._originals
	g.configure_catalog(rows,catalog.texture_for,g._allowed_card)
	await process_frame
	var tile=g._content.get_node("Card0")
	check(not tile.disabled and tile.accessibility_name.contains("点击重试"),"missing authorized card retry")
	check(not catalog.available(unique,{},"cleared",Callable()) and catalog.entitled(unique,{},"cleared",Callable()),"legacy availability still checks file")
	tile.pressed.emit()
	await process_frame
	var sheet=host.get_node_or_null("SystemSheet")
	check(sheet!=null and sheet.accept.text=="重新载入" and g._viewer._warning.visible,"missing single sheet")
	sheet.resolve()
	await process_frame
	sheet=host.get_node_or_null("SystemSheet")
	check(sheet!=null and g._viewer._warning.visible,"still missing retry")
	unique.image.file=original
	sheet.resolve()
	await process_frame
	check(g._viewer.visible and g._viewer._picture.texture!=null and host.get_node_or_null("SystemSheet")==null,"restore single in place")
	g._leave_view()
	await process_frame
	g._cache.clear()
	unique.image.file=absent
	g._active_mode="personal"
	g._active_profile={}
	g.configure_catalog(rows,catalog.texture_for,g._allowed_card)
	await process_frame
	tile=g._content.get_node("Card0")
	check(tile.disabled and tile.accessibility_name=="未解锁" and g._items[0].variants.is_empty(),"inadmissible absent file stays sealed")
	var hidden:=0
	for row:Dictionary in catalog.rows():
		if row.kind=="cg" and not g._allowed_by_rating(row):
			var inaccessible:Dictionary=row.duplicate(true)
			inaccessible.image.file=absent
			var restricted:Array[Dictionary]=[inaccessible]
			check(g._visible_rows(restricted).is_empty(),"rating removes restricted missing entry")
			hidden+=1
			break
	check(hidden>0,"real restricted control")
	g._active_mode="cleared"
	var file:String=multi[1].image.file
	multi[1].image.file=absent
	g.configure_catalog(multi,catalog.texture_for,g._allowed_card)
	await process_frame
	var main=g._content.get_node("Card0")
	check(main.accessibility_name.contains("部分差分暂不可用") and g._items[0].variants.size()==multi.size(),"missing variant does not collapse numbering")
	main.pressed.emit()
	await process_frame
	var viewer=g._viewer
	viewer._zoom_step(1,Vector2(100,60))
	var pan:Vector2=viewer._pan
	viewer._switch(1)
	await process_frame
	sheet=host.get_node_or_null("SystemSheet")
	check(viewer._variant==1 and viewer._warning.visible and sheet!=null,"second variant retry")
	multi[1].image.file=file
	sheet.resolve()
	await process_frame
	check(viewer.visible and viewer._variant==1 and viewer._zoom==1.25 and viewer._pan==pan and viewer._picture.texture!=null,"recovered variant retains position")
	missing_cases.variants=multi.size()
	missing_cases.variant_file=file.get_file()
	multi[1].image.file=absent
	viewer._show(0,1)
	await process_frame
	sheet=host.get_node_or_null("SystemSheet")
	sheet.dismiss()
	await process_frame
	await process_frame
	check(g._viewer==null and g._content.visible and host._ui.favorites==before,"cancel missing preserves favorite and returns")
	multi[1].image.file=file
	g.configure_catalog(g._visible_rows(catalog.rows()),catalog.texture_for,g._allowed_card)
	await process_frame
