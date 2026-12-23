extends Control
const PortraitHooks := preload("res://motion/actors/hooks.gd")
## Source-pinned normal-route visual projection. Native geometry, actual textures;
## realtime transition/motion samples are intentionally approximate.
var SourceSha:String=""
const ProgramPins={"02_01a.sob":{"file":"02_01a-stage-program.json","sha256":"29074f210b3f0ff45d0293a24e55c7a933e96a4c247aea43fc2c23547887e4b1","source_sha256":"90f381f936df7bd0b7d566f50f1215ac938d807f796938a7f5311b13f2c41088","row_count":13,"disposition_counts":{"external":6,"candidate":7}},"02_02a.sob":{"file":"02_02a-stage-program.json","sha256":"b268282fa6b76a73f4cf47bc9cc2ba6a3bbf1e20ce5158c4744892ef0a618121","source_sha256":"4eb5dacfadfaee427b6aceaa49e6a8c93f86506da5d2d1bde34f10ee7988bcab","row_count":440,"disposition_counts":{"external":36,"candidate":375,"guard_skip":29}},"02_03a.sob":{"file":"02_03a-stage-program.json","sha256":"889b6fe7bead3ddf03a75652e1d2cd6c3b2f59dd2b2ded62fb1f9ec25e0efb40","source_sha256":"8b5aaec2bad8e66ace63532ccb3f7c1eff7e35c53bd0070a758ac74d16705211","row_count":205,"disposition_counts":{"external":15,"candidate":174,"guard_skip":16}},"02_03b.sob":{"file":"02_03b-stage-program.json","sha256":"833a7aa03b9a0bdae2aadfe72b3e56f7b22358026d5ccf9d60d7ed9673c92224","source_sha256":"e1d9b54f68d1c642c7b40cee9621c3bfccba7b8d872ae2baf4d93fbfa00307f6","row_count":213,"disposition_counts":{"external":5,"candidate":192,"guard_skip":16}},"02_03c.sob":{"file":"02_03c-stage-program.json","sha256":"dd459e400a61de443331f2757dab9707eed00b83086773f65d2420bf3d42d358","source_sha256":"6cf83391e759987a790c9705f2074c944fb7b88c199d1c4a09392a255b2ff5f7","row_count":21,"disposition_counts":{"external":3,"candidate":16,"guard_skip":2}},"02_03d.sob":{"file":"02_03d-stage-program.json","sha256":"246f03118a19e7be7be315ed8ab47c2529b49da217282a71936c3ac5a238e334","source_sha256":"6da73dba9266f73c016051f78d523c232b4d51fbd2d684ad0e308cd51662bec9","row_count":75,"disposition_counts":{"external":11,"candidate":64}},"02_03e.sob":{"file":"02_03e-stage-program.json","sha256":"02804d8d31fa3e54bf5269303e2be31e9dbb3d89556c0d1962534b6b116ac4ab","source_sha256":"b00f253079f10c099cf9b10d64fc54937f5b1b258944956856ca3040f94f9373","row_count":293,"disposition_counts":{"external":16,"candidate":248,"guard_skip":29}},"02_03f.sob":{"file":"02_03f-stage-program.json","sha256":"4d5b11722ba50f806631162a67323d197219efcf0fc45b53faecba6c921f1bb0","source_sha256":"875bc655b50a3875ee60378d3d65eda1ce7e22d574ca7debb984dab1956b7af6","row_count":176,"disposition_counts":{"external":24,"candidate":138,"guard_skip":14}},"02_03g.sob":{"file":"02_03g-stage-program.json","sha256":"2941155929c00416ddcf7aab5bddcc8e8e2a2efceff60abfbeb32b36102513b6","source_sha256":"b6f36a50769cad5cf653e63b61d620fc73a07af0988ae29eea8db860fb5596b1","row_count":520,"disposition_counts":{"external":23,"candidate":447,"guard_skip":50}},"02_03g1.sob":{"file":"02_03g1-stage-program.json","sha256":"33b08725e4c6eb4417f05b81868d476252cd8090827d9671acd1c6fafd12d897","source_sha256":"1b3ed7ddac2988ed2a7d4db1d7e60e496b7e1a8cabaf8c9b6389960382754619","row_count":27,"disposition_counts":{"external":3,"candidate":21,"guard_skip":3}},"02_03g2.sob":{"file":"02_03g2-stage-program.json","sha256":"18220fc566b97fbd9506111cfc5f7f47334eb5080c4f9980fb682c68c448307d","source_sha256":"5b5ae91169436b66f155a185cab2b82d160596f952f96f196b1d74e711d88dea","row_count":25,"disposition_counts":{"external":3,"candidate":20,"guard_skip":2}},"02_03g3.sob":{"file":"02_03g3-stage-program.json","sha256":"3ca30f1b7f3c9f94825c7e72f20ae95f2ee2ef42a56aa152400388b5c67e0136","source_sha256":"588a5f6ff0612deaaeb1de763de86dcc6e786190549c07400493d77fecf70d75","row_count":45,"disposition_counts":{"external":3,"candidate":36,"guard_skip":6}},"02_03g4.sob":{"file":"02_03g4-stage-program.json","sha256":"3aa6d042fd2705ac2a38842cb6aa2fdec5ed15665da7b61f17ba690eaa1c4551","source_sha256":"aef7aca375d15ebe0964ba73e400dac571a9688240a4388a933d95be264c65ed","row_count":146,"disposition_counts":{"external":9,"candidate":123,"guard_skip":14}},"02_03h.sob":{"file":"02_03h-stage-program.json","sha256":"9a4d80b58de473bfecd03a6320f97fca1ff3bbc510d6291e9f27e435faeb07c2","source_sha256":"25b9e17bed1d5d3b10c010985398fda299dc6f903209868daf9a3f96cb6fa5d8","row_count":68,"disposition_counts":{"external":13,"candidate":54,"guard_skip":1}},"02_03i.sob":{"file":"02_03i-stage-program.json","sha256":"b3a3b6b3f285b70b8d56d920608f307ea8e3932731bbfe09bc07e2143c05e525","source_sha256":"399b7a476cba01e4e88ae8bb9c5dad030b0463be574c05cbdcbed70d67d639c4","row_count":241,"disposition_counts":{"external":19,"candidate":202,"guard_skip":20}},"02_03j.sob":{"file":"02_03j-stage-program.json","sha256":"1222b67646cbdabee1d27550e67544393c5ff0da4e34cf57a60f0b1c9c9be434","source_sha256":"5eb684cc1d178d24d690e03ecd1ecfae4455ac110bc68d8cc0ff4249c02a7231","row_count":113,"disposition_counts":{"external":23,"candidate":89,"guard_skip":1}}}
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
var actor_zooms:Dictionary={}
var background_tasks:Dictionary={}
var process_shader:Shader
var last_pc:=-1
var source_receipts:Dictionary={}
var texture_cache:Dictionary={}
var rule_shader:Shader
var strips_shader:Shader
var bound:=false
var scene_id:String=""
var entry_spec:Dictionary={}
var effect_tasks:Dictionary={}
var effect_nodes:Dictionary={}
var haze_shader:Shader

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
	rule_shader.code="shader_type canvas_item; uniform sampler2D rule_tex; uniform float progress; uniform float softness; void fragment(){vec4 p=texture(TEXTURE,UV);float m=texture(rule_tex,UV).r;float a=smoothstep(m-softness,m+softness,progress*(1.0+2.0*softness)-softness);COLOR=vec4(p.rgb,a);}"
	strips_shader=Shader.new()
	strips_shader.code="shader_type canvas_item; uniform sampler2D old_page; uniform int edge_rows; uniform bool from_center; void fragment(){ivec2 q=ivec2(int(clamp(UV.x*800.0,0.0,799.0)),int(clamp(UV.y*600.0,0.0,599.0)));bool upper=q.y<edge_rows;bool lower=q.y>=600-edge_rows;vec4 old=texture(old_page,UV);vec4 fresh=texture(TEXTURE,UV);if(upper||lower){int sy=upper?q.y+(300-edge_rows):q.y-(300-edge_rows);vec2 uv=(vec2(float(q.x),float(sy))+vec2(0.5))/vec2(800.0,600.0);COLOR=from_center?texture(old_page,uv):texture(TEXTURE,uv);}else{COLOR=from_center?fresh:old;}}"
	process_shader=Shader.new()
	process_shader.code="shader_type canvas_item; uniform int tone; uniform float blur_radius; uniform vec2 native_size; varying vec4 tint; void vertex(){tint=COLOR;} void fragment(){vec2 r=vec2(blur_radius)/native_size; vec4 c=texture(TEXTURE,UV); if(blur_radius>0.0){c=(c*4.0+texture(TEXTURE,UV+vec2(r.x,0.0))+texture(TEXTURE,UV-vec2(r.x,0.0))+texture(TEXTURE,UV+vec2(0.0,r.y))+texture(TEXTURE,UV-vec2(0.0,r.y)))/8.0;} float l=dot(c.rgb,vec3(0.299,0.587,0.114)); if(tone==1){c.rgb=vec3(l);} else if(tone==2){c.rgb=clamp(vec3(l*152.0/128.0+24.0/255.0,l,l*107.0/128.0-4.0/255.0),vec3(0.0),vec3(1.0));} else if(tone==3){c.rgb=vec3(1.0)-c.rgb;} COLOR=c*tint;}"
	haze_shader=Shader.new()
	haze_shader.code="""shader_type canvas_item;
uniform float elapsed_ms; uniform float period_ms; uniform float span; uniform float magnitude; uniform float strength;
void fragment(){vec2 canvas=vec2(800.0,600.0); float phase=floor(mod(elapsed_ms,max(period_ms,1.0))*span/max(period_ms,1.0));float row=mod(floor(UV.y*canvas.y)+phase,span);float shift=trunc(cos(6.28318530718*row/span)*magnitude*strength);vec2 dst=UV+vec2(shift)/canvas;if(any(lessThan(dst,vec2(0.0)))||any(greaterThanEqual(dst,vec2(1.0))))dst=UV;COLOR=texture(TEXTURE,dst);}"""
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
	if not FileAccess.file_exists(path):return false
	var data:Variant=JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or data.get("schema")!="prelude-source-stage-program/1":return false
	var pin:Dictionary=ProgramPins.get(data.get("scene",""),{})
	if pin.is_empty() or pin.source_sha256!=data.get("source_sha256") or pin.sha256!=FileAccess.get_sha256(path):return false
	SourceSha=pin.source_sha256
	scene_id=data.scene
	entry_spec=data.normal_entry_parent
	source_receipts={}
	last_pc=-1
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
	bound=rows.size()==int(pin.row_count)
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
	effect_nodes.erase(index)
	for child in node.get_children():
		PortraitHooks.drop(child)
		node.remove_child(child)
		child.queue_free()
	var bg:Dictionary=pages[index].background
	if bg.has("solid"):
		node.add_child(_rect_node(_solid(int(bg.solid)),Vector2.ZERO,CANVAS))
	elif bg.has("texture"):
		var pos:Vector2=bg.origin-bg.get("pan_origin",Vector2.ZERO)
		var scale_factor:float=float(bg.get("zoom",1.0))
		var center:Vector2=bg.get("zoom_center",Vector2(400,300))
		if scale_factor!=1.0:pos=Vector2(400,300)-(center-bg.origin)*scale_factor
		var n:=_rect_node(bg.texture,pos,bg.size*scale_factor)
		n.rotation_degrees=float(bg.get("angle",0.0))
		if bg.has("native_rot_offset"):
			n.position+=bg.native_rot_offset
			n.pivot_offset=Vector2(400,300)-pos
			n.rotation_degrees=-float(bg.get("native_rot_angle",0.0))
		_apply_processing(n,int(bg.get("processing_word",0)),bg.size)
		node.add_child(n)
	if node.get_child_count()>0:
		node.get_child(0).set_meta("unshaken_position",node.get_child(0).position)
	_render_effect(index,node)
	var actor_rows:Array=pages[index].actors.values()
	actor_rows.sort_custom(func(a:Dictionary,b:Dictionary)->bool:return int(a.rank)<int(b.rank))
	for a:Dictionary in actor_rows:
		var pos:Vector2=a.position
		var native_size:Vector2=a.size
		var k:=_motion_key(index,int(a.get("slot",0)))
		if actor_zooms.has(k):
			var z:Dictionary=actor_zooms[k]
			var phase:=clampf(float(clock_ms-z.start)/float(z.duration_ms),0.0,1.0)
			var factor:=1.0+(float(z.scale)-1.0)*sin(PI*phase)
			var scaled:=native_size*factor
			pos+=(native_size-scaled)/2.0
			native_size=scaled
		var n:=_rect_node(a.texture,pos,native_size)
		n.modulate.a=float(a.alpha)/255.0
		_apply_processing(n,int(a.get("processing_word",0)),a.size)
		node.add_child(n)
		if a.has("source_bookmark_picture") and int(a.get("processing_word",0)) == 0:
			var slot_key := str(a.get("slot",pages[index].actors.find_key(a)))
			PortraitHooks.offer(self,n,a,"%d/%s"%[index,slot_key],"prelude",null,displays[index])

func _apply_processing(n:TextureRect,word:int,native_size:Vector2)->void:
	if word==0:return
	var mat:=ShaderMaterial.new()
	mat.shader=process_shader
	mat.set_shader_parameter("tone",word&65535)
	mat.set_shader_parameter("blur_radius",float(word>>16))
	mat.set_shader_parameter("native_size",native_size)
	n.material=mat

func _page(group:int)->int:
	return front if group==0 else 1-front

func _finish_transition()->void:
	var has_main:=not transition.is_empty() or not quake.is_empty()
	if quake.get("background_only",false):
		_reset_bg_shake(int(quake.get("owner_page",front)))
	transition={}
	quake={}
	if has_main:
		_show_front()
		_layout()

func _start_transition(ms:int,kind:String,mask:Dictionary={},rule_width:int=32,direction:int=2,from_center:bool=false) -> void:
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
		mat.set_shader_parameter("softness",clampf(float(rule_width)/255.0*0.5,0.004,1.0))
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
	elif kind=="scroll":
		displays[front].material=null
		displays[front].modulate.a=1.0
	else:
		displays[front].material=null
		displays[front].modulate.a=0.0
	transition={"old":old,"new":front,"start":clock_ms,"duration_ms":ms,"kind":kind,"direction":direction,"from_center":from_center}
	if kind=="scroll":_update_transition()

func _update_transition()->void:
	if not quake.is_empty():
		var p:=clampf(float(clock_ms-quake.start)/float(quake.duration_ms),0.0,1.0)
		_layout()
		var scalar:=minf(size.x/CANVAS.x,size.y/CANVAS.y)
		var offset:=Vector2(quake.x,quake.y)*sin(p*TAU*7.0)*lerpf(1.0,float(quake.get("remaining_ratio",0.0)),p)*scalar
		if quake.get("background_only",false):
			var node:Control=page_nodes[int(quake.owner_page)]
			if node.get_child_count()>0:
				var bg:Control=node.get_child(0)
				bg.position=bg.get_meta("unshaken_position",bg.position)+offset/maxf(scalar,0.001)
		else:displays[front].position+=offset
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
	elif transition.kind=="scroll":
		_layout()
		var width:float=displays[front].size.x
		var sign_dir:float=1.0 if int(transition.direction)==2 else -1.0
		displays[int(transition.old)].position.x-=width*progress*sign_dir
		displays[front].position.x+=width*(1.0-progress)*sign_dir
	else:
		displays[front].modulate.a=progress
	if progress>=1.0:_finish_transition()

func _motion_key(index:int,slot:int)->String:
	return "%d:%d"%[index,slot]

func _stop_motion(index:int,slot:int)->void:
	motions.erase(_motion_key(index,slot))
	actor_zooms.erase(_motion_key(index,slot))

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
	for k:String in actor_zooms.keys():
		var z:Dictionary=actor_zooms[k]
		dirty[int(z.index)]=true
		if clock_ms-float(z.start)>=float(z.duration_ms):actor_zooms.erase(k)
	for idx:int in background_tasks.keys():
		var t:Dictionary=background_tasks[idx]
		var phase:=clampf(float(clock_ms-t.start)/float(t.duration_ms),0.0,1.0)
		var bg:Dictionary=pages[idx].background
		if t.get("kind")=="native_rotation":
			bg.zoom=lerpf(float(t.from_scale),float(t.to_scale),phase)
			bg.zoom_center=Vector2(400,300)
			bg.native_rot_offset=t.from_offset.lerp(t.to_offset,phase)
			bg.native_rot_angle=lerpf(float(t.from_angle),float(t.to_angle),phase)
		elif t.get("kind")=="pan":
			bg.pan_origin=t.from_origin.lerp(t.to_origin,phase if t.get("linear",false) else smoothstep(0.0,1.0,phase))
		elif t.get("kind")=="swing":
			bg.pan_origin=t.from_origin+Vector2(25.0*sin(TAU*smoothstep(0.0,1.0,phase)),0.0)
			if phase>=1.0:bg.pan_origin=t.from_origin
		else:
			bg.zoom=lerpf(float(t.from_scale),float(t.to_scale),phase)
			bg.zoom_center=t.from_center.lerp(t.to_center,phase)
			bg.angle=lerpf(float(t.from_angle),float(t.to_angle),phase)
		dirty[idx]=true
		if phase>=1.0:background_tasks.erase(idx)
	for idx:int in dirty:rerender(idx)
	for idx:int in effect_tasks.keys():_sample_effect(idx)

func _await_transition()->void:
	await get_tree().process_frame
	while not transition.is_empty() or not quake.is_empty():await get_tree().process_frame

func _await_motion(index:int,slot:int)->void:
	await get_tree().process_frame
	while motions.has(_motion_key(index,slot)) or actor_zooms.has(_motion_key(index,slot)):await get_tree().process_frame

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
	background_tasks.erase(idx)
	effect_tasks.erase(idx)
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
	actor.slot=slot
	actor.processing_word=old.get("processing_word",0)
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

func _source_entry_ok(context:Dictionary)->bool:
	if context.get("reference_mode")!=true or context.get("allow_source_original")!=true:return false
	if context.get("source_scene")!=scene_id or context.get("source_visit")!=1:return false
	var incoming:Variant=context.get("source_entry")
	if not incoming is Dictionary:return false
	if entry_spec.has("call_pc"):
		return incoming.get("scene")==entry_spec.scene and incoming.get("call_pc")==entry_spec.call_pc and incoming.get("chapter_selection")==entry_spec.requires_actual_chapter_selection_index
	for prior:Dictionary in entry_spec.get("source_predecessors",[]):
		if incoming.get("scene")==prior.scene and incoming.get("H50_pc")==prior.H50_pc and incoming.get("H1_pc")==prior.H1_pc and (prior.choice_rows.is_empty() or incoming.get("choice_row") in prior.choice_rows):return true
	return false

func _row_guard(row:Dictionary,context:Dictionary)->bool:
	for req:Dictionary in row.get("guard_requirements",[]):
		var p:Dictionary=req.get("proof",{})
		if p.get("kind")=="static_signed_ge":
			if bool(p.comparison_result)!=(req.required_result=="nonzero"):return false
		elif p.get("kind")=="actual_global_nonzero":
			var flags:Dictionary=context.flags
			var k:String=str(int(p.flag))
			if not flags.has(k) or (int(flags[k])!=0)!=(req.required_result=="nonzero"):return false
		else:return false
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
	if not _gate(context) or not _source_entry_ok(context):return _receipt(row,"prelude_stage_hold","actual source normal flags/effect settings not admitted")
	if not _row_guard(row,context):return _receipt(row,"prelude_stage_hold","source branch does not admit this pc")
	if row.get("disposition")=="guard_skip":
		var skip:=_receipt(row,"prelude_stage_guard_skipped","immutable signed -1 >= 0 is false",{"source_guard_proven":true})
		last_pc=pc
		source_receipts[pc]=skip.duplicate(true)
		return skip
	if row.get("disposition") in ["hold","external"]:return _receipt(row,"prelude_stage_hold",row.get("hold_reason","unresolved"))
	var a:Dictionary=row.args
	var m:String=row.method
	var idx:int=_page(int(a.get("group",0)))
	var slot:int=int(a.get("slot",0))
	var detail:Dictionary={}
	match m:
		"shot_numbered","shot_named","bg_prepare":
			var tex:Dictionary={"solid":int(a.solid)} if a.has("solid") else _load_asset(a.asset_key,context)
			if tex.is_empty():return _receipt(row,"prelude_stage_hold","exact source media unavailable: "+a.get("asset_key",""))
			var mask:Dictionary={}
			if a.get("transition")=="rule":
				mask=_load_asset(a.rule_key,context)
				if mask.is_empty():return _receipt(row,"prelude_stage_hold","exact rule mask unavailable")
			_finish_transition()
			background_tasks.erase(idx)
			effect_tasks.erase(idx)
			pages[idx].background=tex.duplicate(true)
			if tex.has("texture"):
				pages[idx].background.pan_origin=_default_crop(pages[idx].background)
				pages[idx].background.processing_word=int(a.get("processing_word",0))
			if a.get("clear_actors",false):_clear_actors(idx)
			rerender(idx)
			if m!="bg_prepare":_start_transition(int(a.duration_ms),a.transition,mask,int(a.get("rule_width",32)),2,a.get("from_center",false))
			detail={"asset_key":a.get("asset_key","source_solid_black"),"media_fidelity":tex.get("media_fidelity","native_source_color"),"transition_sampling":"approximate","transition_kind":a.get("transition","prepare"),"from_center":a.get("from_center",false)}
		"solid_prepare":
			_finish_transition()
			background_tasks.erase(idx)
			effect_tasks.erase(idx)
			pages[idx].background={"solid":int(a.packed_color)}
			rerender(idx)
		"copy":_copy()
		"clear_group":
			_finish_transition()
			_clear_actors(idx)
			rerender(idx)
		"cross":
			var mask:Dictionary={}
			if a.transition=="rule":
				mask=_load_asset(a.rule_key,context)
				if mask.is_empty():return _receipt(row,"prelude_stage_hold","exact rule mask unavailable")
			_start_transition(int(a.duration_ms),a.transition,mask,int(a.get("rule_width",32)),2,a.get("from_center",false))
			if a.get("wait_inline")==true:await _await_transition()
		"quake":
			_finish_transition()
			quake={"start":clock_ms,"duration_ms":int(a.duration_ms),"x":float(a.x),"y":float(a.y),"remaining_ratio":a.get("remaining_ratio",0.0),"background_only":bool(a.get("background_only",false)),"owner_page":front}
			detail={"source_owner":a.owner,"quake_sampling":"approximate_oscillation","background_only":a.get("background_only",false)}
		"stage_wait":
			await _await_transition()
			detail["transition_completed"]=transition.is_empty() and quake.is_empty()
		"fade_solid":
			_finish_transition()
			effect_tasks.erase(idx)
			pages[idx].background={"solid":int(a.packed_color)}
			_clear_actors(idx)
			rerender(idx)
			_start_transition(int(a.duration_ms),a.transition)
		"scroll":
			_start_transition(int(a.duration_ms),"scroll",{},32,int(a.direction))
			if a.get("wait_inline")==true:await _await_transition()
			detail["transition_sampling"]="same_engine_scroll_preview"
		"flash":
			_finish_transition()
			var spare:=1-front
			background_tasks.erase(spare)
			effect_tasks.erase(spare)
			pages[spare].background={"solid":int(a.color)}
			_clear_actors(spare)
			rerender(spare)
			_start_transition(maxi(1,int(a.duration_ms)/2),"cross")
			await _await_transition()
			_start_transition(maxi(1,int(a.duration_ms)-int(a.duration_ms)/2),"cross")
			await _await_transition()
			detail={"sampling":"two_cross_flash_preview","source_spare_clear":true}
		"actor_clear_slot":
			_finish_transition()
			_stop_motion(idx,slot)
			pages[idx].actors.erase(slot)
			rerender(idx)
		"actor_motion_direct":
			if context.get("allow_approximate_motion")!=true:return _receipt(row,"prelude_stage_hold","native Prelude motion kernel unavailable")
			if not pages[idx].actors.has(slot):return _receipt(row,"prelude_stage_hold","actor motion target absent")
			var plan:Dictionary=Motion.compile_motion(a.motion,0)
			if not plan.get("ok",false):return _receipt(row,"prelude_stage_hold",plan.get("reason","motion syntax"))
			if a.get("finalize_prior"): _finish_transition()
			var actor:Dictionary=pages[idx].actors[slot]
			_stop_motion(idx,slot)
			var geometry:Dictionary={"origin":Vector2i(actor.origin),"size":Vector2i(actor.size),"screen":Vector2i(800,600)}
			var end:Dictionary=Motion.endpoint(plan,{"position":Vector2i(actor.position),"alpha":int(actor.alpha),"layer":null},geometry,true)
			if not end.get("ok",false):return _receipt(row,"prelude_stage_hold","direct motion endpoint unavailable")
			actor.position=Vector2(end.position)
			actor.logical_anchor=actor.position-actor.origin+Vector2(400,0)
			actor.alpha=end.alpha
			if end.get("layer") in ["f","b"]:_change_rank(idx,slot,end.layer=="f")
			rerender(idx)
			detail={"source_motion":a.motion,"motion_sampling":"same_engine_endpoint_preview"}
		"actor_clear_slot_cross":
			_copy()
			var spare:=1-front
			_stop_motion(spare,slot)
			pages[spare].actors.erase(slot)
			rerender(spare)
			_start_transition(int(a.duration_ms),a.transition)
		"actor_processing":
			if not pages[idx].actors.has(slot):return _receipt(row,"prelude_stage_hold","actor processing target absent")
			_finish_transition()
			var actor:Dictionary=pages[idx].actors[slot]
			actor.processing_word=int(a.word)
			rerender(idx)
			detail["sampling"]="same_engine_approximate_processing"
		"background_processing":
			if not pages[idx].background.has("texture"):return _receipt(row,"prelude_stage_hold","background processing target absent")
			_finish_transition()
			pages[idx].background.processing_word=int(a.word)
			rerender(idx)
			detail["sampling"]="same_engine_approximate_processing"
		"background_absolute":
			if not pages[idx].background.has("texture"):return _receipt(row,"prelude_stage_hold","background pan target absent")
			_finish_transition()
			background_tasks.erase(idx)
			if a.has("crop_origin"):
				var bg:Dictionary=pages[idx].background
				if bg.get("asset_key")!=a.required_asset_key or bg.get("size")!=_vec(a.required_native_size):return _receipt(row,"prelude_stage_hold","exact source crop asset identity or geometry mismatch")
				bg.pan_origin=_vec(a.crop_origin)
				detail["source_crop_origin"]=a.crop_origin
			else:pages[idx].background.pan_origin=_default_crop(pages[idx].background)-Vector2(a.x,a.y)
			rerender(idx)
		"background_pan","background_pan_motion":
			var bg:Dictionary=pages[idx].background
			if not bg.has("texture"):return _receipt(row,"prelude_stage_hold","background motion target absent")
			if a.has("required_asset_key"):
				if bg.get("asset_key")!=a.required_asset_key or bg.get("size")!=_vec(a.required_native_size):return _receipt(row,"prelude_stage_hold","exact source pan asset identity or geometry mismatch")
				_finish_transition()
				background_tasks.erase(idx)
				var current:Vector2=bg.get("pan_origin",_default_crop(bg))
				var limit:Vector2=(bg.size-CANVAS).max(Vector2.ZERO)
				var target:=current
				match String(a.symbol):
					"a0 u":target.y=0.0
					"a0 d","d":target.y=limit.y
					"-14":target.y=clampf(current.y-14.0*25.0,0.0,limit.y)
					_:return _receipt(row,"prelude_stage_hold","source exact literal unbound")
				background_tasks[idx]={"kind":"pan","start":clock_ms,"duration_ms":int(a.duration_ms),"from_origin":current,"to_origin":target,"linear":String(a.symbol).begins_with("a0 ")}
				detail={"source_motion":a.symbol,"source_pan_from":[current.x,current.y],"source_pan_endpoint":[target.x,target.y],"sampling":a.sampling}
			elif a.symbol=="$":
				_finish_transition()
				background_tasks.erase(idx)
				var current:Vector2=bg.get("pan_origin",_default_crop(bg))
				background_tasks[idx]={"kind":"swing","start":clock_ms,"duration_ms":int(a.duration_ms),"from_origin":current}
				detail={"source_motion":"$","source_pan_endpoint":[current.x,current.y],"sampling":"same_engine_approximate_horizontal_bg_swing"}
			else:
				if not _bg39(bg) or a.symbol not in ["u","d"]:return _receipt(row,"prelude_stage_hold","source directional 800x1200 crop admission absent")
				_finish_transition()
				background_tasks.erase(idx)
				var target:=Vector2(0,0 if a.symbol=="u" else 600)
				if m=="background_pan_motion":
					background_tasks[idx]={"kind":"pan","start":clock_ms,"duration_ms":int(a.duration_ms),"from_origin":bg.get("pan_origin",_default_crop(bg)),"to_origin":target}
				else:bg.pan_origin=target
				rerender(idx)
				detail={"source_pan_endpoint":[target.x,target.y],"source_geometry":"same source helper exact native 800x1200 crop; BG39 video confirmed","sampling":"approximate_tween"}
		"background_zoom":
			if not pages[idx].background.has("texture"):return _receipt(row,"prelude_stage_hold","background zoom target absent")
			_finish_transition()
			background_tasks.erase(idx)
			pages[idx].background.zoom=float(a.scale)
			pages[idx].background.zoom_center=Vector2(a.x,a.y)
			rerender(idx)
			detail["sampling"]="approximate_camera_center_projection"
		"background_transform":
			if not pages[idx].background.has("texture"):return _receipt(row,"prelude_stage_hold","background transform target absent")
			_finish_transition()
			var bg:Dictionary=pages[idx].background
			background_tasks[idx]={"start":clock_ms,"duration_ms":int(a.duration_ms),"from_scale":float(bg.get("zoom",1.0)),"to_scale":float(a.scale),"from_center":bg.get("zoom_center",Vector2(400,300)),"to_center":bg.get("pan_origin",Vector2.ZERO)+Vector2(400,300) if float(a.scale)==1.0 else Vector2(a.x,a.y),"from_angle":float(bg.get("angle",0.0)),"to_angle":float(a.angle)}
			detail["sampling"]="approximate_camera_center_projection"
		"background_haze","background_paper":
			if not pages[idx].background.has("texture"):return _receipt(row,"prelude_stage_hold","effect physical background absent")
			var t:=a.duplicate(true)
			t["start"]=clock_ms
			t["kind"]="haze" if m=="background_haze" else "paper"
			if m=="background_paper":
				var frames:Array=[]
				for key:String in a.asset_keys:
					var media:=_load_asset(key,context)
					if media.is_empty() or int(media.size.x)%24!=0:return _receipt(row,"prelude_stage_hold","exact paper atlas unavailable")
					frames.append(media)
				t["frames"]=frames
			effect_tasks[idx]=t
			rerender(idx)
			detail={"source_group":a.group,"physical_page":idx,"sampling":a.sampling}
		"background_effect_release":
			if not effect_tasks.has(idx):return _receipt(row,"prelude_stage_hold","release source effect target absent")
			effect_tasks[idx]["release"]=clock_ms
			detail={"physical_page":idx,"source_release_raw":a.raw}
		"background_effect_stop":
			if not effect_tasks.has(idx):return _receipt(row,"prelude_stage_hold","stop source effect target absent")
			effect_tasks.erase(idx)
			rerender(idx)
			detail={"physical_page":idx,"source_stop_raw":a.raw}
		"background_rotation":
			if not pages[idx].background.has("texture"):return _receipt(row,"prelude_stage_hold","rotation background absent")
			_finish_transition()
			var bg:Dictionary=pages[idx].background
			background_tasks[idx]={"kind":"native_rotation","start":clock_ms,"duration_ms":int(a.duration_ms),"from_scale":float(bg.get("zoom",1.0)),"to_scale":float(a.scale),"from_offset":bg.get("native_rot_offset",Vector2.ZERO),"to_offset":Vector2(a.x,a.y),"from_angle":float(bg.get("native_rot_angle",0.0)),"to_angle":float(a.angle_degrees)}
			detail={"native_angle_word":a.angle_word,"curve_literal":a.curve_literal,"duration_ms":a.duration_ms,"sampling":a.sampling}
		"background_wait":
			await get_tree().process_frame
			while background_tasks.has(idx):await get_tree().process_frame
			detail["background_task_completed"]=true
		"actor_zoom":
			if not pages[idx].actors.has(slot):return _receipt(row,"prelude_stage_hold","actor zoom target absent")
			_finish_transition()
			_stop_motion(idx,slot)
			actor_zooms[_motion_key(idx,slot)]={"start":clock_ms,"duration_ms":int(a.duration_ms),"scale":float(a.scale),"index":idx,"slot":slot}
			detail["sampling"]="approximate_native_pulse"
		"actor_clear_cross":
			_copy()
			_clear_actors(1-front)
			rerender(1-front)
			_start_transition(int(a.duration_ms),a.transition)
		"actor_prepare":
			var tex:=_load_asset(a.asset_key,context)
			if tex.is_empty():return _receipt(row,"prelude_stage_hold","exact actor media unavailable: "+a.asset_key)
			detail={"native_query_reference_result":_actor(idx,slot,tex),"asset_key":a.asset_key,"media_fidelity":tex.media_fidelity}
		"actor_place":
			if not _place(idx,slot,int(a.placement),int(a.mode)):return _receipt(row,"prelude_stage_hold","actor placement not admitted")
		"actor_raise","actor_lower":
			if not pages[idx].actors.has(slot):return _receipt(row,"prelude_stage_hold","actor rank target absent")
			_finish_transition()
			_change_rank(idx,slot,m=="actor_raise")
			rerender(idx)
			detail["source_rank"]=5 if m=="actor_raise" else 0
		"actor_pose_cross":
			var tex:=_load_asset(a.asset_key,context)
			if tex.is_empty():return _receipt(row,"prelude_stage_hold","exact actor pose media unavailable: "+a.asset_key)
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
	if not _gate(context) or not _source_entry_ok(context):return {"ok":false,"status":"prelude_stage_hold","reason":"source return context unavailable"}
	return {"ok":true,"status":"prelude_stage_no_external_finalize"}

func _bg39(bg:Dictionary)->bool:
	var key:String=bg.get("asset_key","")
	return (key.begins_with("Prelude:PIC.LPK/bg39") or key.begins_with("Prelude:PIC.LPK/bg44") or key.begins_with("Prelude:PIC.LPK/bg45")) and key.ends_with(".elg") and bg.get("size")==Vector2(800,1200)

func _default_crop(bg:Dictionary)->Vector2:
	# Original BG39 family native 800x1200 loads lower gate at logical 0,0;
	# P2 651.572s compared exact original source crop y600. Source u selects y0.
	return Vector2(0,600) if _bg39(bg) else Vector2.ZERO

func _state_page(index:int)->Dictionary:
	var p:Dictionary=pages[index]
	var bg:Dictionary=p.background
	var out:Dictionary={"background":{"solid":bg.solid} if bg.has("solid") else {"asset_key":bg.asset_key,"origin":[bg.origin.x,bg.origin.y],"size":[bg.size.x,bg.size.y],"media_fidelity":bg.media_fidelity,"pan_origin":[bg.get("pan_origin",Vector2.ZERO).x,bg.get("pan_origin",Vector2.ZERO).y],"zoom":bg.get("zoom",1.0),"processing_word":bg.get("processing_word",0)},"actors":{}}
	for slot:int in p.actors:
		var a:Dictionary=p.actors[slot]
		out.actors[str(slot)]={"asset_key":a.asset_key,"rect":[a.position.x,a.position.y,a.size.x,a.size.y],"source_origin":[a.origin.x,a.origin.y],"processing_word":a.get("processing_word",0),"logical_anchor":[a.get("logical_anchor",Vector2(400,0)).x,a.get("logical_anchor",Vector2(400,0)).y],"alpha":a.alpha,"rank":a.rank,"media_fidelity":a.media_fidelity}
	return out

func snapshot()->Dictionary:
	return {"schema":"prelude-stage-snapshot/1","source_sha256":SourceSha,"last_pc":last_pc,"front":_state_page(front),"spare":_state_page(1-front),"transition_active":not transition.is_empty(),"transition":transition.duplicate(true),"quake_active":not quake.is_empty(),"quake":quake.duplicate(true),"active_motion_slots":motions.keys(),"active_actor_zooms":actor_zooms.keys(),"active_background_tasks":background_tasks.keys(),"active_effect_pages":effect_tasks.keys(),"clock_ms":clock_ms,"native_canvas":[800,600],"visual_sampling":"approximate"}

# Physical-page-owned effects. Native curves and particle pool RNG are approximations.
func _render_effect(idx:int,node:Control)->void:
	if not effect_tasks.has(idx):return
	var t:Dictionary=effect_tasks[idx]
	if t.kind=="haze":
		if node.get_child_count()==0:return
		var n:TextureRect=node.get_child(0)
		var mat:=ShaderMaterial.new()
		mat.shader=haze_shader
		mat.set_shader_parameter("span",float(t.span))
		mat.set_shader_parameter("period_ms",float(t.period_ms))
		mat.set_shader_parameter("magnitude",float(t.wave[2]))
		n.material=mat
		effect_nodes[idx]={"mat":mat}
	else:
		var nodes:Array=[]
		for i:int in range(int(t.amount)):
			var media:Dictionary=t.frames[i%8]
			var atlas:=AtlasTexture.new()
			atlas.atlas=media.texture
			var size:=Vector2(media.size.x/24.0,media.size.y)
			atlas.region=Rect2(Vector2.ZERO,size)
			var n:=_rect_node(atlas,Vector2.ZERO,size)
			node.add_child(n)
			nodes.append(n)
		effect_nodes[idx]={"nodes":nodes}
	_sample_effect(idx)

func _sample_effect(idx:int)->void:
	if not effect_tasks.has(idx) or not effect_nodes.has(idx):return
	var t:Dictionary=effect_tasks[idx]
	var n:Dictionary=effect_nodes[idx]
	var elapsed:float=maxf(0.0,clock_ms-float(t.start))
	if t.kind=="haze":
		var strength:=clampf(elapsed/float(t.rise_ms),0.0,1.0)
		if t.has("release"):strength*=clampf(1.0-(clock_ms-float(t.release))/float(t.fall_ms),0.0,1.0)
		n.mat.set_shader_parameter("elapsed_ms",elapsed)
		n.mat.set_shader_parameter("strength",strength)
	else:
		for i:int in range(n.nodes.size()):
			var sprite:TextureRect=n.nodes[i]
			var t0:float=maxf(0.0,elapsed-float(i)*55.0)
			sprite.visible=elapsed>=float(i)*55.0
			var x:float=fposmod(float(i*137)+t0*0.047,820.0)-10.0
			var y:float=fposmod(t0*(0.17+float(i%5)*0.025),630.0)-16.0
			sprite.position=Vector2(x,y)
			var atlas:AtlasTexture=sprite.texture
			var w:float=atlas.region.size.x
			atlas.region.position.x=float(int(t0/33.333+i)%24)*w

func _reset_bg_shake(idx:int)->void:
	if idx<0 or idx>=page_nodes.size():return
	var node:Control=page_nodes[idx]
	if node.get_child_count()>0:
		var bg:Control=node.get_child(0)
		bg.position=bg.get_meta("unshaken_position",bg.position)
