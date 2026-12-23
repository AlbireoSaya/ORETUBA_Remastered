extends Control
const PortraitHooks := preload("res://motion/actors/hooks.gd")
## Source-pinned normal-route visual projection. Native geometry, actual textures;
## realtime transition/motion samples are intentionally approximate.
const SourceSha="e448681ffc68c6e72f3e48d05b5a04782a6f1a51bdbdc64d60f310200e2de195"
const ProgramSha="4bd7507ecf0b4d0ac61d75e757b8177d3d0414ee749990e65e0da58003d99065"
const Motion=preload("res://prelude_motion_model.gd")
const MotionTask=preload("res://prelude_motion_task.gd")
const CANVAS=Vector2(800,600)
var rows:Dictionary={}
var assets:Dictionary={}
var program_path:=""
var media_root:=""
var source_zip_root:=""
var media_loader:Callable
var pages:Array=[]
var front:=0
var viewports:Array[SubViewport]=[]
var page_nodes:Array[Control]=[]
var displays:Array[TextureRect]=[]
var clock_ms:=0.0
var transition:Dictionary={}
var quake:Dictionary={}
var motions:Dictionary={}
var last_pc:=-1
var source_receipts:Dictionary={}
var texture_cache:Dictionary={}
var rule_shader:Shader
var strips_shader:Shader
var bound:=false

func _ready()->void:
	clip_contents=true
	mouse_filter=Control.MOUSE_FILTER_IGNORE
	for i in range(2):
		var vp:=SubViewport.new()
		vp.size=Vector2i(800,600)
		vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
		vp.transparent_bg=false
		add_child(vp)
		viewports.append(vp)
		var surface:=Control.new()
		surface.size=CANVAS
		surface.clip_contents=true
		vp.add_child(surface)
		page_nodes.append(surface)
		var d:=TextureRect.new()
		d.texture=vp.get_texture()
		d.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
		d.stretch_mode=TextureRect.STRETCH_SCALE
		d.mouse_filter=Control.MOUSE_FILTER_IGNORE
		add_child(d)
		displays.append(d)
		pages.append({"background":{"solid":0},"actors":{}})
		rerender(i)
	rule_shader=Shader.new()
	rule_shader.code="shader_type canvas_item; uniform sampler2D rule_tex; uniform float progress; void fragment(){vec4 p=texture(TEXTURE,UV);float m=texture(rule_tex,UV).r;float a=smoothstep(m-0.04,m+0.04,progress*1.08-0.04);COLOR=vec4(p.rgb,a);}"
	strips_shader=Shader.new()
	strips_shader.code="shader_type canvas_item; uniform sampler2D old_page; uniform int edge_rows; uniform bool from_center; void fragment(){ivec2 q=ivec2(int(clamp(UV.x*800.0,0.0,799.0)),int(clamp(UV.y*600.0,0.0,599.0)));bool upper=q.y<edge_rows;bool lower=q.y>=600-edge_rows;vec4 old=texture(old_page,UV);vec4 fresh=texture(TEXTURE,UV);if(upper||lower){int sy=upper?q.y+(300-edge_rows):q.y-(300-edge_rows);vec2 uv=(vec2(float(q.x),float(sy))+vec2(0.5))/vec2(800.0,600.0);COLOR=from_center?texture(old_page,uv):texture(TEXTURE,uv);}else{COLOR=from_center?fresh:old;}}"
	resized.connect(_layout)
	_layout()
	_show_front()

func configure(path:String,mapping_path:String,root_path:String,loader:Callable=Callable())->bool:
	bound=false
	rows={}
	assets={}
	program_path=path
	media_root=root_path
	media_loader=loader
	source_zip_root=mapping_path.get_base_dir().get_base_dir().path_join("input")
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path)!=ProgramSha:return false
	var data:Variant=JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or data.get("schema")!="prelude-source-stage-program/1" or data.get("source_sha256")!=SourceSha:return false
	for row:Dictionary in data.get("rows",[]):
		rows[int(row.pc)]=row
	var f:=FileAccess.open(mapping_path,FileAccess.READ)
	if f==null:return false
	while not f.eof_reached():
		var line:=f.get_line()
		if line.strip_edges().is_empty():continue
		var row:Variant=JSON.parse_string(line)
		if row is Dictionary and row.get("source_asset_key") is String:
			assets[row.source_asset_key]=row
	bound=rows.size()==335
	return bound

func has_pc(pc:int)->bool:
	return rows.has(pc)

func _rect_node(t:Texture2D,p:Vector2,s:Vector2)->TextureRect:
	var n:=TextureRect.new()
	n.texture=t
	n.position=p
	n.size=s
	n.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
	n.stretch_mode=TextureRect.STRETCH_SCALE
	n.mouse_filter=Control.MOUSE_FILTER_IGNORE
	return n

func _vec(a:Variant)->Vector2:
	if a is Array and a.size()==2:return Vector2(float(a[0]),float(a[1]))
	return Vector2.ZERO

func _color(packed:int)->Color:
	return Color(float(packed&255)/255.0,float((packed>>8)&255)/255.0,float((packed>>16)&255)/255.0)

func _solid(packed:int)->Texture2D:
	var i:=Image.create(800,600,false,Image.FORMAT_RGBA8)
	i.fill(_color(packed))
	return ImageTexture.create_from_image(i)

func _layout()->void:
	if displays.size()!=2:return
	var scale_factor:=minf(size.x/CANVAS.x,size.y/CANVAS.y)
	var s:=CANVAS*maxf(scale_factor,0.0)
	var p:=(size-s)/2.0
	for d in displays:
		d.position=p
		d.size=s

func _show_front()->void:
	if displays.size()!=2:return
	for i in range(2):
		displays[i].visible=i==front
		displays[i].modulate.a=1.0
		displays[i].material=null

func _physical(path:String)->String:
	if not path.begins_with("res://media/"):return ""
	for candidate:String in [media_root.path_join(path.trim_prefix("res://")),path]:
		if FileAccess.file_exists(candidate):return candidate
	return ""

func _hash_bytes(bytes:PackedByteArray)->String:
	var h:=HashingContext.new()
	h.start(HashingContext.HASH_SHA256)
	h.update(bytes)
	return h.finish().hex_encode()

func _from_zip(row:Dictionary,context:Dictionary)->Image:
	var root_path:String=context.get("source_zip_root",source_zip_root)
	var name:String=row.get("source_package","")
	var member:String=row.get("source_member","")
	if name.get_file()!=name or not name.ends_with(".zip") or member.is_empty() or member.contains(".."):return null
	var z:=ZIPReader.new()
	if z.open(root_path.path_join(name))!=OK:return null
	var b:=z.read_file(member)
	z.close()
	if b.is_empty() or b.size()!=int(row.get("source_png_actual_bytes",-1)) or _hash_bytes(b)!=row.source.png_sha256:return null
	var img:=Image.new()
	if img.load_png_from_buffer(b)!=OK:return null
	return img

func _load_asset(key:String,context:Dictionary)->Dictionary:
	if not assets.has(key):return {}
	var row:Dictionary=assets[key]
	if row.get("source_original_verified")!=true:return {}
	# Prefer approved existing physical mapping; verify every constituent before
	# delegating optional recipe composition to the host.
	var d:Variant=row.get("descriptor")
	if d is Dictionary and row.get("activation")==true:
		var pins:Variant=row.get("target_parts")
		var valid:bool=pins is Dictionary
		if valid:
			for part:String in d.get("files",{}):
				var pin:Variant=pins.get(part)
				var path:String=d.files[part]
				var physical:=_physical(path)
				if not pin is Dictionary or pin.get("path")!=path or physical.is_empty() or FileAccess.get_sha256(physical)!=pin.get("sha256"):valid=false;break
		if valid:
			var tex:Texture2D=null
			if d.get("operation")=="file":
				var img:=Image.load_from_file(_physical(d.files.main))
				if img!=null and not img.is_empty():tex=ImageTexture.create_from_image(img)
			elif media_loader.is_valid():
				var loaded:Variant=media_loader.call(d.duplicate(true))
				if loaded is Texture2D:tex=loaded
			if tex!=null:
				return {"texture":tex,"asset_key":key,"origin":_vec(row.source.native_origin),"size":_vec(row.source.native_size),"media_fidelity":"approved_existing","sha256":row.source.png_sha256}
	if context.get("reference_mode")!=true or context.get("allow_source_original")!=true:return {}
	if texture_cache.has(key):return texture_cache[key]
	var source_size:=_vec(row.source.native_size)
	var candidate:Variant=row.get("source_original_descriptor_candidate")
	var img:Image=null
	if candidate is Dictionary:
		var physical:=_physical(candidate.get("files",{}).get("main",""))
		if not physical.is_empty() and FileAccess.get_sha256(physical)==row.source.png_sha256:img=Image.load_from_file(physical)
	if img==null:img=_from_zip(row,context)
	if img==null or img.is_empty() or Vector2(img.get_size())!=source_size:return {}
	img.convert(Image.FORMAT_RGBA8)
	if _hash_bytes(img.get_data())!=row.source.rgba8_sha256:return {}
	var result:Dictionary={"texture":ImageTexture.create_from_image(img),"asset_key":key,"origin":_vec(row.source.native_origin),"size":source_size,"media_fidelity":"verified_original_non_hd","sha256":row.source.png_sha256}
	# A small cache stores only actively requested exact source textures.
	if texture_cache.size()>=16:texture_cache.erase(texture_cache.keys()[0])
	texture_cache[key]=result
	return result

func rerender(index:int)->void:
	var node:Control=page_nodes[index]
	for child in node.get_children():
		PortraitHooks.drop(child)
		node.remove_child(child)
		child.queue_free()
	var bg:Dictionary=pages[index].background
	if bg.has("solid"):
		node.add_child(_rect_node(_solid(int(bg.solid)),Vector2.ZERO,CANVAS))
	elif bg.has("texture"):
		node.add_child(_rect_node(bg.texture,bg.origin,bg.size))
	var actor_rows:Array=pages[index].actors.values()
	actor_rows.sort_custom(func(a:Dictionary,b:Dictionary)->bool:return int(a.rank)<int(b.rank))
	for a:Dictionary in actor_rows:
		var n:=_rect_node(a.texture,a.position,a.size)
		n.modulate.a=float(a.alpha)/255.0
		node.add_child(n)
		if a.has("source_bookmark_picture") and int(a.get("processing_word",0)) == 0:
			var slot_key := str(a.get("slot",pages[index].actors.find_key(a)))
			PortraitHooks.offer(self,n,a,"%d/%s"%[index,slot_key],"prelude",null,displays[index])

func _page(group:int)->int:
	return front if group==0 else 1-front

func _finish_transition()->void:
	var has_main:=not transition.is_empty() or not quake.is_empty()
	transition={}
	quake={}
	if has_main:
		_show_front()
		_layout()

func _start_transition(ms:int,kind:String,mask:Dictionary={},from_center:bool=false) -> void:
	_finish_transition()
	var old:=front
	front=1-front
	if ms<=0:
		_show_front()
		return
	displays[old].show()
	displays[front].show()
	displays[old].modulate.a=1.0
	displays[old].material=null
	# Both independent actual draw pages, new page always above previous.
	move_child(displays[front],get_child_count()-1)
	if kind=="rule":
		var mat:=ShaderMaterial.new()
		mat.shader=rule_shader
		mat.set_shader_parameter("rule_tex",mask.texture)
		mat.set_shader_parameter("progress",0.0)
		displays[front].material=mat
		displays[front].modulate.a=1.0
	elif kind=="strips86":
		var mat:=ShaderMaterial.new()
		mat.shader=strips_shader
		mat.set_shader_parameter("old_page",viewports[old].get_texture())
		mat.set_shader_parameter("from_center",from_center)
		mat.set_shader_parameter("edge_rows",300 if from_center else 0)
		displays[front].material=mat
		displays[front].modulate.a=1.0
	else:
		displays[front].material=null
		displays[front].modulate.a=0.0
	transition={"old":old,"new":front,"start":clock_ms,"duration_ms":ms,"kind":kind,"from_center":from_center}

func _update_transition()->void:
	if not quake.is_empty():
		var p:=clampf(float(clock_ms-quake.start)/float(quake.duration_ms),0.0,1.0)
		_layout()
		var scalar:=minf(size.x/CANVAS.x,size.y/CANVAS.y)
		var offset:=Vector2(quake.x,quake.y)*sin(p*TAU*7.0)*(1.0-p)*scalar
		displays[front].position+=offset
		if p>=1.0:_finish_transition()
	if transition.is_empty():return
	var progress:=clampf(float(clock_ms-transition.start)/float(transition.duration_ms),0.0,1.0)
	if transition.kind=="rule":
		var mat:ShaderMaterial=displays[front].material
		mat.set_shader_parameter("progress",progress)
	elif transition.kind=="strips86":
		var tick:=clampi(floori(progress*256.0),0,256)
		var rows:=floori(300.0*float(256-tick if transition.from_center else tick)/256.0)
		var mat:ShaderMaterial=displays[front].material
		mat.set_shader_parameter("edge_rows",rows)
	else:
		displays[front].modulate.a=progress
	if progress>=1.0:_finish_transition()

func _motion_key(index:int,slot:int)->String:
	return "%d:%d"%[index,slot]

func _stop_motion(index:int,slot:int)->void:
	motions.erase(_motion_key(index,slot))

func _process(delta:float)->void:
	clock_ms+=delta*1000.0
	_update_transition()
	var dirty:Dictionary={}
	for k:String in motions.keys():
		var item:Dictionary=motions[k]
		var idx:int=item.index
		var slot:int=item.slot
		if not pages[idx].actors.has(slot):motions.erase(k);continue
		var q:Dictionary=item.task.update(int(clock_ms))
		if not q.get("ok",false):motions.erase(k);continue
		var a:Dictionary=pages[idx].actors[slot]
		a.position=Vector2(q.position)
		a.alpha=q.alpha
		for event:Variant in q.get("layer_events",[]):
			if event in ["f","b"]:_change_rank(idx,slot,event=="f")
		dirty[idx]=true
		if q.get("active")==false:motions.erase(k)
	for idx:int in dirty:rerender(idx)

func _await_transition()->void:
	await get_tree().process_frame
	while not transition.is_empty() or not quake.is_empty():await get_tree().process_frame

func _await_motion(index:int,slot:int)->void:
	await get_tree().process_frame
	while motions.has(_motion_key(index,slot)):await get_tree().process_frame

func _change_rank(idx:int,slot:int,to_front:bool)->void:
	if not pages[idx].actors.has(slot):return
	var actor:Dictionary=pages[idx].actors[slot]
	var before:int=int(actor.rank)
	for k:int in pages[idx].actors:
		if k==slot:continue
		var other:Dictionary=pages[idx].actors[k]
		if to_front and int(other.rank)>before:other.rank-=1
		elif not to_front and int(other.rank)<before:other.rank+=1
	actor.rank=5 if to_front else 0

func _clear_actors(idx:int)->void:
	for slot:int in pages[idx].actors:_stop_motion(idx,slot)
	pages[idx].actors={}

func _copy()->void:
	_finish_transition()
	var idx:=1-front
	_clear_actors(idx)
	pages[idx]=pages[front].duplicate(true)
	rerender(idx)

func _actor(idx:int,slot:int,tex:Dictionary)->int:
	_finish_transition()
	var old:Dictionary=pages[idx].actors.get(slot,{})
	_stop_motion(idx,slot)
	var anchor:Vector2=Vector2(400,0)
	if not old.is_empty():anchor=old.get("logical_anchor",old.position-old.origin+Vector2(400,0))
	var actor:=tex.duplicate(true)
	actor.position=actor.origin+anchor-Vector2(400,0)
	actor.logical_anchor=anchor
	actor.alpha=old.get("alpha",255)
	actor.rank=old.get("rank",slot)
	pages[idx].actors[slot]=actor
	rerender(idx)
	return 1 if old.is_empty() or old.get("asset_key")!=tex.asset_key else 0

func _place(idx:int,slot:int,placement:int,mode:int)->bool:
	if not pages[idx].actors.has(slot):return false
	var a:Dictionary=pages[idx].actors[slot]
	var anchor:=Vector2(400,0)
	# Original +83252: JZ on mode selects direct screen anchors. Nonzero
	# mode selects pre-entry offscreen geometry (H233 width/H238/H239 origin).
	if mode==1:
		if placement==0:anchor.y=600-a.origin.y
		elif placement==1:anchor.x=400-a.origin.x-a.size.x
		elif placement==2:anchor.x=1200-a.origin.x
		else:return false
	elif mode==0:
		match placement:
			0:anchor.x=400
			1:anchor.x=200
			2:anchor.x=600
			_:return false
	else:return false
	_finish_transition()
	_stop_motion(idx,slot)
	a.position=a.origin+anchor-Vector2(400,0)
	a.logical_anchor=anchor
	rerender(idx)
	return true

func _gate(context:Dictionary)->bool:
	var flags:Variant=context.get("flags")
	return flags is Dictionary and flags.get("177")==0 and flags.get("185")==0 and flags.get("186")==0 and context.get("normal_effects")==true

func _receipt(row:Dictionary,status:String,reason:String="",details:Dictionary={})->Dictionary:
	var result:Dictionary={"ok":status!="prelude_stage_hold","status":status,"pc":int(row.get("pc",-1)),"method":row.get("method",""),"source_sha256":SourceSha,"raw_sha256":row.get("raw_sha256",""),"reason":reason}
	result.merge(details,true)
	return result

func execute_pc(pc:int,context:Dictionary)->Dictionary:
	if not bound or not rows.has(pc):return _receipt({"pc":pc},"prelude_stage_hold","source_action_not_bound")
	var row:Dictionary=rows[pc]
	if not _gate(context):return _receipt(row,"prelude_stage_hold","actual source normal flags/effect settings not admitted")
	if row.get("disposition")=="guard_skip":
		var skip:=_receipt(row,"prelude_stage_guard_skipped","immutable signed -1 >= 0 is false",{"source_guard_proven":true})
		last_pc=pc
		source_receipts[pc]=skip.duplicate(true)
		return skip
	if row.get("disposition")=="hold":return _receipt(row,"prelude_stage_hold",row.get("hold_reason","unresolved"))
	var a:Dictionary=row.args
	var m:String=row.method
	var idx:int=_page(int(a.get("group",0)))
	var slot:int=int(a.get("slot",0))
	var detail:Dictionary={}
	match m:
		"shot_numbered","shot_named","bg_prepare":
			var tex:=_load_asset(a.asset_key,context)
			if tex.is_empty():return _receipt(row,"prelude_stage_hold","exact source media unavailable: "+a.asset_key)
			var mask:Dictionary={}
			if a.get("transition")=="rule":
				mask=_load_asset(a.rule_key,context)
				if mask.is_empty():return _receipt(row,"prelude_stage_hold","exact rule mask unavailable")
			_finish_transition()
			pages[idx].background=tex
			if a.get("clear_actors",false):_clear_actors(idx)
			rerender(idx)
			if m!="bg_prepare":_start_transition(int(a.duration_ms),a.transition,mask,a.get("from_center",false))
			detail={"asset_key":a.asset_key,"media_fidelity":tex.media_fidelity,"transition_sampling":"approximate","transition_kind":a.get("transition","prepare_only"),"from_center":a.get("from_center",false)}
		"solid_prepare":
			_finish_transition()
			pages[idx].background={"solid":int(a.packed_color)}
			rerender(idx)
		"copy":_copy()
		"clear_group":
			_finish_transition()
			_clear_actors(idx)
			rerender(idx)
		"cross":
			_start_transition(int(a.duration_ms),a.transition)
			if a.get("wait_inline")==true:await _await_transition()
		"quake":
			_finish_transition()
			quake={"start":clock_ms,"duration_ms":int(a.duration_ms),"x":float(a.x),"y":float(a.y)}
			detail={"source_owner":a.owner,"quake_sampling":"approximate_oscillation"}
		"stage_wait":
			await _await_transition()
			detail["transition_completed"]=transition.is_empty() and quake.is_empty()
		"fade_black":
			_finish_transition()
			pages[idx].background={"solid":0}
			_clear_actors(idx)
			rerender(idx)
			_start_transition(int(a.duration_ms),a.transition)
		"actor_prepare":
			var tex:=_load_asset(a.asset_key,context)
			if tex.is_empty():return _receipt(row,"prelude_stage_hold","exact actor media unavailable: "+a.asset_key)
			detail={"native_query_reference_result":_actor(idx,slot,tex),"asset_key":a.asset_key,"media_fidelity":tex.media_fidelity}
		"actor_place":
			if not _place(idx,slot,int(a.placement),int(a.mode)):return _receipt(row,"prelude_stage_hold","actor placement not admitted")
		"actor_raise":
			if not pages[idx].actors.has(slot):return _receipt(row,"prelude_stage_hold","actor raise target absent")
			_finish_transition()
			_change_rank(idx,slot,true)
			rerender(idx)
			detail["source_rank"]=5
		"actor_pose_cross":
			var tex:=_load_asset(a.asset_key,context)
			if tex.is_empty():return _receipt(row,"prelude_stage_hold","exact actor pose media unavailable: "+a.asset_key)
			if not pages[front].actors.has(slot) and int(a.placement)==-1:return _receipt(row,"prelude_stage_hold","no inherited actor position")
			_copy()
			_actor(1-front,slot,tex)
			if int(a.placement)!=-1 and not _place(1-front,slot,int(a.placement),0):return _receipt(row,"prelude_stage_hold","pose placement unknown")
			_start_transition(int(a.duration_ms),"cross")
			detail={"asset_key":a.asset_key,"media_fidelity":tex.media_fidelity,"transition_sampling":"approximate"}
		"actor_motion":
			if context.get("allow_approximate_motion")!=true:return _receipt(row,"prelude_stage_hold","native Prelude motion kernel unavailable")
			if not pages[idx].actors.has(slot):return _receipt(row,"prelude_stage_hold","actor motion target absent")
			var plan:Dictionary=Motion.compile_motion(a.motion,int(a.duration_ms))
			if not plan.get("ok",false):return _receipt(row,"prelude_stage_hold",plan.get("reason","motion syntax"))
			_finish_transition()
			var actor:Dictionary=pages[idx].actors[slot]
			var initial:Dictionary={"position":Vector2i(actor.position),"alpha":int(actor.alpha),"layer":null}
			var geometry:Dictionary={"origin":Vector2i(actor.origin),"size":Vector2i(actor.size),"screen":Vector2i(800,600)}
			var endpoint:Dictionary=Motion.endpoint(plan,initial,geometry)
			if not endpoint.get("ok",false):return _receipt(row,"prelude_stage_hold","logical motion endpoint unbound")
			# Native H210 writes final G76/G77 at task registration independent of
			# currently drawn swing/translation sample; expression replacement uses it.
			actor.logical_anchor=Vector2(endpoint.position)-actor.origin+Vector2(400,0)
			var task=MotionTask.new(plan,initial,geometry,PackedInt32Array(),true)
			motions[_motion_key(idx,slot)]={"index":idx,"slot":slot,"task":task}
			detail={"motion_sampling":"compatible_ot_preview_not_prelude_native","source_motion":a.motion}
		"actor_wait":
			await _await_motion(idx,slot)
			detail["motion_completed"]=not motions.has(_motion_key(idx,slot))
		_:return _receipt(row,"prelude_stage_hold","unimplemented source operation")
	last_pc=pc
	var result:=_receipt(row,"prelude_stage_complete","",detail)
	source_receipts[pc]=result.duplicate(true)
	return result

func settle_dialogue_return(context:Dictionary)->Dictionary:
	# Source normal wait is an independent owner; never force a pending native
	# effect absent the caller's explicit source-normal receipt.
	if not _gate(context):return {"ok":false,"status":"prelude_stage_hold","reason":"source return context unavailable"}
	return {"ok":true,"status":"prelude_stage_no_external_finalize"}

func _state_page(index:int)->Dictionary:
	var p:Dictionary=pages[index]
	var bg:Dictionary=p.background
	var out:Dictionary={"background":{"solid":bg.solid} if bg.has("solid") else {"asset_key":bg.asset_key,"origin":[bg.origin.x,bg.origin.y],"size":[bg.size.x,bg.size.y],"media_fidelity":bg.media_fidelity},"actors":{}}
	for slot:int in p.actors:
		var a:Dictionary=p.actors[slot]
		out.actors[str(slot)]={"asset_key":a.asset_key,"rect":[a.position.x,a.position.y,a.size.x,a.size.y],"source_origin":[a.origin.x,a.origin.y],"logical_anchor":[a.get("logical_anchor",Vector2(400,0)).x,a.get("logical_anchor",Vector2(400,0)).y],"alpha":a.alpha,"rank":a.rank,"media_fidelity":a.media_fidelity}
	return out

func snapshot()->Dictionary:
	return {"schema":"prelude-stage-snapshot/1","source_sha256":SourceSha,"last_pc":last_pc,"front":_state_page(front),"spare":_state_page(1-front),"transition_active":not transition.is_empty(),"transition":transition.duplicate(true),"quake_active":not quake.is_empty(),"quake":quake.duplicate(true),"active_motion_slots":motions.keys(),"clock_ms":clock_ms,"native_canvas":[800,600],"visual_sampling":"approximate"}
