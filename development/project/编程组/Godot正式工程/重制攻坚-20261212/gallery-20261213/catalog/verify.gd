extends SceneTree
## Headless-only integration probe. Uses real title domain switching, menu controls and Player.
const Player = preload("res://formal/player.tscn")
const Table = preload("res://formal/ot_gallery_replay_table.gd")
const Paths = preload("res://formal/data_paths.gd")
const CODA := "recall:OT:s03_24.sob"
var p
var g
var checks := {}
var failed := []
var play := {}
var receipt := {}
var started := 0

func _initialize() -> void:
	call_deferred("_run")

func test(key:String, ok:bool) -> bool:
	checks[key] = ok
	if not ok:
		failed.append(key)
		print("CHECK FAILED ",key)
	return ok

func finish() -> void:
	print("CATALOG ",JSON.stringify({"checks":checks,"failures":failed,"play":play}))
	if p!=null:
		p.queue_free()
		await process_frame
		await process_frame
	quit(0 if failed.is_empty() else 9)

func switch(mode:String) -> bool:
	if p._overlay!=null:p._close_overlay()
	await process_frame
	var until:=Time.get_ticks_msec()+25000
	p.request_progress_mode(mode)
	while p._progress_modes.busy and Time.get_ticks_msec()<until:await process_frame
	await process_frame
	return test("mode_"+mode,p.Storage.active_mode()==mode and not p._progress_modes.busy)

func control_at(x:float,y:float):
	for child in g._content.get_children():
		if child is Button and child.visible and not child.is_queued_for_deletion() and child.get_rect().has_point(Vector2(x,y)):
			return child
	return null

func card(i:int):
	return control_at(192+315*(i%3),245+230*floori(i/3.))

func album() -> void:
	p._open_overlay(g)
	g._tab_click("recall")
	await process_frame

func _run() -> void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/E5/catalog/light/"):
		quit(6)
		return
	Engine.max_fps=160
	started=Time.get_ticks_msec()
	p=Player.instantiate()
	root.add_child(p)
	current_scene=p
	while not p._title_data_initialized and Time.get_ticks_msec()-started<60000:await process_frame
	if not test("ready",p._available and p._title_data_initialized and p._ensure_full_presentation()):
		await finish()
		return
	g=p._ui.gallery
	p.presentation_completed.connect(_presented)
	if p.Storage.active_mode()!="personal" and not await switch("personal"):
		await finish()
		return
	p.request_age_mode(false)
	await album()
	test("new_personal_locked",g._items.size()==27 and g._items.all(func(e):return e.variants.is_empty()) and g.recall_entry(CODA).is_empty())
	g._step_page(2)
	var locked=card(8)
	test("lock_hides_image_title",locked!=null and locked.accessibility_name=="未解锁" and not locked.has_node("Crop") and g._cache.is_empty())
	test("personal_no_gate",p._session.profile().get("ot_flags",{}).get("681",0)==0)
	p._start_gallery_recall(CODA)
	test("locked_direct",not p._playing and not p._gallery_recall.active())
	if not await switch("cleared"):
		await finish()
		return
	await album()
	var raw:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(Paths.root().path_join("gallery-catalog/index.json")))
	var old:=true
	for i in raw.recalls.size():
		old=old and g._items[i].id==raw.recalls[i].id and g._originals.recall(g._items[i].id)==raw.recalls[i]
	test("old_26_unchanged",raw.recalls.size()==26 and old)
	if not test("three_pages",g._items.size()==27 and g.PAGE_SIZE==9 and g._items.back().id==CODA and g._items.all(func(e):return e.variants.size()==1)):
		await finish()
		return
	if not test("prepared",p._session._prepare()):
		await finish()
		return
	var profile:Dictionary=p._session.profile()
	for slot:Dictionary in Table.TABLE:
		var id:String="recall:OT:"+str(slot.scene)
		var row:Dictionary=g.recall_entry(id)
		var enabled:=false
		for offer:Dictionary in p._session._ot_host.gallery_replay_slots(profile,slot.page,7):
			if offer.index==slot.index and offer.enabled and offer.H699_action==slot.H699_action:enabled=true
		test("slot_"+str(slot.scene),enabled and row.title_gate.size()==3 and row.title_gate[0]==slot.page and row.title_gate[1]==slot.index and row.title_gate[2]==slot.H699_action and row.gates.size()==1 and row.gates[0][0]=="ot_flags" and row.gates[0][1]==slot.G_flag and row.start==slot.entry.entry_pc and row.return_site==slot.return.ret_pc and row.first_line==slot.entry.first_line and g._originals.texture_for(row)!=null)
	var coda:Dictionary=g.recall_entry(CODA)
	var good:=true
	# Isolated predicate inputs only. No generated profile is loaded into the game.
	for value in [0,-1,"1",true,1.5,4294967296,null]:
		good=good and not g._originals.available(coda,{"ot_flags":{"681":value}},"personal",func(_v):return true)
	test("invalid_flags_rejected",good)
	test("personal_real_gate",g._originals.available(coda,profile,"personal",Callable()))
	test("common_filter",coda.label=="奈落往事" and coda.routes==["common"])
	control_at(1120,218+8*642./9.).pressed.emit()
	test("other_card",g._items.size()==2 and g._items[1].id==CODA and card(1).accessibility_name=="奈落往事")
	control_at(1120,218+5*642./9.).pressed.emit()
	test("not_exclusive",g._items.size()==4 and g._items.all(func(e):return e.id!=CODA))
	control_at(1120,218+0*642./9.).pressed.emit()
	g._step_page(1)
	g._step_page(1)
	g._step_page(1)
	test("last_card",g._view().page==2 and card(8).has_node("Crop/Image"))
	g._toggle(CODA)
	g._only_favorites()
	test("favorite",g._items.size()==1 and g._view().page==0 and g._items.front().id==CODA)
	test("age_on",p.request_age_mode(true) and g._items.is_empty() and g.recall_entry(CODA).is_empty() and not p.age_chapter_locked("OT:s03_24.sob"))
	g._only_favorites()
	test("all_ages_empty",g._items.is_empty() and g._cache.is_empty())
	p._start_gallery_recall(CODA)
	test("age_direct",not p._playing and not p._gallery_recall.active())
	test("age_off",p.request_age_mode(false) and g._items.size()==27 and g._favorite(CODA))
	g._step_page(2)
	Engine.time_scale=12.0
	print("UI CHECKS ",checks.size()," failed ",failed)
	var order:Array=[13]
	if "--full" in OS.get_cmdline_user_args():order.append_array(range(13))
	for index:int in order:
		if not await replay(index):break
	if not p._playing and g.visible:
		g._toggle(CODA)
		test("unfavorite",not g._favorite(CODA))
		if await switch("personal"):
			await album()
			test("personal_still_locked",g._items.size()==27 and g._items.all(func(e):return e.variants.is_empty()) and g.recall_entry(CODA).is_empty() and not g._favorite(CODA))
	await finish()

func _presented(data:Dictionary) -> void:
	var args:Dictionary=p._state.get("action",{}).get("args",{})
	if args.get("service")=="ot-gallery-replay-return":
		receipt={"status":data.get("status"),"args":args}

func replay(index:int) -> bool:
	var slot:Dictionary=Table.TABLE[index]
	var id:String="recall:OT:"+slot.scene
	var number:=26 if index==13 else index
	var page:=floori(number/9.)
	g._step_page(page-int(g._view().page))
	var tile=card(number%9)
	var before:Dictionary=p._session.profile().duplicate(true)
	receipt={}
	tile.pressed.emit()
	var sheet=p.get_node_or_null("SystemSheet")
	if not test("sheet_"+slot.scene,sheet!=null and sheet.accept.text=="开始回想"):return false
	sheet.accept.pressed.emit()
	await process_frame
	var opened:=Time.get_ticks_msec()
	var lines:=[]
	var scenes:=[]
	var last:=""
	var stats:={"slot":[slot.page,slot.index,slot.H699_action]}
	play[slot.scene]=stats
	while p._playing and Time.get_ticks_msec()-opened<120000:
		var state:Dictionary=p._state
		var ref:Dictionary=p._reference(state)
		if ref.get("scene","")!="" and not ref.scene in scenes:scenes.append(ref.scene)
		if state.get("kind")=="line":
			if last!=str(ref.get("step")):
				last=ref.step
				lines.append(last)
			p._advance()
		elif state.get("kind") in ["blocked","end","choice","gallery"]:
			stats["reason"]=state.get("reason",state.get("kind"))
			break
		await process_frame
	for i in 4:await process_frame
	stats.merge({"lines":lines.size(),"scenes":scenes,"first":lines.front() if lines else null,"last":last,"ms":Time.get_ticks_msec()-opened,"receipt":receipt,"profile_equal":before==p._session.profile(),"active":p._gallery_recall.active(),"kind":p._state.get("kind"),"filter":g._view().filter,"page":g._view().page,"picked":g._view().get("picked"),"tab":g._tab})
	print("RETURN ",slot.scene," ",JSON.stringify(stats))
	return test("play_"+slot.scene,not p._playing and g.visible and p._overlay==g and not stats.active and stats.scenes==[slot.scene] and stats.first==slot.entry.first_line and stats.last==slot.return.last_line and stats.profile_equal and stats.filter=="all" and stats.tab=="recall" and stats.page==page and stats.picked==id and not receipt.is_empty())
