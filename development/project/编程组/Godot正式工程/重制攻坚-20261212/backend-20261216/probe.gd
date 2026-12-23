extends Node
var out=OS.get_environment("BACKEND_OUTPUT").replace("\\","/").simplify_path()
var mode=OS.get_environment("BACKEND_CASE")
var events
var p
var title
var last_audio=""
var last_step=""
var last_movie=""
func mark(tag,data={}):
	data.merge({"event":tag,"ms":Time.get_ticks_msec(),"frame":Engine.get_process_frames()})
	events.store_line(JSON.stringify(data))
	events.flush()

func _enter_tree():
	var user=OS.get_user_data_dir().replace("\\","/").simplify_path()
	if "/翼重制后端-20261216/exec/" not in out or user!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(9)
		return
	events=FileAccess.open(out.path_join("events.jsonl"),FileAccess.WRITE)
	mark("boot",{"user":user,"audio":AudioServer.get_driver_name()})
	get_tree().node_added.connect(added)
	RenderingServer.frame_post_draw.connect(drawn)
	run.call_deferred()

func added(n):
	if n.scene_file_path=="res://formal/title_startup.tscn":
		title=n.get_node("Title")
	if n.scene_file_path=="res://formal/player.tscn":
		p=n
		n.presentation_completed.connect(receipt)

func receipt(r):
	if r.get("status")!="original_visual_applied":
		mark("receipt",{"at":step(),"status":r.get("status"),"ok":r.get("ok"),"reason":r.get("reason")})
		sound(p._presentation)

func click(xy,button=MOUSE_BUTTON_LEFT):
	var motion=InputEventMouseMotion.new()
	motion.position=xy
	motion.global_position=xy
	get_tree().root.push_input(motion,true)
	for down in [true,false]:
		var e=InputEventMouseButton.new()
		e.position=xy
		e.global_position=xy
		e.button_index=button
		e.pressed=down
		get_tree().root.push_input(e,true)

func step():
	if not is_instance_valid(p):return ""
	var ref=p._reference(p._state)
	return str(ref.get("scene",""))+"/"+str(ref.get("step",""))

func wait_ms(ms):
	await get_tree().create_timer(ms*.001).timeout

func sound(display):
	if not display:return
	var tracks={}
	for k in display._audio:
		var a=display._audio[k]
		tracks[k]=[display._audio_paths.get(k,""),a.playing,a.stream_paused,a.bus]
	var m=display._movie
	if m and m._bgm and m._bgm.stream:
		tracks["movie"]=[m._bgm.stream.get_length(),m._bgm.playing,m._bgm.stream_paused,m._bgm.bus,m._op_mode]
	if str(tracks)!=last_audio:
		last_audio=str(tracks)
		mark("tracks",{"at":step(),"tracks":tracks})

func drawn():
	if (Time.get_ticks_msec()>22000 and not is_instance_valid(p) and not mode.begins_with("personal")) or Time.get_ticks_msec()>520000:
		get_tree().quit(3)
		return
	if not is_instance_valid(title) or not title.is_node_ready():return
	var holder=title.get_parent()
	if not holder:return
	var d=holder._opening._presentation if holder.has_method("_try_opening") else holder._presentation
	sound(d)
	if is_instance_valid(p) and p.is_node_ready():
		var s=step()+" "+str(p._state.get("kind"))
		if s!=last_step:
			last_step=s
			mark("step",{"at":s,"reason":p._state.get("reason"),"log":p._navigation.history_size()})

func frame(name):
	await RenderingServer.frame_post_draw
	var im=get_tree().root.get_texture().get_image()
	var ok=im.save_png(out.path_join(name+".png"))
	var data={"at":step(),"size":str(im.get_size()),"saved":ok}
	if is_instance_valid(p):
		var state=p._presentation._stage.snapshot()
		data.merge({"whole":p._session._whole_upgrade_live,"history":p._session._whole_upgrade_history,"admitted":p._presentation._whole_upgrade_admitted,"plan":p._session._whole_upgrade_visit,"owner":p._presentation._opening_started})
		data.merge({"stage":state.keys(),"scope":state.get("ot_stage_scope"),"bg":state.get("background",{}).get("asset",{}).get("path"),"chapter":state.get("chapter01",{}).keys(),"approx":state.get("ot_approx_stage",{}).keys(),"log":p._navigation.history_size(),"modal":p._overlay!=null,"text":p._message.text.sha256_text(),"visible":p._dialogue.is_visible_in_tree(),"kind":p._state.get("kind")})
		var f=FileAccess.open(out.path_join(name+".json"),FileAccess.WRITE)
		f.store_string(JSON.stringify(state,"  "))
		f.close()
	mark(name,data)

func run():
	while not is_instance_valid(title) or not title.is_node_ready():await get_tree().process_frame
	while title.startup_notice_active():await get_tree().process_frame
	if mode!="personal-early":
		while not is_instance_valid(p) or not p.is_node_ready() or not p._title_data_initialized:await get_tree().process_frame
		await wait_ms(260)
	if mode in ["titleflow","titlelong","audit","personal-j1","inspect","owners","previous","bankprev","preludes","priorlong","domain","personal-align","legacy","poses","released","personal-pose","personal-pulse","personal-quick","navigation","integrity","independent","strips","damaged","recover","single"]:
		await title_case()
		get_tree().quit()
		return
	var start=title.get_node("Artwork/Menu/Button1")
	mark("start",{"early":title.get_parent().has_method("_try_opening")})
	click(start.get_global_transform_with_canvas()*(start.size*.5))
	var skip=0
	var poem=false
	while not is_instance_valid(p) or p._state.get("kind")!="line":
		var holder=title.get_parent()
		var d=holder._opening._presentation if holder.has_method("_try_opening") else holder._presentation
		if d and d.movie_active() and Time.get_ticks_msec()-skip>650:
			if d._movie._op_mode and not poem:
				if not d._movie._op_wait_live:
					await get_tree().process_frame
					continue
				poem=true
				await wait_ms(500)
				await frame("poem")
			click(Vector2(420,360),MOUSE_BUTTON_RIGHT)
			skip=Time.get_ticks_msec()
		await get_tree().process_frame
	await wait_ms(900)
	await frame("body")
	var n=p._navigation
	if mode in ["cross","natural","bank","personal-early","saveload","long","banklong","loglong","flowhead","flowlong"]:
		await sequence()
		get_tree().quit()
		return
	while n.history_size()<6:
		p._advance()
		await wait_ms(120)
	await wait_ms(500)
	await frame("before")
	p._open_navigation(false)
	await wait_ms(430)
	var row=n._history.log_row_id(1)
	n._choose_line(row)
	await wait_ms(170)
	mark("confirm",{"row":row,"yes":n.has_confirmation()})
	n._confirm_jump()
	await wait_ms(950)
	await frame("after")
	for i in 5:
		p._advance()
		await wait_ms(180)
	await frame("advanced")
	get_tree().quit()


func advance_until(want,limit=145):
	for i in limit:
		if step().ends_with(want) and p._state.get("kind")=="line":
			if p._message.visible_characters>=0:p._advance()
			await wait_ms(620)
			return
		if p._h12_chapter.visible:
			p._h12_chapter.release()
		elif p._state.get("kind")=="blocked" or p._overlay!=null or p._state.get("kind")=="choice":
			break
		elif p._state.get("kind")=="line":
			p._advance()
		await get_tree().process_frame
	mark("miss",{"want":want,"at":step()})

func flow(target):
	var n=p._navigation
	if p._playing:p._open_navigation(true)
	else:p._open_title_flow("common")
	await wait_ms(240)
	if n.cleared_catalog_available():n.set_cleared_catalog_expanded(true)
	var slot=n._catalog_slot(target) if n.cleared_catalog_available() else n._history.route_slot(target)
	n._choose_slot(slot)
	await wait_ms(130)
	mark("flow",{"node":target,"can_jump":slot.get("can_jump"),"confirm":n.has_confirmation(),"pending":n._pending_chapter,"locked":slot.get("locked")})
	n._confirm_jump()
	await wait_ms(820)

func log_jump(want):
	var n=p._navigation
	p._open_navigation(false)
	await wait_ms(350)
	for i in n.history_size():
		var row=n._history.log_row_id(i)
		if want in row:
			n._choose_line(row)
			await wait_ms(160)
			mark("log",{"row":row,"yes":n.has_confirmation()})
			n._confirm_jump()
			await wait_ms(760)
			return
	mark("missing row",{"want":want})
	p._close_overlay()

func sequence():
	if mode=="bank" or mode in ["cross","banklong"]:
		await flow("OT:s01_02a.sob")
	else:
		await advance_until("s01_02a.sob/line-10",850)
	await frame("head")
	if mode=="flowhead":
		await flow("OT:s01_02a.sob")
		await frame("flowEarly")
	if mode=="saveload":
		await save_rewind()
		return
	await advance_until("s01_02a.sob/line-79",620)
	await frame("normal79")
	await advance_until("s01_02a.sob/line-83")
	await frame("normal83")
	if mode in ["long","banklong"]:
		await long_run("linear")
		await log_jump('s01_02a.sob","line-889"')
		await frame("jump889")
		await advance_until("s01_02a.sob/line-895",150)
		await frame("jump895")
		return
	await log_jump('s01_02a.sob","line-14"')
	await frame("log14")
	await advance_until("s01_02a.sob/line-79",620)
	await frame("log79")
	await advance_until("s01_02a.sob/line-83")
	await frame("log83")
	if mode=="loglong":
		await long_run("log")
		return
	await flow("OT:s01_02a.sob")
	await frame("flow10")
	await advance_until("s01_02a.sob/line-79",620)
	await frame("flow79")
	if mode=="flowlong":
		await long_run("flow")

func long_run(label):
	await advance_until("s01_02a.sob/line-889",6000)
	await frame(label+"889")
	await advance_until("s01_02a.sob/line-895",210)
	await frame(label+"895")


func save_rewind():
	await advance_until("s01_02a.sob/line-14")
	mark("save",p.request_quick_storage("save"))
	await advance_until("s01_02a.sob/line-83",700)
	await frame("beforeSaveLoad")
	mark("load",p.request_quick_storage("load"))
	await wait_ms(450)
	await frame("load14")
	await advance_until("s01_02a.sob/line-83",700)
	await frame("load83")
	mark("save2",p.request_quick_storage("save"))
	await advance_until("s01_02a.sob/line-95",400)
	await frame("normal95")
	mark("load2",p.request_quick_storage("load"))
	await wait_ms(450)
	await frame("load83b")
	await advance_until("s01_02a.sob/line-95",400)
	await frame("load95")

func title_case():
	await frame("title")
	if mode=="single":
		await single_removal()
		return
	if mode=="damaged":
		await load_slot_at("oldHead","auto-02")
		await advance_until("s01_02a.sob/line-83",750)
		await log_jump('s01_02a.sob","line-14"')
		await advance_until("s01_02a.sob/line-95",750)
		await frame("damaged95")
		save_slot_at("damaged95",p.Storage.slot_key(1))
		return
	if mode=="recover":
		await load_slot_at("frozen95",p.Storage.slot_key(1))
		await flow("OT:s01_02a.sob")
		await advance_until("s01_02a.sob/line-95",750)
		await frame("recovered95")
		if not p._session._whole_upgrade_live:
			if p._overlay==p._navigation:p._close_overlay()
			await wait_ms(340)
			await load_slot_at("goodAuto","auto-02")
			await advance_until("s01_02a.sob/line-95",3800)
			await frame("restart95")
		return
	if mode=="navigation":
		await test_navigation()
		return
	if mode=="integrity":
		await integrity()
		return
	if mode in ["poses","released","independent","strips"]:
		await pose_matrix()
		return
	if mode in ["personal-pose","personal-pulse","personal-quick"]:
		await check_midpoint()
		return
	if mode=="domain":
		await domain()
		return
	if mode=="personal-align":
		await align()
		return
	if mode=="legacy":
		await legacy()
		return
	if mode=="preludes":
		await preludes()
		return
	if mode in ["previous","bankprev","priorlong"]:
		await flow("OT:s01_01a.sob")
		await frame("first13")
		if mode in ["previous","priorlong"]:
			mark("save",p.request_quick_storage("save"))
			await advance_until("s01_01a.sob/line-19")
			mark("load",p.request_quick_storage("load"))
			await frame("load13")
		await advance_until("s01_02a.sob/line-79",1000)
		await frame("after79")
		if mode=="priorlong":await long_run("after")
		return
	if mode=="inspect":
		await inspect()
		return
	if mode=="owners":
		await owners()
		return
	if mode=="audit":
		await audit()
		return
	if mode=="personal-j1":
		var loaded=p._restore_slot("quick-02",p._read_slot("quick-02"))
		mark("j1",{"loaded":loaded,"note":p._slot_note.text})
		if not loaded:return
		await wait_ms(650)
		await frame("j1Read")
		await log_jump('s01_02a.sob","line-889"')
		await frame("j1Jump")
		await advance_until("s01_02a.sob/line-895",210)
		await frame("j1Resume")
		return
	await flow("OT:s01_02a.sob")
	await frame("titleHead")
	await advance_until("s01_02a.sob/line-83",700)
	await frame("title83")
	await flow("OT:s01_02a.sob")
	await frame("flowRevisit")
	await advance_until("s01_02a.sob/line-83",700)
	await frame("revisit83")
	if mode=="titlelong":
		await long_run("revisit")
		await log_jump('s01_02a.sob","line-889"')
		await frame("jump889")
		await advance_until("s01_02a.sob/line-895",210)
		await frame("jump895")
		await single_removal()


# Extend chapters/probe_chapters.gd to collect the visual restore contract
# for each sealed bookmark in the actual release, on the same private desktop.
func audit():
	if not p._ensure_full_presentation():
		get_tree().quit(4)
		return
	var dir=p._session.cleared_chapter_rows("cleared")
	var unique={}
	var issues={}
	var kinds={}
	var counts={}
	for entry in dir:
		var id=entry.id
		if unique.has(id):continue
		unique[id]=true
		var kind=entry.get("kind","")
		kinds[kind]=kinds.get(kind,0)+1
		if kind not in ["bookmark","prelude_checkpoint"]:continue
		var row=p._session.cleared_chapter_selection(id,"cleared")
		if not row.get("available",false):
			issues[id]="selection"
			continue
		if kind=="prelude_checkpoint":
			if row.get("prelude_checkpoint",{}).is_empty():issues[id]="prelude"
			continue
		if not row.has("bookmark") or not p._valid_bookmark(row.bookmark):
			issues[id]="invalid"
			continue
		var bm=row.bookmark
		var rt=bm.runtime
		var stage=bm.presentation.stage
		var ref=rt.reference
		var failure=p._presentation.preflight_ot_picture_restore(rt,bm.presentation)
		if not failure.is_empty():issues[id]="preflight"
		var marker=rt.get("whole_upgrade_visit_v1",{})
		var state="basic"
		if not marker.is_empty():
			var plan=p._session._cues.plan_for_marker(marker)
			var plan_name="independent" if plan==p._session._cues.whole_plan else "opening" if plan==p._session._cues.opening_plan else "inherited"
			var replay=p._session.flow_entry_replay(rt,p._saved_opening_owner(rt))
			var scope=stage.get("ot_stage_scope",{})
			state=plan_name+"-"+str(rt.event.get("kind","entry"))+"-"+str(rt.get("whole_upgrade_live"))
			mark("binding",{"id":id,"plan":plan_name,"state":state,"entry_pending":rt.entry_pending,"replay":not replay.is_empty(),"step":ref.step,"stage":scope.get("scene"),"origin":rt.resume.get("origin"),"owner":stage.has("ot_approx_stage"),"age":p.age_chapter_locked(id)})
		counts[state]=counts.get(state,0)+1
		if unique.size()%20==0:
			mark("progress",{"count":unique.size()})
			await get_tree().process_frame
	mark("summary",{"kinds":kinds,"counts":counts,"issues":issues,"unique":unique.size(),"rows":dir.size()})


func inspect():
	await flow("OT:s01_02a.sob")
	var rows=p._presentation._opening_program._scene("s01_02a.sob")
	var f=FileAccess.open(out.path_join("operations.json"),FileAccess.WRITE)
	f.store_string(JSON.stringify(rows))
	f.close()
	await advance_until("s01_02a.sob/line-83",620)
	await frame("start83")
	await slot_facts()
	await advance_until("s01_02a.sob/line-95")
	await slot_facts()

func slot_facts():
	var bm=p._bookmark()
	var id=p._slot_line_id(bm)
	var row=p._navigation._history.read_confirmed_line_bookmark(id)
	var has=p._presentation.has_saved_line_pages(bm.runtime,bm.presentation.stage)
	var previous=not row.is_empty() and p._presentation.has_saved_line_pages(row.runtime,row.presentation.stage)
	var matches=has and previous and p._presentation.SavedLineStage.row_matches(bm,row)
	mark("slot_facts",{"id":id,"has":has,"previous":previous,"matches":matches,"live":bm.runtime.get("whole_upgrade_live"),"mode":bm.runtime.resume.get("origin")})
	if previous:
		var f=FileAccess.open(out.path_join(bm.runtime.reference.step+"-row.json"),FileAccess.WRITE)
		f.store_string(JSON.stringify(row.presentation.stage,"  "))
		f.close()

func owners():
	if not p._ensure_full_presentation():return
	for entry in p._session.cleared_chapter_rows("cleared"):
		if entry.kind!="bookmark" or not entry.id.begins_with("OT:") or p.age_chapter_locked(entry.id):continue
		var row=p._session.cleared_chapter_selection(entry.id,"cleared")
		if not row.get("bookmark",{}).get("runtime",{}).has("whole_upgrade_visit_v1"):continue
		var target=entry.id
		var accepted=p._restore_cleared_chapter(row,false)
		await get_tree().process_frame
		var orig=step()
		var start=p._session._whole_upgrade_live
		var state=p._presentation._stage.snapshot()
		var orig_scope=state.get("ot_stage_scope",{})
		var initial=p._presentation._whole_upgrade_admitted==p._session._whole_upgrade_visit
		var cursor=Engine.get_process_frames()
		while Engine.get_process_frames()-cursor<400 and (step()==orig or p._state.get("kind")=="action"):
			if p._state.get("kind")=="line":p._advance()
			await get_tree().process_frame
		mark("owner",{"id":target,"ok":accepted.ok,"start":orig,"live":start,"scope":orig_scope.get("scene"),"bound":initial,"next":step(),"kind":p._state.get("kind"),"again":p._session._whole_upgrade_live,"admitted":p._presentation._whole_upgrade_admitted==p._session._whole_upgrade_visit})


func preludes():
	if not p._ensure_full_presentation():return
	for item in [["s01_02a",14],["s01_04a",26],["s01_08e1",10],["s01_08e2",22],["s01_10d",24],["s04_01b2",12],["s04_26b",11],["s04_26c",10]]:
		var scene=item[0]+".sob"
		var id="OT:"+scene
		if p.age_chapter_locked(id):continue
		var row=p._session.cleared_chapter_selection(id,"cleared")
		var accepted=p._restore_cleared_chapter(row,false)
		await advance_until(scene+"/line-"+str(item[1]),600)
		var saved=p._bookmark()
		var at=step()
		var ok=p._restore_bookmark(saved,false)
		await get_tree().process_frame
		var live=p._session._whole_upgrade_live
		var bound=not p._session._whole_upgrade_visit.is_empty() and p._presentation._whole_upgrade_admitted==p._session._whole_upgrade_visit
		var scope=null
		for i in 650:
			if p._state.get("kind")=="line":
				scope=p._presentation._stage.snapshot().get("ot_stage_scope",{}).get("scene")
				if scope==scene and at!=step():break
				p._advance()
			elif p._state.get("kind")!="action":break
			await get_tree().process_frame
		mark("prelude",{"open":accepted.ok,"ok":ok,"id":id,"at":at,"live":live,"bound":bound,"scope":scope,"next":step(),"kind":p._state.get("kind"),"again":p._session._whole_upgrade_live,"admitted":p._presentation._whole_upgrade_admitted==p._session._whole_upgrade_visit})

func save_slot_at(label,key):
	var bm=p._bookmark()
	var result=p._write_slot(key,bm)
	mark("save-check",{"label":label,"key":key,"status":result.status,"at":step(),"live":bm.runtime.get("whole_upgrade_live"),"stage":bm.presentation.stage.has("ot_approx_stage")})

func load_slot_at(label,key):
	var data=p._read_slot(key)
	var saved=data.get("payload",{}).get("bookmark",{})
	var rt=saved.get("runtime",{})
	if rt.has("reference") and mode in ["personal-align","personal-pose","personal-pulse","personal-quick","poses","released"]:
		var f=FileAccess.open(out.path_join(label+"-before.json"),FileAccess.WRITE)
		f.store_string(JSON.stringify(saved.presentation.stage))
		f.close()
		var id=p._slot_line_id(saved)
		var row=p._navigation.prepare_history(data.get("payload",{}).get("history",{}).duplicate(true),id).get("prepared_line_bookmark",{}) if data.payload.has("history") else p._navigation._history.read_confirmed_line_bookmark(id)
		var pages=not row.is_empty() and p._presentation.has_saved_line_pages(row.runtime,row.presentation.stage)
		var matched=pages and p._presentation.SavedLineStage.row_matches(saved,row)
		mark("row",{"label":label,"id":id,"pages":pages,"matched":matched,"pc":rt.get("resume",{}).get("step",{}).get("origin",{}).get("site",{}).get("source_address")})
		if pages:
			f=FileAccess.open(out.path_join(label+"-original.json"),FileAccess.WRITE)
			f.store_string(JSON.stringify(row.presentation.stage))
			f.close()
	var ok=p._restore_slot(key,data)
	mark("load-check",{"label":label,"key":key,"loaded":ok,"at":step(),"live":rt.get("whole_upgrade_live"),"stage":saved.get("presentation",{}).get("stage",{}).has("ot_approx_stage"),"note":p._slot_note.text})
	if ok:
		await wait_ms(380)
		await frame(label)
		if mode in ["poses","released","personal-pose","personal-pulse","personal-quick"] and rt.has("whole_upgrade_visit_v1"):
			var scene=rt.reference.scene
			var display=p._presentation
			var session=p._session
			var host=display._stage._ot_approx_host
			var scope={"source":"OT","scene":scene,"visit_id":rt.visit_id}
			var route=session.saved_line_route(rt,scope)
			var pin=session._saved_source_route(rt,scope,false,true)
			var pc=int(rt.get("resume",{}).get("step",{}).get("origin",{}).get("site",{}).get("source_address",-1))
			var flags=rt.state.ot.flags
			var api=display.SavedLineStage
			var program=display._opening_program if scene=="s01_02a.sob" else display._inherited_program
			var rows=program._scene(scene)
			var active=host!=null and host.active()
			var check={"label":label,"route":not route.is_empty(),"pin":not pin.is_empty(),"active":active,"pc":pc,"scope":display._stage._ot_visual_scope,"choice":rt.state.ot.get("last_choice",{}).get("epoch")==rt.epoch}
			if active:
				check["unobstructed"]=api._unobstructed(host)
				check["matches"]=api.restored_pages_match(host,scene,pc,rows)
				check["settled"]=api.restored_settled_pages(host,scene,pc,rows,flags,route)
				check["owns"]=display._owns_line_stage(session.current())
			if not pin.is_empty():check["preflight"]=program.preflight_inherited(scene,pin,flags,display._catalog).get("ok")
			mark("check",check)

func switch_to(target):
	var init=p.request_progress_mode(target)
	var deadline=Time.get_ticks_msec()+35000
	while p.progress_mode_state().busy and Time.get_ticks_msec()<deadline:
		await get_tree().process_frame
	mark("switch",{"to":target,"initial":init,"final":p.progress_mode_state(),"foreign":p.Storage.has_revision(p.Storage.slot_key(1))})

func domain():
	await flow("OT:s01_02a.sob")
	await advance_until("s01_02a.sob/line-14")
	save_slot_at("head",p.Storage.slot_key(1))
	await advance_until("s01_02a.sob/line-83",680)
	await frame("old83")
	var fake=p._read_slot(p.Storage.slot_key(1)).duplicate(true)
	fake.payload.bookmark.runtime.cue_revision="untrusted"
	mark("rejected",{"refused":not p._restore_slot(p.Storage.slot_key(1),fake),"at":step()})
	await frame("reject83")
	await load_slot_at("manual14",p.Storage.slot_key(1))
	await advance_until("s01_02a.sob/line-83",680)
	await frame("manual83")
	await switch_to("personal")
	await switch_to("cleared")
	var result=p.resume_progress_mode()
	mark("continue",result)
	if result.get("ok",false):
		await wait_ms(410)
		await frame("resume83")
		await advance_until("s01_02a.sob/line-95")
		await frame("resume95")

func align():
	await load_slot_at("old1181","quick-02")
	await log_jump('s01_02a.sob","line-889"')
	await frame("before889")
	await slot_facts()
	save_slot_at("before889",p.Storage.slot_key(1))
	await advance_until("s01_02a.sob/line-895")
	await load_slot_at("manual889",p.Storage.slot_key(1))
	await advance_until("s01_02a.sob/line-895")
	await frame("manual895")
	await log_jump('s01_02a.sob","line-889"')
	await advance_until("s01_02a.sob/line-1181",2000)
	await frame("new1181")
	await slot_facts()
	save_slot_at("new1181",p.Storage.slot_key(2))
	await load_slot_at("manual1181",p.Storage.slot_key(2))

func legacy():
	await load_slot_at("auto02","auto-02")
	await advance_until("s01_02a.sob/line-79",1150)
	await frame("auto79")

func inspect_resume(scene,line,tag):
	await advance_until(scene+".sob/line-"+str(line),2900)
	await frame(tag+"Before")
	var key=p.Storage.slot_key(1)
	save_slot_at(tag,key)
	await load_slot_at(tag+"Load",key)

func check_midpoint():
	await load_slot_at("old1181","quick-02")
	if mode=="personal-pulse":
		await follow_actions("old1181")
		return
	await log_jump('s01_02a.sob","line-889"')
	await inspect_resume("s01_02a",938,"pose938")
	await advance_until("s01_02a.sob/line-942")
	await frame("pose942")
	if mode=="personal-quick":return
	await inspect_resume("s01_02a",1181,"new1181")
	await follow_actions("new1181")

func follow_actions(tag):
	var start=step()
	for i in 650:
		if step()!=start and p._state.get("kind")=="line":break
		if p._h12_chapter.visible:
			mark("chapter-return",{"at":step()})
			p._h12_chapter.release()
		elif p._state.get("kind")=="line":p._advance()
		if p._state.get("kind") not in ["action","line"]:break
		await get_tree().process_frame
	mark("after",{"tag":tag,"at":step(),"kind":p._state.get("kind"),"live":p._session._whole_upgrade_live,"scope":p._presentation._stage.snapshot().get("ot_stage_scope",{}).get("scene")})

func pose_matrix():
	if not p._ensure_full_presentation():return
	var all=[["s01_08e2",120,124],["s01_08e1",17,19]] if mode=="poses" else [["s01_08e2",172,0],["s01_03a",296,302],["s01_04i",138,146]]
	if mode=="strips":all=[["s01_03a",296,302],["s01_04i",138,146]]
	if mode=="independent":all=[["s01_04b2",183,0],["s01_07b",224,0],["s04_25a",94,0]]
	for t in all:
		var id="OT:"+t[0]+".sob"
		if p.age_chapter_locked(id):continue
		var row=p._session.cleared_chapter_selection(id,"cleared")
		var accepted=p._restore_cleared_chapter(row,false)
		if not accepted.ok:continue
		var tag="at"+str(t[1])
		await inspect_resume(t[0],t[1],tag)
		if t[2]==0:
			await follow_actions(tag)
		else:
			await advance_until(t[0]+".sob/line-"+str(t[2]),620)
			await frame(tag+"Next")
			if t[1]==120:
				await advance_until(t[0]+".sob/line-128")
				await frame("at128")

func test_navigation():
	if not p._ensure_full_presentation():return
	var recalls=JSON.parse_string(FileAccess.get_file_as_string(p.DataPaths.root().path_join("gallery-catalog/index.json"))).recalls
	var denied=0
	for item in recalls:
		if p.age_recall_locked(item.id):denied+=1
	mark("recalls",{"count":recalls.size(),"denied":denied})
	await flow("OT:s01_02a.sob")
	await advance_until("s01_02a.sob/line-14")
	var key=p._ui._favorite_key()
	var toggled=p._ui._progress_favorites.toggle(key)
	await advance_until("s01_02a.sob/line-83",740)
	var n=p._navigation
	p._open_navigation(false)
	await wait_ms(220)
	var panel=n._speech_log
	panel._filter_favorites(true)
	await wait_ms(450)
	var first=panel.read_row.call(panel._matched[0]) if panel.total>0 else {}
	mark("favorite",{"toggle":toggled,"count":panel.total,"match":first.get("favorite_key")==key})
	if not first.is_empty():
		n._choose_line(first.id)
		await wait_ms(170)
		var before=n.has_confirmation()
		n.cancel_confirmation()
		await wait_ms(130)
		mark("cancel",{"confirmed":before,"dismissed":not n.has_confirmation(),"at":step(),"live":p._session._whole_upgrade_live})
		n._choose_line(first.id)
		await wait_ms(100)
		n._confirm_jump()
		await wait_ms(410)
		await frame("favorite14")
		await advance_until("s01_02a.sob/line-83",760)
		await frame("favorite83")
	else:p._close_overlay()
	await flow("OT:s01_02c.sob")
	for i in 2600:
		if p._state.get("kind")=="choice" and not p._ui.reader.pending_choice():break
		if p._h12_chapter.visible:p._h12_chapter.release()
		elif p._state.get("kind") in ["choice","line"]:p._advance()
		elif p._state.get("kind")!="action":break
		await get_tree().process_frame
	var choice=step()
	var options=p._state.get("options",[])
	mark("options",{"at":choice,"count":options.size(),"kind":p._state.get("kind")})
	if options.size()<2:return
	for i in 2:
		await p._choose(options[i].id)
		await follow_actions("branch"+str(i))
		if i==0:
			var allowed=p._navigation.reached_choices.can_jump(-1)
			p._jump_reached_choice(-1)
			await wait_ms(420)
			mark("back-choice",{"available":allowed,"at":step(),"match":step()==choice,"kind":p._state.get("kind")})
			if step()!=choice:return

func integrity():
	if not p._ensure_full_presentation():return
	await flow("OT:s01_08e2.sob")
	await advance_until("s01_08e2.sob/line-120",1600)
	var bm=p._bookmark()
	var stage=bm.presentation.stage
	var proof=p._session._saved_source_route(bm.runtime,stage.ot_stage_scope,false,true)
	var changed=bm.runtime.duplicate(true)
	changed.state.ot.last_choice.row=-4
	var invalid=p._session._saved_source_route(changed,stage.ot_stage_scope,false,true)
	var host=p._presentation._stage._ot_approx_host
	var program=p._presentation._inherited_program
	var rows=program._scene(bm.runtime.reference.scene)
	var flags=bm.runtime.state.ot.flags
	var api=p._presentation.SavedLineStage
	var args=[host,bm.runtime.reference.scene,5732,rows,flags,{"pin":proof}]
	var valid=api.restored_settled_pages.callv(args)
	var prop=host._chapter()._pending.layers["0"]
	var original=prop.rect.duplicate()
	prop.rect[0]+=41
	var tampered=api.restored_settled_pages.callv(args)
	prop.rect=original
	var good=api.restored_settled_pages.callv(args)
	mark("protection",{"correct":valid,"shifted_rejected":not tampered,"restored":good,"choice_rejected":invalid.is_empty(),"choice":not proof.is_empty()})

func single_removal():
	if not p._ensure_full_presentation():return
	var chapter=p._session.cleared_chapter_selection("OT:s01_04a.sob","cleared")
	var start=p._restore_cleared_chapter(chapter,false)
	mark("single-entry",start)
	if not start.ok:return
	await inspect_resume("s01_04a",239,"at239")
	for i in 640:
		if p._h12_chapter.visible:p._h12_chapter.release()
		elif p._state.get("kind")=="line":
			var ref=p._reference(p._state)
			if ref.scene!="s01_04a.sob" or ref.step.trim_prefix("line-").to_int()>=255:break
			p._advance()
		elif p._state.get("kind")!="action":break
		await get_tree().process_frame
	await frame("at239Next")
