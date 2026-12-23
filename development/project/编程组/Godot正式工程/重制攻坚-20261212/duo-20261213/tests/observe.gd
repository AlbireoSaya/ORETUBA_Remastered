extends Node
var out = OS.get_environment("H8_OUT").replace("\\","/").simplify_path()
var mode = OS.get_environment("H8_MODE")
var events
var checks = {}
var facts = {}
var p
var title

var end_run = false

func mark(tag, data={}):
	data.merge({"event":tag,"ms":Time.get_ticks_msec(),"frame":Engine.get_process_frames()})
	events.store_line(JSON.stringify(data))
	events.flush()

func check(tag,test):
	checks[tag]=checks.get(tag,true) and test
	if not test: mark("FAIL",{"name":tag})

func _enter_tree():
	var user=OS.get_user_data_dir().replace("\\","/").simplify_path()
	if "/H8/tests/" not in out or user!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or not OS.has_feature("template_release"):
		get_tree().quit(9)
		return
	events=FileAccess.open(out.path_join("events.jsonl"),FileAccess.WRITE)
	mark("boot",{"user":user})
	get_tree().node_added.connect(added)
	RenderingServer.frame_post_draw.connect(drawn)
	run.call_deferred()

func added(n):
	if n.scene_file_path=="res://formal/title_startup.tscn":
		title=n.get_node("Title")
	if n.scene_file_path=="res://formal/player.tscn":
		p=n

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

func tap(node):
	click(node.get_global_transform_with_canvas()*(node.size*.5))

func finish():
	if end_run:return
	end_run=true
	var f=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
	var ok=not checks.values().has(false)
	var size=get_tree().root.size
	f.store_string(JSON.stringify({"user":OS.get_user_data_dir(),"ok":ok,"checks":checks,"facts":facts,"size":[size.x,size.y]},"  "))
	f.close()
	get_tree().quit(0 if ok else 7)

func wait_ms(t):
	await get_tree().create_timer(t*.001).timeout

func drawn():
	if end_run:return
	if Time.get_ticks_msec()>132000:
		check("timeout",false)
		finish()
		return

func motion(xy):
	var m=InputEventMouseMotion.new()
	m.position=xy
	m.global_position=xy
	m.relative=Vector2(1,1)
	get_tree().root.push_input(m,true)

const Book=preload("res://flowchart/flow_library.gd")
const DUOS=["asuka","kyo","misaki","hiyoko","naru","ai"]
var flow
var sheets
var nav

func run():
	while not is_instance_valid(title) or not title.is_node_ready() or title.startup_notice_active():await get_tree().process_frame
	while not is_instance_valid(p) or not p.is_node_ready() or not p._title_data_initialized:await get_tree().process_frame
	await wait_ms(330)
	check("setup",p._available and p.request_age_mode(true) and p.all_ages_enabled() and p.progress_mode_state().active=="personal")
	if not checks.setup:finish();return
	tap(title.get_node("Artwork/Menu/Button4"))
	await wait_ms(720)
	nav=p._navigation
	flow=nav._flow_screen
	check("flow",flow and flow.is_open() and p._overlay==nav and flow.active_page_id()=="common" and not flow._guide_button.disabled)
	if not checks.flow:finish();return
	sheets=flow._sheets
	await open_guide("")
	if not checks.ready_free:finish();return
	await sample("")
	if mode=="duo":
		for key in DUOS:
			await hover(key,"")
			await sample(key)
	if mode=="smoke":
		await hover("asuka","")
		await sample("asuka")
		await confirm("asuka")
	else:
		await hover("kobato","")
		await sample("kobato")
		motion(Vector2(910,467))
		await wait_ms(220)
		check("leave_hover",sheets._hero_name.text=="自由探索" and nav.flow_guide_hero().is_empty())
		var prior=""
		for key in (DUOS+["kobato",""] if mode=="duo" else ["kobato",""]):
			if not sheets.visible:await open_guide(prior)
			if not sheets.visible:check("reopen_"+key,false);break
			await hover(key,prior)
			await confirm(key)
			prior=key
		check("reset",nav.flow_guide_hero()=="" and not flow._target_hero.is_visible_in_tree())
	finish()

func tag(key):
	return "free" if key=="" else key

func open_guide(prior):
	tap(flow._guide_button)
	await wait_ms(420)
	check("ready_"+tag(prior),sheets.visible and sheets.mode=="Guide" and sheets._ring_buttons.size()==8 and sheets._hero_name.text==("自由探索" if prior=="" else flow._route_names[prior]))

func hover(key,prior):
	var b=sheets._ring.get_node("Hero_"+key)
	motion(b.get_global_transform_with_canvas()*(b.size*.5))
	await wait_ms(240)
	var label="自由探索" if key=="" else flow._route_names[key]
	check("hover_"+tag(prior)+"_"+tag(key),b.is_hovered() and b.has_focus() and b.get_meta("aim",false) and sheets._hero_name.text==label and sheets._hero.is_visible_in_tree() and nav.flow_guide_hero()==prior)

func confirm(key):
	var b=sheets._ring.get_node("Hero_"+key)
	tap(b)
	await wait_ms(285)
	var target=flow._target_hero
	var match_target=not target.is_visible_in_tree() if key=="" else target.is_visible_in_tree() and target.texture==Book.art(key) and flow._guide_name.text==Book.SHORT[key]
	check("choice_"+tag(key),not sheets.visible and nav.flow_guide_hero()==key and match_target)
	mark("choice",{"hero":key,"selected":nav.flow_guide_hero()})

func sample(key):
	await RenderingServer.frame_post_draw
	var frame=get_tree().root.get_texture().get_image()
	var ctrl=sheets._hero
	var center=Vector2i(sheets._ring.get_global_transform_with_canvas()*Vector2(281,281))
	var region=Rect2i(center-Vector2i(112,112),Vector2i(224,224))
	var sha=HashingContext.new()
	sha.start(HashingContext.HASH_SHA256)
	sha.update(frame.get_region(region).get_data())
	var data={"name":sheets._hero_name.text,"region":str(region),"center_sha":sha.finish().hex_encode(),"texture":ctrl.texture.resource_path,"rect":str(ctrl.get_rect()),"class":ctrl.texture.get_class(),"shader":ctrl.material!=null,"size":str(ctrl.texture.get_size()),"hover":nav.flow_guide_hero()}
	if mode!="reference":check("back_"+tag(key),sheets._hero_back.visible==(key not in DUOS))
	if key in DUOS:
		check("layout_"+key,ctrl.get_rect()==sheets.DUO_RECTS[key] and ctrl.texture_filter==CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS and ctrl.stretch_mode==TextureRect.STRETCH_KEEP_ASPECT_CENTERED)
		var pic=ctrl.texture.get_image()
		var b=sheets._ring.get_node("Hero_"+key)
		data["tex_filter"]=ctrl.texture_filter
		data["stretch"]=ctrl.stretch_mode
		data["mipmaps"]=pic.get_mipmap_count() if pic else -1
		data["source_size"]=[ctrl.texture.get_width(),ctrl.texture.get_height()]
		data["chip_tooltip"]=b.tooltip_text
		check("no_tooltip_"+key,b.tooltip_text=="" and b.is_hovered() and b.has_focus() and not p._ui.feedback.is_visible_in_tree())
		check("mipmaps_"+key,pic and pic.has_mipmaps() and data.mipmaps>0)
	facts[tag(key)]=data
	mark("sample",data.merged({"hero":key}))
	if key=="":
		check("compass",ctrl.material==null and ctrl.get_rect()==Rect2(221,221,120,120) and sheets._hero_name.text=="自由探索")
	elif key=="kobato":
		check("single",ctrl.material is ShaderMaterial and ctrl.get_rect()==Rect2(175,175,212,212) and ctrl.texture.resource_path.ends_with("guide_faces/kobato.png"))
	else:
		check("asset_"+key,ctrl.material==null and ctrl.texture.resource_path.ends_with("guide_duos/"+key+".png"))
		if mode=="duo":check("shot_"+key,frame.get_size()==Vector2i(1280,960) and frame.save_png(out.path_join(key+".png"))==OK)

