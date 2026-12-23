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
const DUOS=["asuka","kyo","misaki","hiyoko","naru","ai","kobato"]
var hover_frame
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
	for key in DUOS:
		await hover(key,"")
		await sample(key)
	motion(Vector2(910,467))
	await wait_ms(220)
	check("leave_hover",sheets._hero_name.text=="自由探索" and nav.flow_guide_hero().is_empty())
	var prior=""
	for key in DUOS+[""]:
		if not sheets.visible:await open_guide(prior)
		if not sheets.visible:check("reopen_"+key,false);break
		if prior=="kobato":await capture_selected()
		await hover(key,prior)
		await confirm(key)
		prior=key
	check("reset",nav.flow_guide_hero()=="" and not flow._target_hero.is_visible_in_tree())
	await open_guide("")
	check("restored_compass",sheets._hero_back.visible and sheets._hero.get_rect()==Rect2(221,221,120,120) and sheets._hero_name.text=="自由探索")
	finish()

func capture_selected():
	motion(Vector2(910,467))
	await wait_ms(230)
	await RenderingServer.frame_post_draw
	var b=sheets._ring.get_node("Hero_kobato")
	var ctrl=sheets._hero
	var ok=b.has_focus() and b.get_meta("aim",false) and b.tooltip_text.is_empty() and not p._ui.feedback.is_visible_in_tree() and not sheets._hero_back.visible and nav.flow_guide_hero()=="kobato" and sheets._hero_name.text=="羽田小鸠" and ctrl.texture.resource_path==facts.kobato.texture and ctrl.material==null
	var outline={}
	for chip in sheets._ring_buttons:
		var xf=chip.get_global_transform_with_canvas()
		var corners=[]
		for point in [Vector2.ZERO,Vector2(chip.size.x,0),chip.size,Vector2(0,chip.size.y)]:
			var pos=xf*point
			corners.append([pos.x,pos.y])
		outline[tag(chip.get_meta("hero"))]=corners
	mark("geometry",{"rect":str(ctrl.get_global_rect()),"cards":outline})
	check("paper_plane_box",ctrl.get_rect()==Rect2(163,171,236,236))
	check("confirmed_kobato",ok)
	var frame=get_tree().root.get_texture().get_image()
	var sha=HashingContext.new()
	sha.start(HashingContext.HASH_SHA256)
	sha.update(frame.get_region(Rect2i(324,407,224,224)).get_data())
	var selected=sha.finish().hex_encode()
	var pix=ctrl.texture.get_image()
	var box=Rect2i(ctrl.get_global_rect())
	var selected_crc=HashingContext.new()
	selected_crc.start(HashingContext.HASH_SHA256)
	selected_crc.update(frame.get_data())
	var coords=[]
	var overlap=0
	var bounds=Rect2i()
	for y in range(box.position.y,box.end.y):
		for x in range(box.position.x,box.end.x):
			if frame.get_pixel(x,y)==hover_frame.get_pixel(x,y):continue
			var local=Vector2i((Vector2(x,y)+Vector2(.5,.5)-Vector2(box.position))*Vector2(pix.get_size())/Vector2(box.size))
			if pix.get_pixelv(local).a>0.:overlap+=1
			if coords.is_empty():bounds=Rect2i(x,y,1,1)
			else:bounds=bounds.merge(Rect2i(x,y,1,1))
			coords.append([x,y])
	facts.render_comparison={"preview_sha":facts.kobato.center_sha,"selected_sha":selected,"selected_rgba":selected_crc.finish().hex_encode(),"changed":coords.size(),"bounds":str(bounds),"opaque_conflicts":overlap}
	mark("difference",{"pixels":coords})
	check("art_unchanged",overlap==0)
	check("selection_change_only_on_chip",coords.all(func(pos):return pos[0]<349 and pos[1]>=600))
	mark("reopened",{"hero":nav.flow_guide_hero(),"center_sha":selected,"focus":b.has_focus()})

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
		if key=="kobato":hover_frame=frame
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
	else:
		check("asset_"+key,ctrl.material==null and ctrl.texture.resource_path.ends_with("guide_duos/"+key+".png"))


