extends SceneTree
# Extended from owner finale's non-shipping route harness, SHA-256 6deb99983c381f06d2a28e93a33c37f24ff9e1649a81243184891988ca0b00f3.
const CHECK_RESTORE := {"g08:ot_s04_28b:stage[0]":"res://media/70/70c1dcd94e0f179f2b1af933fe83134a3d31145df67a0cd95bcde3dc0e6ad149.jpg","g08:ot_s04_27a:stage[36]":"res://media/af/af742b6dbfc84892d425da28782b795ef72b789a745a8ea58296373196f94bdd.jpg","g08:ot_s04_27a:stage[37]":"res://media/70/70c1dcd94e0f179f2b1af933fe83134a3d31145df67a0cd95bcde3dc0e6ad149.jpg","g08:ot_s03_21c:stage[5]":"res://media/af/af742b6dbfc84892d425da28782b795ef72b789a745a8ea58296373196f94bdd.jpg","g08:ot_s03_21c:stage[6]":"res://media/70/70c1dcd94e0f179f2b1af933fe83134a3d31145df67a0cd95bcde3dc0e6ad149.jpg","g08:ot_s04_06l:stage[11]":"res://media/02/02e1517e87ed79097c3c7254e3140f1f62991e57dd229d9b387fd92b74972070.png","g08:ot_s04_06l:stage[12]":"res://media/02/02e1517e87ed79097c3c7254e3140f1f62991e57dd229d9b387fd92b74972070.png","g08:ot_s04_06l:stage[13]":"res://media/bc/bc7bfd17a8fe6cb1dfd586082e07c420c1d035765562f3badd9f6c535a1c1d15.png","g08:ot_s04_06l:stage[16]":"res://media/bc/bc7bfd17a8fe6cb1dfd586082e07c420c1d035765562f3badd9f6c535a1c1d15.png","g08:ot_s04_06l:stage[19]":"res://media/02/02e1517e87ed79097c3c7254e3140f1f62991e57dd229d9b387fd92b74972070.png","g08:ot_s04_06l:stage[20]":"res://media/bc/bc7bfd17a8fe6cb1dfd586082e07c420c1d035765562f3badd9f6c535a1c1d15.png","g08:ot_s04_06l:stage[25]":"res://media/af/af742b6dbfc84892d425da28782b795ef72b789a745a8ea58296373196f94bdd.jpg","g08:ot_s03_22a:stage[26]":"res://media/bf/bf7770f41bd1b431879ebe848798ff0749c832465b5f6c4ef2fd286047c37cd5.png","g08:ot_s01_15b:stage[18]":"res://media/af/af742b6dbfc84892d425da28782b795ef72b789a745a8ea58296373196f94bdd.jpg","g08:ot_s01_15b:stage[19]":"res://media/70/70c1dcd94e0f179f2b1af933fe83134a3d31145df67a0cd95bcde3dc0e6ad149.jpg"}
var matched := {}
var rejected := []

## Open original shipped chapter bookmarks in disposable, isolated player profiles.
## No direct completion calls, injected flags, fabricated receipts or line substitutions.
const Player=preload("res://formal/player.tscn")
const Library=preload("res://formal/ui/ending/library.gd")
const CASES={"asuka":"OT:s01_15b.sob","kyo":"OT:s01_17a.sob","hiyoko":"OT:s02_15c.sob","naru":"OT:s03_21c.sob",
	"ai":"OTR:s03c_19a.tob","kobato":"OT:s04_27a.sob","misaki":"OTV:M09_01",
	"normal":"OT:s04_06l.sob","bad":"OTA:24_5c","previous":"OTA:24_4e","choice_chain":"OTA:24_4b","after":"OTA:24_5b"}
var player
var out:={}
var row:={}
var folder:=OS.get_environment("A1_OUT")
var tag:=""

func _initialize() -> void:call_deferred("_run")
func _save() -> void:
	print("ROUTE ",tag," ",JSON.stringify(row))
	var f:=FileAccess.open(folder.path_join("routes.json"),FileAccess.WRITE)
	if f!=null:
		f.store_string(JSON.stringify(out,"  "))
		f.close()

func _on_present(receipt:Dictionary) -> void:
	var reference: Dictionary = player._reference(player._state)
	var slot_key: String = str(reference.get("step",""))
	if CHECK_RESTORE.has(slot_key):
		var stage = player._presentation._stage
		var requested: String = CHECK_RESTORE[slot_key]
		var scopes: Array = stage._sprite_data.values().duplicate()
		scopes.append(stage._background_data)
		var found := false
		for entry: Dictionary in scopes:
			var asset: Dictionary = entry.get("asset",{})
			if asset.get("files",{}).get("main","")!=requested:
				continue
			var tex: Texture2D = player._presentation._catalog.texture(asset)
			var size: Array = asset.get("geometry",{}).get("raster_size",[])
			if tex != null and size.size()==2 and tex.get_size()==Vector2(size[0],size[1]):
				found=true
		if not found or not receipt.get("ok",false) or receipt.get("status")=="visual_unavailable":
			rejected.append(slot_key)
		else:
			matched[slot_key]=requested
		print("RASTER ",JSON.stringify({"step":slot_key,"request":requested,"stage":found,"status":receipt.get("status")}))
	var args:Dictionary=player._state.get("action",{}).get("args",{})
	if args.get("service") in ["ot-main-reset","otr-23a-close","ot-credits","otr-credits"] or player._state.get("action",{}).get("command")=="system.persist_profile":
		var ot:Dictionary=player._session._state.get("ot",{})
		var flags:Dictionary={}
		for key in Library.Progress.PROOF_FLAGS.get(tag,[])+["892"]:
			flags[key]=ot.get("flags",{}).get(key,null)
		var support:Dictionary={"args":args.get("service","persist"),"trail":ot.get(Library.Progress.TRAIL,{}),
			"flags":flags,"parent":ot.get("parent",{}),"replay":player._session._replay_active(),"native":player._session._otv_source_route,
			"ref":player._reference(player._state),"receipt":receipt.get("status",""),"pending":ot.get("pending",{}).get("operation_id","")}
		row["support"]=row.get("support",[])+[support]
		print("SUPPORT ",JSON.stringify(support))
	if not row.has("ed") or not str(receipt.get("asset_key","")).contains("ED_"):return
	var ed:Dictionary={}
	for k in ["first_frame_ms","texture_submissions","asset_key","use_id","status","state","did_start","released","cancel_input","failure_before_skip","post_movie_site","adapter_id"]:
		if receipt.has(k):ed[k]=receipt[k]
	row.ed.append(ed)
	if row.has("film_started"):row["film_wall_ms"]=Time.get_ticks_msec()-row.film_started
	print("ED RETURN ",Time.get_ticks_msec()," ",JSON.stringify(receipt).substr(0,2000))

func _press() -> void:
	var key:=InputEventKey.new()
	key.keycode=KEY_ENTER
	key.pressed=true
	player._input(key)
	key.pressed=false
	player._input(key)

func _more(completion) -> void:
	if tag=="previous":
		var focus:=root.gui_get_focus_owner()
		if not (focus is Button and focus.text=="上一个选择"):
			row["choice_button"]="missing focus"
			row.ok=false
			return
		focus.pressed.emit()
		for i in 12:await process_frame
		var screen=player._navigation._flow_screen
		var snap:={"page":screen._active_page,"section":screen._section_id,"mode":screen._sheets.mode,"visible":screen._sheets.visible,"rows":[]}
		if screen._canvas._slots.has(screen._canvas.cursor):
			snap["node"]=screen._canvas._slots[screen._canvas.cursor].data.get("node_id","")
		for n in screen._sheets._list.get_children():
			if n is Button and n.get_meta("menu_id","")=="OTA:24_4e@ota:24_4e:1854":snap.rows.append(n.get_meta("option_id",""))
		row["choice_button"]=snap
		row.ok=row.ok and snap.get("node","")=="OTA:24_4e" and snap.page=="prelude" and snap.section=="OTA:24_1a" and snap.mode=="Branch" and snap.visible and "row-2" in snap.rows
		player._close_overlay()
	if tag=="kyo":
		var g=player._ui.gallery
		var nav=player._navigation
		var audio:={"history":nav.history_size(),"saved":false}
		for i in range(nav.history_size()-1,-1,-1):
			var entry:Dictionary=nav._age_log_row(i,false)
			if not entry.has("id") or str(entry.get("favorite_key","")).is_empty():continue
			if g._resolve_voice({"row_id":entry.id,"prelude":false}).is_empty():continue
			audio["saved"]=player._ui._progress_favorites.toggle(entry.favorite_key)
			break
		completion._gallery("shelf","kyo")
		for i in 4:await process_frame
		audio["shelf"]=g._shelf
		g._tab_click("music")
		for i in 4:await process_frame
		audio["music_count"]=g._sound._rows.size()
		if audio.music_count>0:
			g._sound._choose(0)
			await process_frame
			audio["music_playing"]=g._sound._active()
			audio["music_bus"]=g._sound._player.bus
			g._sound._choose(0)
			audio["music_paused"]=g._sound._player.stream_paused
			g._sound._star(0)
			audio["music_favorite"]=g._favorite(g._sound._rows[0].id)
			g._only_favorites()
			audio["filtered"]=g._sound._rows.size()
		g._tab_click("voice")
		for i in 500:
			await process_frame
			if g._voices_ready:break
		audio["voices"]=g._sound._rows.size()
		if audio.voices==1:
			g._sound._playlist()
			await process_frame
			audio["voice_playing"]=g._sound._active()
			audio["voice_bus"]=g._sound._player.bus
			g._sound._star(0)
			audio["removed"]=g._sound._rows.is_empty()
		row["audio"]=audio
		row.ok=row.ok and audio.saved and audio.shelf=="kyo" and audio.get("music_playing",false) and audio.music_paused and audio.music_favorite and audio.filtered==1 and audio.get("voice_playing",false) and audio.removed
		player._close_overlay()

func _run() -> void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/runtime/light/"):
		quit(5)
		return
	if not folder.replace("\\","/").contains("/翼重制攻坚-20261212/runtime/routes-"):
		quit(5)
		return
	var timer:=Time.get_ticks_msec()
	player=Player.instantiate()
	root.add_child(player)
	current_scene=player
	if not player.has_method("_begin_product"):
		quit(7)
		return
	while not player._title_data_initialized and Time.get_ticks_msec()-timer<60000:await process_frame
	print("PLAYER READY ",player._available," MODE ",player.Storage.active_mode()," CREDITS ",player._credits_mode)
	if not player._available:
		quit(6)
		return
	if not player._ensure_full_presentation():
		quit(7)
		return
	player.presentation_completed.connect(_on_present)
	Engine.time_scale=1.0 if OS.get_environment("A1_SKIP")=="natural" else 12.0
	Engine.max_fps=144
	var selector:=OS.get_environment("A1_ROUTES")
	var chain:=OS.get_environment("A1_CHAIN")
	var order:Array=CASES.keys() if chain.is_empty() or OS.get_environment("A1_SKIP")=="segment" else ["misaki","asuka","kyo","hiyoko","naru","ai","kobato"]
	if OS.get_environment("A1_SKIP")=="fault":order=["asuka","kyo","kyo","normal","bad","after"]
	for name_tag:String in order:
		if not selector.is_empty() and not name_tag in selector.split(","):continue
		tag=name_tag
		var id:String=chain if tag=="misaki" and not chain.is_empty() else CASES[tag]
		var sel:Dictionary=player._session.cleared_chapter_selection(id,"cleared")
		row={"requested":id,"offer":sel.get("kind",""),"ok":false,"walk":[],"ed":[],"lines":0}
		var repeat:=out.has(tag)
		out[tag+"_again" if repeat else tag]=row
		row["initial_unlocked"]=Library.unlocked(player._session.profile(),player.Storage.active_mode())
		if sel.get("available")!=true or sel.get("kind")!="bookmark":
			_save()
			continue
		var bm:Dictionary=sel.bookmark
		row["probe"]={"cursor":bm.runtime.reference,"valid":player._valid_bookmark(bm),
			"session":player._session.validate_snapshot(bm.runtime),"stage":player._presentation.is_valid_snapshot(bm.presentation),
			"stage_entry":player._presentation.stage_entry_validate_snapshot(bm.runtime,bm.presentation),
			"age":player.all_ages_enabled(),"age_ref":player.age_reference_locked(bm.runtime.reference),
			"age_stage":player._age_rating.stage_has_protected_asset(bm.presentation.get("stage",{}))}
		var accepted:Dictionary=player._restore_cleared_chapter(sel,false)
		row["accepted"]=accepted.get("ok",false)
		if not row.accepted:
			row["error"]=accepted.get("message","")
			row["age_refusal"]=player._age_resume_blocked
			_save()
			continue
		var prev:=""
		var last:=Time.get_ticks_msec()
		var started:=last
		var skip_done:=false
		var mode:=OS.get_environment("A1_SKIP")
		if mode=="fault":mode="retry" if tag=="asuka" else "refuse" if tag=="kyo" and not repeat else "early"
		row["speed"]=Engine.time_scale
		row["mode"]=mode
		var affected:=Library.film(tag)
		var normal_path:String=affected.get("file","")
		if tag in Library.PEOPLE and mode in ["retry","refuse"]:
			affected["file"]="ending-r12/_absent-test-only.mp4"
		var ticks:=0
		while Time.get_ticks_msec()-started<(4800000 if tag=="misaki" else 550000):
			var state:Dictionary=player._state
			var ref:Dictionary=player._reference(state)
			var scene:String=player._node_id(ref)
			var signature:=scene+":"+str(ref.get("step",""))+":"+str(state.get("kind",""))
			if signature!=prev:
				if not row.ed.is_empty() and row.get("lines_after_ed",0)<3:print("NEXT ",signature," ",state.get("reason","")," ",Time.get_ticks_msec())
				if row.walk.is_empty() or row.walk.back()!=scene:
					row.walk.append(scene)
					print("BEGIN ",scene," ",Time.get_ticks_msec()," ",row.lines," source_route=",player._session._otv_source_route)
				if mode=="segment" and tag=="misaki" and scene=="OTV:M01_02" and state.get("kind")=="line":
					row["source_route"]=player._session._otv_source_route
					row["otv_read"]=player._session.profile().get("otv_read_bank",{}).keys()
					row.ok=row.source_route and ("418" in row.otv_read) and "OTV:S01_14J2" in row.walk and "OTV:M01_01" in row.walk
					break
				if state.get("kind")=="line":
					row.lines+=1
					if not row.ed.is_empty():row["lines_after_ed"]=row.get("lines_after_ed",0)+1
				last=Time.get_ticks_msec()
				prev=signature
			if player._h12_chapter.visible:
				row["chapter_prompts"]=row.get("chapter_prompts",0)+1
				_press()
			elif player._completion._film!=null:
				if mode=="natural":
					last=Time.get_ticks_msec()
					if not row.has("film_started"):row["film_started"]=last
				if mode!="natural" and not skip_done and player._completion._film._decoder.active() and (mode=="early" or player._completion._film._decoder._started or Time.get_ticks_msec()-player._completion._film._started>2800):
					print("ED SKIP ",Time.get_ticks_msec())
					player._completion._film._skip()
					skip_done=true
				if player._completion._film!=null and player._completion._film._failed:
					if mode=="retry" and not row.has("retried"):
						row["retried"]=true
						affected["file"]=normal_path
						var retry:Button
						for node:Node in player._completion._film._bar.get_children():
							if node is Button and node.text=="重试":retry=node
						if retry==null:
							row["film_failed"]=true
							break
						retry.pressed.emit()
					elif mode=="refuse":
						row["confirmed_skip"]=true
						player._completion._film._decide(false)
					else:
						row["film_failed"]=true
						player._completion._film._decide(false)
			elif player._completion._photo!=null:
				var completion=player._completion
				row["last"]=ref
				row["terminal"]=completion._terminal
				row["seen"]=player._session.profile().get(Library.SEEN,{}).keys()
				row["bank"]=player._session.profile().get(Library.BRANCH,{}).keys()
				row["stamp"]=completion._stamp
				row["main_return"]=player._session.completed_main_route()
				if tag=="misaki":
					var p:Dictionary=player._session.profile()
					row["otv_read"]=p.get("otv_read_bank",{}).keys()
					row["otv_clear"]=p.get("otv_misaki_clear",false)
				row["choice_target"]=completion._return_menu.get("runtime",{}).get("reference",{})
				row["original_title"]=state.get("title_plan",{})
				row["title"]=completion._heading
				row["unlocked"]=Library.unlocked(player._session.profile(),player.Storage.active_mode())
				row["first_seven"]=completion._grand
				await process_frame
				if not completion._photo.frozen:_press()
				_press()
				await process_frame
				if completion._photo!=null and completion._photo._key=="all":
					if not completion._photo.frozen:_press()
					_press()
					await process_frame
				row["result_page"]=is_instance_valid(completion._page)
				var movie_ok:=true
				if tag in Library.PEOPLE:
					movie_ok=row.ed.size()==1 and row.ed[0].get("asset_key")==Library.film(tag).key and not row.has("film_failed") and row.get("lines_after_ed",0)>0
				if tag in ["previous","choice_chain"]:
					row.ok=row.stamp=="bad" and row.choice_target.get("scene")=="24_4e" and row.result_page
				else:row.ok=row.stamp==tag and row.result_page and movie_ok
				if repeat:row.ok=row.ok and not row.first_seven and row.unlocked==row.initial_unlocked and tag in row.initial_unlocked
				if mode=="natural":row.ok=row.ok and row.ed[0].get("state")=="ended" and tag in row.seen
				if mode=="retry":row.ok=row.ok and row.has("retried") and row.ed[0].get("did_start")==true
				if mode=="refuse":row.ok=row.ok and row.has("confirmed_skip") and row.ed[0].has("failure_before_skip") and tag not in row.seen
				if row.ok and tag in ["kyo","previous"] and mode in ["","segment"]:await _more(completion)
				if not chain.is_empty() and mode!="segment":
					row.ok=row.ok and row.first_seven==(row.unlocked.size()==7)
				break
			elif state.get("kind") in ["line","age_intermission"]:
				player._advance()
			elif state.get("kind")=="choice" and tag in ["previous","choice_chain"]:
				if not scene.begins_with("OTA:24_4"):
					row["stop"]=signature
					break
				row["choices"]=row.get("choices",[])+[scene+" row-2"]
				player._choose("row-2")
			elif state.get("kind") in ["blocked","title","choice","end"] or not player._playing:
				row["stop"]=signature
				row["reason"]=state.get("reason","")
				break
			if Time.get_ticks_msec()-last>24000:
				row["timeout"]=signature
				row["reason"]=player._state.get("reason","")
				row["new_kind"]=player._state.get("kind","")
				row["token"]=player._action_token
				row["activity"]=[player._completion._film!=null,player._completion._photo!=null,player._playing,player._presentation._movie.active()]
				break
			ticks+=1
			if state.get("kind")!="line" or ticks%4==0:await process_frame
		if not normal_path.is_empty():affected["file"]=normal_path
		row["ms"]=Time.get_ticks_msec()-started
		player._flow_route_page=""
		player._show_title()
		_save()
		if not chain.is_empty() and not row.ok and mode!="segment":break
		await process_frame
	print("RESULT ",JSON.stringify({"errors":rejected,"actual":matched.size(),"expected":CHECK_RESTORE.size(),"routes":out.keys()}))
	quit(0 if out.values().all(func(r):return r.ok) and rejected.is_empty() and matched.size()==CHECK_RESTORE.size() else 1)
