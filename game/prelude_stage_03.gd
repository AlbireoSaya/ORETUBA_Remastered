extends Control
const HDPrelude := preload("res://formal/hd_prelude.gd")
const FastLedger=preload("res://fast/ledger.gd")
const FastArt := preload("res://fast/art.gd")

const PreludeH75 := preload("res://formal/prelude_h75_background.gd")
## Source-pinned normal-route visual projection. Native geometry, actual textures;
## realtime transition/motion samples are intentionally approximate.
var SourceSha:String=""
const ProgramPins={"03_01a.sob":{"file":"03_01a-stage-program.json","sha256":"8f90d409db2399249dd08ce97fff8f6a96f17fcbade94a920bfd85005d84812e","source_sha256":"69ca47cee531982d553d449988e3fa7e86a7e50de18b16cfcb6b4c84af5c2fed","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":11,"disposition_counts":{"external":4,"candidate":7}},"03_02a.sob":{"file":"03_02a-stage-program.json","sha256":"7c09782c7e877be52b65252c6d4ea2d129d9abffd694acbfc4d11ae7bf32779a","source_sha256":"7d4f4eefccff13cc1132ec14f51339525c962fbc559470275a92efa55bc9307c","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":351,"disposition_counts":{"external":7,"candidate":330,"guard_skip":11,"hold":3}},"03_02b.sob":{"file":"03_02b-stage-program.json","sha256":"6ccb6558a39688b8abd4ed97c8d1c9ada7a7b284e3f23d49d17c5b9eaf38cff8","source_sha256":"c91fc710e69696297520e481260504fad491e2104ffd8c29123c5be3a18a13d1","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":552,"disposition_counts":{"external":9,"candidate":482,"guard_skip":61}},"03_03a.sob":{"file":"03_03a-stage-program.json","sha256":"34f7abc5c241278f3f8643297da013257c9ccd4d4e660ef7112a799efb1f0aae","source_sha256":"8f95c53bdfc9ab7aecee24109a15a4cc0c0b63489c6f726d827abf29b01d3a8c","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":156,"disposition_counts":{"external":8,"candidate":142,"guard_skip":6}},"03_03b.sob":{"file":"03_03b-stage-program.json","sha256":"04eccb0aa1a902edef728f3ec2bc503665455e461f9efc89335ad500b686608d","source_sha256":"a2249dc953a053b3fa5572aca73d0f4fa371eec7cd161700b57469fafb1d008e","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":123,"disposition_counts":{"external":2,"candidate":116,"guard_skip":5}},"03_03c1.sob":{"file":"03_03c1-stage-program.json","sha256":"43814949e40980e439bcdbba156b3910a46e52fb3f2cef780cde1cd2ed8e1aba","source_sha256":"060bb48c2b594d959e4eca54f9b7ad72f3a16271b5bada026510321a59b95df2","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":37,"disposition_counts":{"external":4,"candidate":33}},"03_03c2.sob":{"file":"03_03c2-stage-program.json","sha256":"71d9b14485c8bef337027444dee05f9e97bb38f8e8a9a3003700178f12afeab4","source_sha256":"b76681c8e50dc42c92793d14f1d2852344e11e2ca418d63288b16803f01cb85f","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":40,"disposition_counts":{"external":4,"candidate":33,"guard_skip":3}},"03_03d.sob":{"file":"03_03d-stage-program.json","sha256":"be691ed077d94443d2f43ae639014a5f85d4287a7c78763946c6e89167abeace","source_sha256":"e9e27af031c862ad6b8c1c86e30a3a7dd382bb80906276983a8f6e2ce7562997","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":158,"disposition_counts":{"external":4,"candidate":146,"guard_skip":7,"hold":1}},"03_03e.sob":{"file":"03_03e-stage-program.json","sha256":"824308835ad575881a7b6d0a08653299427dde02a6c3e81e8fe4eedb98de6cd3","source_sha256":"77132c0a4c0d44539d54f2c2e5b660722f7687ed31ef192f16c17943c1c78630","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":370,"disposition_counts":{"external":7,"candidate":328,"guard_skip":35}},"03_03f.sob":{"file":"03_03f-stage-program.json","sha256":"1d60312e1da3346b438222ea8398dd2ba9ce07739821e9000155d068fb8fd9c2","source_sha256":"65702642fcab102df9d7fdceafb392fb761009774c6d2351a71bee3f44c6803e","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":65,"disposition_counts":{"external":4,"candidate":59,"guard_skip":2}},"03_03g.sob":{"file":"03_03g-stage-program.json","sha256":"34c61edf381aeae4289c32263293529d25d4de49249bd1d53fc55c2e0d890c3e","source_sha256":"99c6b67f7907c80e6f00708a00c086b2ced2c352091bafe448ebe1bf1491eda2","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":306,"disposition_counts":{"external":7,"candidate":273,"guard_skip":26}},"03_03h.sob":{"file":"03_03h-stage-program.json","sha256":"7bdff6aa083dfa82284a7758d018ba1ce6a2266c22032685c02e11e28e27d09a","source_sha256":"bb4d0d75e7bbe3d3ac69145e2247f5c8f9553404ae5e0ceab14cb9ce578a7b21","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":140,"disposition_counts":{"external":6,"candidate":132,"guard_skip":2}},"03_03i.sob":{"file":"03_03i-stage-program.json","sha256":"c9a614ff80f09ae728b5b19ba6f0e481d9ee11afee76c3428f85f0e05e5da5b9","source_sha256":"622484572fe5d8cb9da9532b0b24cbbfc53567ac64ae5a713874eec32d8915b7","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":187,"disposition_counts":{"external":6,"candidate":177,"guard_skip":4}},"03_03j1.sob":{"file":"03_03j1-stage-program.json","sha256":"7fe1219da66eeb0225225c874978e5ca94018eb966973a93f10bc944fd8488dd","source_sha256":"dc8f90ec1ddc8fb4d2ae54d3ede44e2944e8fbc6177bc1a815f38b41f38aad5b","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":8,"disposition_counts":{"external":2,"candidate":6}},"03_03j2.sob":{"file":"03_03j2-stage-program.json","sha256":"47fca73212b9ff2c85f4b39be6bc50b9328abc89f4636a7360cd7f045d434ee5","source_sha256":"15bfc91716d2fd2fc8989606be48a27d7913f492268eb514958e83800a4478b1","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":23,"disposition_counts":{"external":2,"candidate":20,"guard_skip":1}},"03_03k.sob":{"file":"03_03k-stage-program.json","sha256":"2c5756d66fabaebe5e447e5adf6c54dc119081343b930e1bf7a851fab0282b03","source_sha256":"2b13e8a996f73e8e162e631fa292125857d081a120683bc1fa34cee65cefe041","mapping_sha256":"aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b","row_count":44,"disposition_counts":{"external":5,"candidate":37,"guard_skip":2}}}
const Motion=preload("res://prelude_motion_model.gd")
const MotionTask=preload("res://prelude_motion_task.gd")
const H110420Visual=preload("res://formal/prelude_h110420_visual_extension.gd")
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
var _sideways_clip:Control
var _sideways_image:TextureRect
var motions:Dictionary={}
var actor_zooms:Dictionary={}
var actor_page_known:Array=[false,false]
var background_tasks:Dictionary={}
var haze_tasks:Dictionary={}
var haze_shader:Shader
var rotation_shader:Shader
var process_shader:Shader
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
	rule_shader.code="shader_type canvas_item; uniform sampler2D rule_tex; uniform float progress; uniform float softness; void fragment(){vec4 p=texture(TEXTURE,UV);float m=texture(rule_tex,UV).r;float a=smoothstep(m-softness,m+softness,progress*(1.0+2.0*softness)-softness);COLOR=vec4(p.rgb,a);}"
	strips_shader=Shader.new()
	strips_shader.code="shader_type canvas_item; uniform sampler2D old_page; uniform int edge_rows; uniform bool from_center; void fragment(){ivec2 q=ivec2(int(clamp(UV.x*800.0,0.0,799.0)),int(clamp(UV.y*600.0,0.0,599.0)));bool upper=q.y<edge_rows;bool lower=q.y>=600-edge_rows;vec4 old=texture(old_page,UV);vec4 fresh=texture(TEXTURE,UV);if(upper||lower){int sy=upper?q.y+(300-edge_rows):q.y-(300-edge_rows);vec2 uv=(vec2(float(q.x),float(sy))+vec2(0.5))/vec2(800.0,600.0);COLOR=from_center?texture(old_page,uv):texture(TEXTURE,uv);}else{COLOR=from_center?fresh:old;}}"
	process_shader=Shader.new()
	process_shader.code="shader_type canvas_item; uniform int tone; uniform float blur_radius; uniform vec2 native_size; varying vec4 tint; void vertex(){tint=COLOR;} void fragment(){vec2 r=vec2(blur_radius)/native_size; vec4 c=texture(TEXTURE,UV); if(blur_radius>0.0){c=(c*4.0+texture(TEXTURE,UV+vec2(r.x,0.0))+texture(TEXTURE,UV-vec2(r.x,0.0))+texture(TEXTURE,UV+vec2(0.0,r.y))+texture(TEXTURE,UV-vec2(0.0,r.y)))/8.0;} float l=dot(c.rgb,vec3(0.299,0.587,0.114)); if(tone==1){c.rgb=vec3(l);} else if(tone==2){c.rgb=clamp(vec3(l*152.0/128.0+24.0/255.0,l,l*107.0/128.0-4.0/255.0),vec3(0.0),vec3(1.0));} else if(tone==3){c.rgb=vec3(1.0)-c.rgb;} COLOR=c*tint;}"
	haze_shader=Shader.new()
	haze_shader.code="shader_type canvas_item; uniform float strength; uniform float phase; uniform float span; uniform vec2 native_size; void fragment(){ vec2 p=UV; p.x+=strength*0.018*sin(p.y*native_size.y/max(span,1.0)*6.2831853+phase); p.y+=strength*0.004*sin(p.x*12.0-phase); COLOR=texture(TEXTURE,clamp(p,vec2(0.0),vec2(1.0))); }"
	rotation_shader=Shader.new()
	rotation_shader.code="shader_type canvas_item; uniform float scale; uniform float angle_rad; uniform vec2 offset; uniform vec2 native_size; void fragment(){ vec2 p=UV*native_size-native_size*0.5-offset; float c=cos(angle_rad); float s=sin(angle_rad); p=mat2(vec2(c,s),vec2(-s,c))*p/max(scale,0.01)+native_size*0.5; COLOR=texture(TEXTURE,clamp(p/native_size,vec2(0.0),vec2(1.0))); }"
	resized.connect(_layout)
	_layout()
	_show_front()

func configure(path:String,mapping_path:String,root_path:String,loader:Callable=Callable(),scheduled:RefCounted=null)->bool:
	bound=false
	rows={}
	assets={}
	program_path=path
	media_root=root_path
	media_loader=loader
	source_zip_root=mapping_path.get_base_dir().get_base_dir().path_join("input")
	if not FastArt.exists(path):return false
	var data:Variant=preload("res://fast/stage_program.gd").read(path,scheduled)
	if not data is Dictionary or data.get("schema")!="prelude-source-stage-program/1":return false
	var pin:Dictionary=ProgramPins.get(data.get("scene",""),{})
	if pin.is_empty() or pin.source_sha256!=data.get("source_sha256") or pin.sha256!=FastArt.source_sha(path):return false
	if FastArt.source_sha(mapping_path)!=pin.mapping_sha256 or data.get("mapping_sha256")!=pin.mapping_sha256:return false
	SourceSha=pin.source_sha256
	for row:Dictionary in data.get("rows",[]):
		rows[int(row.pc)]=row
	var mapped:Variant=FastLedger.mapping(mapping_path)
	if not mapped is Dictionary:return false
	assets=mapped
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
	var s:=HDPrelude.layout(self)
	var p:=(size-s)/2.0
	for d in displays:
		d.position=p
		d.size=s
	if _sideways_clip!=null:
		_sideways_clip.position=p
		_sideways_clip.size=s
		_sideways_image.size=s

func _show_front()->void:
	if displays.size()!=2:return
	for i in range(2):
		displays[i].visible=i==front
		displays[i].modulate.a=1.0
		displays[i].material=null

func _physical(path:String)->String:
	if not path.begins_with("res://media/"):return ""
	for candidate:String in [media_root.path_join(path.trim_prefix("res://")),path]:
		if FastArt.exists(candidate):return candidate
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

func _approved_reference_zip(row:Dictionary,context:Dictionary)->Image:
	if context.get("reference_mode")!=true or context.get("approved_zip_reference")!=true:return null
	if not String(row.get("status","")).begins_with("verified_existing_approved"):return null
	var d:Variant=row.get("descriptor")
	var pins:Variant=row.get("target_parts")
	if not d is Dictionary or not pins is Dictionary:return null
	var path:String=context.get("approved_zip_path","")
	if path.is_empty():return null
	var z:=ZIPReader.new()
	if z.open(path)!=OK:return null
	var images:Dictionary={}
	for part:String in d.get("files",{}):
		var pin:Variant=pins.get(part)
		if not pin is Dictionary or pin.get("path")!=d.files[part]:
			z.close();return null
		var member:String=pin.get("catalog_relative_path","")
		if member.is_empty() or member.contains(".."):
			z.close();return null
		var data:=z.read_file("素材库/"+member)
		if data.is_empty() or _hash_bytes(data)!=pin.get("sha256"):
			z.close();return null
		var im:=Image.new()
		if im.load_png_from_buffer(data)!=OK:
			z.close();return null
		im.convert(Image.FORMAT_RGBA8)
		images[part]=im
	z.close()
	var full:Image=null
	if d.get("operation")=="file":
		full=images.get("main")
	elif d.get("operation") in ["replace_rgba","source_over"]:
		full=images.get("base")
		var patch:Image=images.get("patch")
		var rect:Variant=d.get("geometry",{}).get("patch_rect")
		if full==null or patch==null or not rect is Array or rect.size()!=4:return null
		var dest:=Vector2i(int(rect[0]),int(rect[1]))
		if patch.get_size()!=Vector2i(int(rect[2])-dest.x,int(rect[3])-dest.y):return null
		var sr:=Rect2i(Vector2i.ZERO,patch.get_size())
		if d.operation=="replace_rgba":full.blit_rect(patch,sr,dest)
		else:full.blend_rect(patch,sr,dest)
	if full==null or full.is_empty() or Vector2(full.get_size())!=_vec(d.geometry.raster_size):return null
	return full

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
				if not pin is Dictionary or pin.get("path")!=path or physical.is_empty() or FastArt.source_sha(physical)!=pin.get("sha256"):valid=false;break
		if valid:
			var tex:Texture2D=null
			if d.get("operation")=="file":
				var img:=preload("res://fast/arrival.gd").decode(_physical(d.files.main))
				if img!=null and not img.is_empty():tex=ImageTexture.create_from_image(img)
			elif media_loader.is_valid():
				var loaded:Variant=media_loader.call(d.duplicate(true))
				if loaded is Texture2D:tex=loaded
			if tex!=null:
				return {"texture":tex,"asset_key":key,"origin":_vec(row.source.native_origin),"size":_vec(row.source.native_size),"media_fidelity":"approved_existing","sha256":row.source.png_sha256}
	var approved:=_approved_reference_zip(row,context)
	if approved!=null:
		return {"texture":ImageTexture.create_from_image(approved),"asset_key":key,"origin":_vec(row.source.native_origin),"size":_vec(row.source.native_size),"media_fidelity":"approved_existing_zip_reference","sha256":row.source.png_sha256,"canonical_id":row.canonical_id}
	if context.get("reference_mode")!=true or context.get("internal_reference_only")!=true or context.get("allow_source_original")!=true:return {}
	if texture_cache.has(key):return texture_cache[key]
	var source_size:=_vec(row.source.native_size)
	var candidate:Variant=row.get("source_original_descriptor_candidate")
	var img:Image=null
	if candidate is Dictionary:
		var physical:=_physical(candidate.get("files",{}).get("main",""))
		if not physical.is_empty() and FastArt.source_sha(physical)==row.source.png_sha256:img=preload("res://fast/arrival.gd").decode(physical)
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
		_apply_processing(n,int(bg.get("processing_word",0)),bg.size)
		if haze_tasks.has(index):
			var h:Dictionary=haze_tasks[index]
			var mat:=ShaderMaterial.new()
			mat.shader=haze_shader
			mat.set_shader_parameter("strength",_haze_strength(h))
			mat.set_shader_parameter("phase",TAU*(clock_ms-float(h.start))/float(h.period_ms))
			mat.set_shader_parameter("span",float(h.span))
			mat.set_shader_parameter("native_size",bg.size)
			n.material=mat
		elif bg.has("native_rotation"):
			var rt:Dictionary=bg.native_rotation
			var mat:=ShaderMaterial.new()
			mat.shader=rotation_shader
			mat.set_shader_parameter("scale",float(rt.scale))
			mat.set_shader_parameter("angle_rad",deg_to_rad(float(rt.angle_degrees)))
			mat.set_shader_parameter("offset",rt.offset)
			mat.set_shader_parameter("native_size",bg.size)
			n.material=mat
		node.add_child(n)
	HDPrelude.picture(node,bg)
	if (int(bg.get("processing_word",0))&8)!=0:
		for y in [0,525]:
			var bar:=ColorRect.new()
			bar.color=Color.BLACK
			bar.position=Vector2(0,y) if node.clip_contents else Vector2(HDPrelude.HD.GATE.position.x,y)
			bar.size=Vector2(800,75) if node.clip_contents else Vector2(HDPrelude.HD.GATE.size.x,75)
			bar.mouse_filter=Control.MOUSE_FILTER_IGNORE
			node.add_child(bar)
	var actor_rows:Array=pages[index].actors.values()
	actor_rows.sort_custom(func(a:Dictionary,b:Dictionary)->bool:return int(a.rank)<int(b.rank))
	var cast := HDPrelude.cast(node, actor_rows)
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
		cast.add_child(n)
		if cast != node: HDPrelude.HD.page_actor(n)

func _apply_processing(n:TextureRect,word:int,native_size:Vector2)->void:
	if word==0:return
	var mat:=ShaderMaterial.new()
	mat.shader=process_shader
	mat.set_shader_parameter("tone",(word&65535)&247)
	mat.set_shader_parameter("blur_radius",float(word>>16))
	mat.set_shader_parameter("native_size",native_size)
	n.material=mat

func _page(group:int)->int:
	return front if group==0 else 1-front

func _finish_transition()->void:
	var has_main:=not transition.is_empty() or not quake.is_empty()
	transition={}
	quake={}
	if _sideways_clip!=null:
		_sideways_clip.hide()
		_sideways_image.texture=null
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
		offset = preload("res://system/visual_options.gd").offset(offset)
		if quake.get("active_source_horizontal_reference",false):
			_sideways_image.position=offset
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

func _prepare_horizontal_reference()->void:
	if _sideways_clip==null:
		_sideways_clip=Control.new()
		_sideways_clip.clip_contents=true
		_sideways_clip.mouse_filter=Control.MOUSE_FILTER_IGNORE
		add_child(_sideways_clip)
		_sideways_image=TextureRect.new()
		_sideways_image.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
		_sideways_image.mouse_filter=Control.MOUSE_FILTER_IGNORE
		_sideways_clip.add_child(_sideways_image)
	# The underlying unmoved view stays in place. Retain its pixels at the
	# edges instead of clearing the stage to a fill color for this source call.
	_sideways_image.texture=viewports[front].get_texture()
	_sideways_image.position=Vector2.ZERO
	move_child(_sideways_clip,get_child_count()-1)
	_layout()
	_sideways_clip.show()

func _motion_key(index:int,slot:int)->String:
	return "%d:%d"%[index,slot]

func _stop_motion(index:int,slot:int)->void:
	motions.erase(_motion_key(index,slot))
	actor_zooms.erase(_motion_key(index,slot))

func _pan_plan(bg:Dictionary,text:String)->Dictionary:
	if not bg.has("texture") or bg.origin!=Vector2.ZERO or bg.size.x<800 or bg.size.y<600:return {}
	var limit:Vector2=bg.size-CANVAS
	var pos:Vector2=bg.get("pan_origin",_default_crop(bg))
	var ease:=1
	var tokens:=text.strip_edges().split(" ",false)
	var count:=0
	for tok:String in tokens:
		if tok=="a0":
			ease=0;continue
		count+=1
		if count!=1:return {}
		match tok:
			"l":pos.x=0
			"r":pos.x=limit.x
			"u":pos.y=0
			"d":pos.y=limit.y
			"<4":pos.x-=100
			">4":pos.x+=100
			"<8":pos.x-=200
			_:return {}
	if count!=1:return {}
	return {"to":pos.clamp(Vector2.ZERO,limit),"ease":ease}

func _haze_strength(h:Dictionary)->float:
	var a:=clampf((clock_ms-float(h.start))/maxf(1.0,float(h.rise_ms)),0.0,1.0)
	if float(h.get("release",-1))>=0:
		a=float(h.release_strength)*clampf(1.0-(clock_ms-float(h.release))/maxf(1.0,float(h.fall_ms)),0.0,1.0)
	return a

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
		if t.get("kind")=="rotation_native":
			var rp:=smoothstep(0.0,1.0,phase)
			bg.native_rotation={"scale":lerpf(float(t.from.scale),float(t.to.scale),rp),"angle_degrees":lerpf(float(t.from.angle_degrees),float(t.to.angle_degrees),rp),"offset":t.from.offset.lerp(t.to.offset,rp)}
		elif t.get("kind")=="pan":
			bg.pan_origin=t.from_origin.lerp(t.to_origin,phase if int(t.get("ease",1))==0 else smoothstep(0.0,1.0,phase))
		elif t.get("kind")=="swing":
			bg.pan_origin=t.from_origin+Vector2(25.0*sin(TAU*smoothstep(0.0,1.0,phase)),0.0)
			if phase>=1.0:bg.pan_origin=t.from_origin
		else:
			bg.zoom=lerpf(float(t.from_scale),float(t.to_scale),phase)
			bg.zoom_center=t.from_center.lerp(t.to_center,phase)
			bg.angle=lerpf(float(t.from_angle),float(t.to_angle),phase)
		dirty[idx]=true
		if phase>=1.0:background_tasks.erase(idx)
	for idx:int in haze_tasks.keys():
		var h:Dictionary=haze_tasks[idx]
		dirty[idx]=true
		if float(h.get("release",-1))>=0 and _haze_strength(h)<=0.0:haze_tasks.erase(idx)
	for idx:int in dirty:rerender(idx)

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
	actor_page_known[idx]=true
	for slot:int in pages[idx].actors:_stop_motion(idx,slot)
	pages[idx].actors={}

func _copy()->void:
	_finish_transition()
	var idx:=1-front
	background_tasks.erase(idx)
	haze_tasks.erase(idx)
	_clear_actors(idx)
	pages[idx]=pages[front].duplicate(true)
	actor_page_known[idx]=actor_page_known[front]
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
	var reach:Variant=context.get("source_reach")
	if not reach is Dictionary or reach.get("source_sha256")!=SourceSha or int(reach.get("pc",-1))!=pc or reach.get("raw_sha256")!=row.raw_sha256 or String(reach.get("visit_id","")).is_empty() or String(reach.get("epoch","")).is_empty():
		return _receipt(row,"prelude_stage_hold","actual source reach receipt absent/mismatched")
	if reach.get("authority")!="actual_source_control" and not (reach.get("authority")=="reference_static_path" and context.get("reference_mode")==true):
		return _receipt(row,"prelude_stage_hold","source path authority absent")
	if row.get("disposition")=="guard_skip":
		var skip:=_receipt(row,"prelude_stage_guard_skipped","immutable signed -1 >= 0 is false",{"source_guard_proven":true})
		last_pc=pc
		source_receipts[pc]=skip.duplicate(true)
		return skip
	var horizontal:=H110420Visual.horizontal_allowed(row,context)
	if row.get("disposition")=="external" or (row.get("disposition")=="hold" and not horizontal):
		return _receipt(row,"prelude_stage_hold",row.get("hold_reason","unresolved"))
	for mref:Dictionary in row.get("media_admission",[]):
		var source_key:String=mref.source_asset_key
		if _current_unified_picture(source_key):continue
		if mref.approved_existing:
			var mapped:Dictionary=assets.get(source_key,{})
			if mapped.get("canonical_id")!=mref.canonical_id or mapped.get("descriptor")!=mref.descriptor or mapped.get("target_parts")!=mref.target_parts:
				return _receipt(row,"prelude_stage_hold","approved source media binding differs from pinned ledger")
		elif not (context.get("reference_mode")==true and context.get("internal_reference_only")==true and context.get("allow_source_original")==true):
			return _receipt(row,"prelude_stage_hold","formal source media missing: "+source_key)
	var a:Dictionary=row.args.duplicate(true)
	if a.has("source_random"):
		var raw_result:Variant=context.get("source_H75_result")
		if (not raw_result is int and not raw_result is float) or int(raw_result)!=float(raw_result) or int(raw_result)<0 or int(raw_result)>=8:
			return _receipt(row,"prelude_stage_hold","explicit H75 random result receipt absent")
		if context.get("reference_mode")==true:
			if context.get("internal_reference_only")!=true or context.get("source_H75_authority")!="reference_fixture_explicit":
				return _receipt(row,"prelude_stage_hold","unadmitted reference random sample")
		elif context.get("source_H75_authority")==PreludeH75.AUTHORITY:
			if not PreludeH75.stage_accepts(row,context):
				return _receipt(row,"prelude_stage_hold","unadmitted H75 visual selection")
		elif context.get("source_H75_authority")!="actual_native_H75":
			return _receipt(row,"prelude_stage_hold","actual native random result required")
		var opt:Dictionary=a.source_random.options[int(raw_result)]
		if int(opt.result)!=int(raw_result):return _receipt(row,"prelude_stage_hold","random source switch mismatch")
		if context.get("source_H75_authority")==PreludeH75.AUTHORITY and not _current_unified_picture(opt.asset_key):
			return _receipt(row,"prelude_stage_hold","selected H75 picture missing from actual unified plan")
		var media:Dictionary=opt.media
		if _current_unified_picture(opt.asset_key):
			pass
		elif media.approved_existing:
			var mapped:Dictionary=assets.get(opt.asset_key,{})
			if mapped.get("canonical_id")!=media.canonical_id or mapped.get("descriptor")!=media.descriptor or mapped.get("target_parts")!=media.target_parts:
				return _receipt(row,"prelude_stage_hold","random selected approved media binding changed")
		elif not (context.get("reference_mode")==true and context.get("internal_reference_only")==true and context.get("allow_source_original")==true):
			return _receipt(row,"prelude_stage_hold","formal selected random source image missing")
		a.asset_key=opt.asset_key
	var m:String=row.method
	var idx:int=_page(int(a.get("group",0)))
	var slot:int=int(a.get("slot",0))
	var detail:Dictionary={}
	if pages[idx].background.has("native_rotation") and m in ["background_processing","background_pan","background_pan_motion","background_zoom","background_transform","background_absolute"]:
		var rt:Dictionary=pages[idx].background.native_rotation
		if float(rt.scale)!=1.0 or float(rt.angle_degrees)!=0.0 or rt.offset!=Vector2.ZERO:
			return _receipt(row,"prelude_stage_hold","composition with active native rotation unproved")
		pages[idx].background.erase("native_rotation")
	if haze_tasks.has(front) and m in ["actor_pose_cross","actor_clear_slot_cross","actor_clear_cross"]:
		return _receipt(row,"prelude_stage_hold","native actor-copy while front haze owner unproved")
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
			haze_tasks.erase(idx)
			pages[idx].background=tex.duplicate(true)
			if tex.has("texture"):
				var prepared:Dictionary=pages[idx].background
				prepared.pan_origin=preload("res://formal/prelude_numbered_background.gd").initial(row,prepared,_default_crop(prepared))
				pages[idx].background.processing_word=int(a.get("processing_word",0))
			if a.get("clear_actors",false):_clear_actors(idx)
			rerender(idx)
			if m!="bg_prepare":_start_transition(int(a.duration_ms),a.transition,mask,int(a.get("rule_width",32)),2,a.get("from_center",false))
			detail={"asset_key":a.get("asset_key","source_solid_black"),"media_fidelity":tex.get("media_fidelity","native_source_color"),"transition_sampling":"approximate","transition_kind":a.get("transition","prepare"),"from_center":a.get("from_center",false)}
			if a.has("source_random"):
				detail["source_H75_result"]=int(context.source_H75_result)
				detail["source_H75_authority"]=context.source_H75_authority
		"solid_prepare":
			_finish_transition()
			background_tasks.erase(idx)
			haze_tasks.erase(idx)
			pages[idx].background={"solid":int(a.packed_color)}
			rerender(idx)
		"copy":
			if haze_tasks.has(front):return _receipt(row,"prelude_stage_hold","native haze copy semantics unproved")
			_copy()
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
			if horizontal:
				var signed_visual:Dictionary=context[H110420Visual.KEY]
				detail={"source_owner":a.owner,"source_literal":"!","source_wait_pc":4744,"no_fill":true,"visual_decision":signed_visual.duplicate(true)}
				if signed_visual.mode=="timed":
					quake={"start":clock_ms,"duration_ms":500,"x":20.0,"y":0.0,"remaining_ratio":0.0,"active_source_horizontal_reference":true}
					_prepare_horizontal_reference()
			else:
				quake={"start":clock_ms,"duration_ms":int(a.duration_ms),"x":float(a.x),"y":float(a.y),"remaining_ratio":a.get("remaining_ratio",0.0)}
				detail={"source_owner":a.owner,"quake_sampling":"approximate_oscillation"}
		"background_rotation_native":
			if not context.get("H8_6_0_enabled") is bool:
				return _receipt(row,"prelude_stage_hold","source effects option absent")
			var bg:Dictionary=pages[idx].background
			var native_skip:Variant=context.get("source_skip_mask2")
			var visual_mode:=""
			if not native_skip is bool:
				visual_mode=H110420Visual.stage_mode(row,context,bg,H110420Visual.ROTATE)
				if visual_mode.is_empty():
					return _receipt(row,"prelude_stage_hold","source rotation decision absent")
			if not bg.has("texture") or bg.size!=Vector2(800,600) or bg.origin!=Vector2.ZERO or bg.get("pan_origin",Vector2.ZERO)!=Vector2.ZERO or int(bg.get("processing_word",0))!=0 or haze_tasks.has(idx) or float(bg.get("zoom",1.0))!=1.0:
				return _receipt(row,"prelude_stage_hold","rotation native canvas/processing prestate unproved")
			# A prior native task on the same group is cancelled before source gate.
			background_tasks.erase(idx)
			var from:Dictionary=bg.get("native_rotation",{"scale":1.0,"angle_degrees":0.0,"offset":Vector2.ZERO})
			var to={"scale":float(a.scale),"angle_degrees":float(a.angle_degrees),"offset":_vec(a.offset)}
			if not context.H8_6_0_enabled or native_skip==true or visual_mode=="endpoint":
				bg.native_rotation=to
				rerender(idx)
				detail={"native_owner":a.native_owner,"fast_static_endpoint":true,"source_angle_index":a.angle_index,"source_offset":a.offset,"sampling":"same_engine_inverse_UV_approximate"}
			else:
				bg.native_rotation=from.duplicate(true)
				background_tasks[idx]={"kind":"rotation_native","start":clock_ms,"duration_ms":int(a.duration_ms),"from":from.duplicate(true),"to":to}
				rerender(idx)
				detail={"native_owner":a.native_owner,"source_angle_index":a.angle_index,"source_offset":a.offset,"source_curve_literal":a.source_curve_literal,"sampling":"same_engine_inverse_UV_approximate"}
			if not visual_mode.is_empty():
				detail[H110420Visual.PRODUCT]=context[H110420Visual.KEY].duplicate(true)
				if background_tasks.has(idx):background_tasks[idx]["prelude_visual_origin"]=H110420Visual.motion_origin(row,context)
		"background_haze_begin":
			if not context.has("H8_6_0_enabled") or not context.H8_6_0_enabled is bool:
				return _receipt(row,"prelude_stage_hold","actual or explicit reference H8(6,0) option unavailable")
			if not context.H8_6_0_enabled:
				haze_tasks.erase(idx);rerender(idx)
				detail={"native_effect_option":false,"prior_owner_cancelled":true}
			else:
				var bg:Dictionary=pages[idx].background
				if not bg.has("texture") or int(bg.get("processing_word",0))!=0 or background_tasks.has(idx):
					return _receipt(row,"prelude_stage_hold","native haze prepared picture/independent owner absent or unsupported")
				haze_tasks[idx]={"start":clock_ms,"span":a.span,"period_ms":a.period_ms,"rise_ms":a.rise_ms,"fall_ms":a.fall_ms,"release":-1.0,"asset_key":bg.asset_key}
				rerender(idx)
				detail={"native_owner":a.native_owner,"physical_page":idx,"source_wave":a.wave,"sampling":"compatible_OT_haze_approximate","native_effect_option":true}
		"background_haze_release":
			if haze_tasks.has(idx):
				var h:Dictionary=haze_tasks[idx]
				h.release_strength=_haze_strength(h)
				h.release=clock_ms
				detail={"native_owner":a.native_owner,"physical_page":idx,"release_ms":h.fall_ms}
			else:detail={"native_owner":a.native_owner,"physical_page":idx,"no_active_owner":true}
		"background_task_cancel":
			if not pages[idx].background.has("texture") and not pages[idx].background.has("solid"):
				return _receipt(row,"prelude_stage_hold","source owner custody unavailable")
			var active:bool=background_tasks.has(idx) or haze_tasks.has(idx)
			background_tasks.erase(idx);haze_tasks.erase(idx);rerender(idx)
			detail={"native_owner":a.native_owner,"physical_page":idx,"had_active_preview_owner":active,"retained_current_sample":true}
		"background_haze_stop":
			haze_tasks.erase(idx)
			rerender(idx)
			detail={"native_owner":a.native_owner,"physical_page":idx,"removed":true}
		"stage_wait":
			await _await_transition()
			detail["transition_completed"]=transition.is_empty() and quake.is_empty()
		"fade_solid":
			_finish_transition()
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
			if not pages[idx].actors.has(slot):
				if not actor_page_known[idx]:return _receipt(row,"prelude_stage_hold","actor absence not independently owned")
				var noop:=_receipt(row,"prelude_stage_complete","",{"native_null_actor_noop":true,"source_G107_null_guard":89216 if m=="actor_motion" else 88036})
				last_pc=pc;source_receipts[pc]=noop.duplicate(true);return noop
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
			haze_tasks.erase(idx)
			pages[idx].background.pan_origin=preload("res://formal/prelude_numbered_background.gd").absolute(a)
			rerender(idx)
		"background_pan","background_pan_motion":
			var bg:Dictionary=pages[idx].background
			var plan:=_pan_plan(bg,a.symbol)
			if plan.is_empty():return _receipt(row,"prelude_stage_hold","source bg_move geometry/token not admitted")
			var target:Vector2=plan.to
			var from:Vector2=bg.get("pan_origin",_default_crop(bg))
			var timed:bool=m=="background_pan_motion"
			var projection:Dictionary={}
			var origin_ticket:Dictionary={}
			if timed:
				if not context.get("H8_6_0_enabled") is bool:
					return _receipt(row,"prelude_stage_hold","source bg_move effects option absent")
				var native_skip:Variant=context.get("source_skip_mask2")
				if native_skip is bool:
					timed=context.H8_6_0_enabled and not native_skip
				else:
					if not H110420Visual.stage_mode(row,context,bg,H110420Visual.PAN).is_empty():
						projection=context[H110420Visual.KEY]
						origin_ticket=H110420Visual.motion_origin(row,context)
					if projection.is_empty():
						return _receipt(row,"prelude_stage_hold","source bg_move decision absent")
					timed=projection.mode=="timed"
			_finish_transition()
			background_tasks.erase(idx)
			if timed:
				background_tasks[idx]={"kind":"pan","start":clock_ms,"duration_ms":int(a.duration_ms),"from_origin":from,"to_origin":target,"ease":plan.ease}
				if not origin_ticket.is_empty():background_tasks[idx]["prelude_visual_origin"]=origin_ticket
			else:bg.pan_origin=target
			rerender(idx)
			detail={"source_pan_endpoint":[target.x,target.y],"source_motion_literal":a.symbol,"source_geometry":[bg.size.x,bg.size.y],"sampling":"same_engine_crop_endpoint_and_relative_preview","fast_static_endpoint":not timed}
			if not projection.is_empty():detail[H110420Visual.PRODUCT]=projection.duplicate(true)
		"background_zoom":
			if not pages[idx].background.has("texture"):return _receipt(row,"prelude_stage_hold","background zoom target absent")
			_finish_transition()
			background_tasks.erase(idx)
			haze_tasks.erase(idx)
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
		"background_wait":
			if background_tasks.has(idx):
				var native_break:Variant=context.get("source_background_wait_break")
				if not native_break is bool:
					var task:Dictionary=background_tasks[idx]
					var bg:Dictionary=pages[idx].background
					var wait_mode:=H110420Visual.wait_decision(row,context,task,bg)
					if wait_mode.is_empty():
						return _receipt(row,"prelude_stage_hold","actual source background wait/input receipt absent")
					detail["product_owned_background_wait"]=wait_mode
					if wait_mode=="endpoint":
						if task.kind=="pan":bg.pan_origin=task.to_origin
						else:bg.native_rotation=task.to.duplicate(true)
						background_tasks.erase(idx)
						rerender(idx)
				if native_break==true:
					background_tasks.erase(idx)
					detail={"background_task_cancelled_current_sample":true}
					last_pc=pc
					var cancelled:=_receipt(row,"prelude_stage_complete","",detail)
					source_receipts[pc]=cancelled.duplicate(true)
					return cancelled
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
			if not pages[idx].actors.has(slot):
				if not actor_page_known[idx]:return _receipt(row,"prelude_stage_hold","actor absence not independently owned")
				var noop:=_receipt(row,"prelude_stage_complete","",{"native_null_actor_noop":true,"source_G107_null_guard":89216 if m=="actor_motion" else 88036})
				last_pc=pc;source_receipts[pc]=noop.duplicate(true);return noop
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
	if bg.has("native_rotation"):
		var rt:Dictionary=bg.native_rotation
		out.background.native_rotation={"scale":rt.scale,"angle_degrees":rt.angle_degrees,"offset":[rt.offset.x,rt.offset.y]}
	for slot:int in p.actors:
		var a:Dictionary=p.actors[slot]
		out.actors[str(slot)]={"asset_key":a.asset_key,"rect":[a.position.x,a.position.y,a.size.x,a.size.y],"source_origin":[a.origin.x,a.origin.y],"processing_word":a.get("processing_word",0),"logical_anchor":[a.get("logical_anchor",Vector2(400,0)).x,a.get("logical_anchor",Vector2(400,0)).y],"alpha":a.alpha,"rank":a.rank,"media_fidelity":a.media_fidelity}
	return out

func snapshot()->Dictionary:
	return {"schema":"prelude-stage-snapshot/1","source_sha256":SourceSha,"last_pc":last_pc,"front":_state_page(front),"spare":_state_page(1-front),"transition_active":not transition.is_empty(),"transition":transition.duplicate(true),"quake_active":not quake.is_empty(),"quake":quake.duplicate(true),"active_motion_slots":motions.keys(),"active_actor_zooms":actor_zooms.keys(),"active_background_tasks":background_tasks.keys(),"active_haze_tasks":haze_tasks.duplicate(true),"actor_page_known":actor_page_known.duplicate(true),"clock_ms":clock_ms,"native_canvas":[800,600],"visual_sampling":"approximate"}


func _current_unified_picture(_key: String) -> bool:
	return false
