extends SceneTree
const Large := preload("res://ports/android_portrait.gd")
const Limit := preload("res://ports/android_texture_limit.gd")
const Store := preload("res://formal/unified_picture_store.gd")
const Art := preload("res://fast/art.gd")
const Upcoming := preload("res://fast/upcoming.gd")
const OTV := preload("res://formal/otv_shared_portrait_view.gd")
const Tone := preload("res://formal/ota_actor_ambient.gd")
const Blur := preload("res://formal/ota_actor_style.gd")

class SyntheticStore extends Store:
	var inputs: Dictionary = {}
	func _decoded_part(part: Dictionary) -> Image:
		return inputs[part.identity].duplicate()

class Paint extends Node2D:
	var tex: Texture2D
	var src: Rect2
	var dst: Rect2
	var rid_draw := false
	var tint := Color.WHITE
	func _draw() -> void:
		if not src.has_area():
			draw_texture_rect(tex, dst, false, tint)
		elif rid_draw:
			RenderingServer.canvas_item_add_texture_rect_region(get_canvas_item(), dst, tex.get_rid(), src, tint, false, true)
		else:
			draw_texture_rect_region(tex, dst, src, tint)

var failure := false
var refs : Array[WeakRef] = []
func check(ok:bool, reason:String)->void:
	if not ok:
		printerr("FAIL ", reason)
		failure=true

func _initialize():
	_run.call_deferred()

func blank(size:Vector2i)->Image:
	var im := Image.create_empty(size.x,size.y,false,Image.FORMAT_RGBA8)
	im.fill(Color8(220,12,33,225))
	im.fill_rect(Rect2i(0,0,size.x,roundi(float(size.y)*0.4)),Color8(16,240,43,255))
	im.fill_rect(Rect2i(0,0,roundi(float(size.x)*0.3),size.y),Color8(42,60,252,255))
	for i in range(4090,min(4102,size.y)):
		im.fill_rect(Rect2i(0,i,size.x,1),Color8(6,8+i%7*30,150,110))
	return im

func rend(tex:Texture2D,src:Rect2,dst:Rect2,rid:=false,filter:=CanvasItem.TEXTURE_FILTER_LINEAR,shader_mode:=false)->Image:
	var vp := SubViewport.new()
	vp.size = Vector2i(200,220)
	vp.transparent_bg = true
	vp.disable_3d = true
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var node := Paint.new()
	node.texture_filter=filter
	node.tex=tex
	node.src=src
	node.dst=dst
	node.rid_draw=rid
	if shader_mode:
		var material:=ShaderMaterial.new()
		var shader:=Shader.new()
		shader.code="""shader_type canvas_item;
uniform sampler2D image : filter_linear;
void fragment() {
	ivec2 dims = textureSize(image, 0);
	COLOR = dims == ivec2(2080,4096) ? texture(image,UV) : vec4(1.0,0.0,0.0,1.0);
}"""
		material.shader=shader
		material.set_shader_parameter("image",tex)
		node.material=material
		node.tex=ImageTexture.create_from_image(Image.create_empty(1,1,false,Image.FORMAT_RGBA8))

	vp.add_child(node)
	root.add_child(vp)
	await RenderingServer.frame_post_draw
	var result:=vp.get_texture().get_image()
	root.remove_child(vp)
	vp.free()
	return result

func diff(a:Image,b:Image,title:String,tol:=2)->void:
	var raw_a:=a.get_data()
	var raw_b:=b.get_data()
	var max_delta:=0
	var different:=0
	for i in raw_a.size():
		var delta:=absi(int(raw_a[i])-int(raw_b[i]))
		max_delta=maxi(max_delta,delta)
		if delta>tol:different+=1
	print(title," peak=",max_delta," beyond_tolerance=",different)
	check(different==0,title)

func test_store(size:Vector2i)->void:
	Limit.edge=4096
	var s:=SyntheticStore.new()
	var main := blank(size)
	var data := {"identity":"sha256:synthetic","raster_size":[size.x,size.y]}
	var tex:=s._single(data,main)
	check(tex is Large and tex.get_size()==Vector2(size),"wrong storage")
	check(tex.get_meta(Store.VERIFIED_RASTER_ID)=="sha256:synthetic","verified key")
	check(tex==s._single(data) and s._recent.is_empty(),"weak lookup")
	var copy := Art.pixels(tex)
	copy.set_pixel(0,0,Color.RED)
	check(tex.get_image().get_pixel(0,0)!=Color.RED, "independent image")
	check(tex.get_image().get_data()==main.get_data(),"full raster")
	var patch:=Image.create_empty(5,10,false,Image.FORMAT_RGBA8)
	patch.fill(Color8(129,252,13,255))
	var other := {"identity":"sha256:patch","raster_size":[5,10]}
	s.inputs[other.identity]=patch
	var dims := [12,4092,17,4102]
	var result:=s.part_texture({"base":data,"patch":other},"replace_rgba",dims)
	check(result is Large and result.get_size()==Vector2(size),"composed coordinates")
	check(Art.pixels(result).get_pixel(13,4097)==patch.get_pixel(0,0),"composition")
	check(tex.get_image().get_pixel(13,4097)!=patch.get_pixel(0,0),"input changed")
	check(Art.upload_token(tex).is_empty(),"fast-art token")
	var weak: WeakRef=weakref(tex)
	var wt: WeakRef=weakref(result)
	tex=null
	result=null
	check(weak.get_ref()==null and wt.get_ref()==null,"texture release")
	s.inputs[data.identity]=main
	var restored:=s.part_texture({"base":data,"patch":other},"replace_rgba",dims)
	check(restored is Large and restored.get_size()==Vector2(size) and Art.pixels(restored).get_pixel(13,4097)==patch.get_pixel(0,0),"restore")
	print("store ",size," ok")

func test_draw()->void:
	Limit.edge=4096
	var size:=Vector2i(2080,4408)
	var im:=blank(size)
	var original:=ImageTexture.create_from_image(im)
	var tex:=Large.upload(im)
	var force:Large=tex
	var r:=Rect2(0.25,2.5,174.2,215.3)
	var sm:=Rect2(1000,4078,18,28)
	var full:=Rect2(Vector2.ZERO,Vector2(size))
	for sub:Rect2 in [Rect2(),sm,Rect2(1001.4,4082.8,28.3,18.41),full]:
		diff(await rend(original,sub,r),await rend(tex,sub,r),"tile "+str(sub))
	check(force._single==null and force._tiles.size()==2,"ordinary draw should not need RID")
	for piece:ImageTexture in force._tiles.values():
		check(maxi(piece.get_width(),piece.get_height())<=4096,"piece overflow")
	var recipe:={"rendition":{"parts":[{"role":"main","sha256":"test","raster_size":[2080,4408]}],"operation":"file"},
	 "otv_native_view":{"donor_png_sha256":"test","native_size":[640,800],"raster_region_xywh":[0,0,2080,4374.26097],"raster_margin_xywh":[640.08,961.613,1151.111,962.44]}}
	var atlas:=OTV.apply(tex,recipe)
	var ref:=OTV.apply(original,recipe)
	check(atlas.get_size()==ref.get_size() and atlas.get_image().get_data()==ref.get_image().get_data(),"fractional atlas CPU")
	diff(await rend(ref,Rect2(),r),await rend(atlas,Rect2(),r),"fractional atlas")
	check(force._single==null,"atlas RID")
	var direct:=await rend(tex,Rect2(0,500,2080,3200),r,true)
	var expected:=im.duplicate() as Image
	expected.resize(size.x,4096,Image.INTERPOLATE_BILINEAR)
	var proxy:=ImageTexture.create_from_image(expected)
	diff(await rend(proxy,Rect2(0,500.0*4096/4408,2080,3200.0*4096/4408),r),direct,"RID UV")
	diff(await rend(proxy,Rect2(),r),await rend(tex,Rect2(),r,false,CanvasItem.TEXTURE_FILTER_LINEAR,true),"normalized shader")
	check(force._single.get_rid()==tex.get_rid() and tex.get_image().get_data()==im.get_data(),"RID readback")
	refs.append(weakref(force))
	var old: WeakRef=weakref(force._single)
	var tile: WeakRef=weakref(force._tiles.values()[0])
	atlas=null
	force=null
	tex=null
	refs.append(old)
	refs.append(tile)
	for edge in [8192,16384]:
		Limit.edge=edge
		var unmodified:=Large.upload(im)
		check(unmodified is ImageTexture and unmodified.get_size()==Vector2(size),"unchanged")
	print("regular GPU 8192/16384 ok")

func test_effects_and_queue()->void:
	Limit.edge=64
	var data:=blank(Vector2i(37,95))
	var base:=Large.upload(data)
	var tint:=Tone.texture_for_row(base,{Tone.AMBIENT_STYLE:5})
	check(tint is Large and tint.get_size()==base.get_size(),"derived tone geometry")
	check(tint == Tone.texture_for_row(base,{Tone.AMBIENT_STYLE:5}),"cached tone")
	check(tint.get_image().get_data()==Tone.tint_rgba8(data.duplicate(),5).get_data(),"tone bytes")
	var blur:=Blur.texture_for_row(base,{"actor_blur_radius":2,"dimensions":[37,95]})
	check(blur is Large and blur.get_size()==base.get_size(),"derived blur geometry")
	check(blur == Blur.texture_for_row(base,{"actor_blur_radius":2,"dimensions":[37,95]}),"cached blur")
	refs.append(weakref(tint))
	refs.append(weakref(blur))
	var path:="synthetic"
	var s:=SyntheticStore.new()
	var next:=Upcoming.new()
	next._index=s
	next._last_frame=-5
	Art._retain(path,data,false)
	next._transfers[path]=[data.get_data_size(),"sha256:queued",1]
	next._upload()
	check(next._standby.is_empty() and next.transfers==0 and next._transfers.is_empty(),"standby skip")
	next.close()
	Art.release()
	var small:=blank(Vector2i(32,48))
	var tex:=s._single({"identity":"sha256:normal","raster_size":[32,48]},small)
	check(tex is ImageTexture and not Art.upload_token(tex).is_empty() and s._recent.size()==1,"ordinary publication")
	check(Art.pixels(tex).get_data()==small.get_data(),"ordinary readback")
	Art.release()
	print("effects and queue ok")

func _run():
	print("GPU ",RenderingServer.get_video_adapter_name())
	for size in [Vector2i(2080,4408),Vector2i(2151,5319),Vector2i(1955,4531),Vector2i(2080,4408),Vector2i(1946,4137),Vector2i(2170,4263),Vector2i(2016,4408),Vector2i(2016,4137)]:
		test_store(size)
	await test_draw()
	test_effects_and_queue()
	await process_frame
	for item in refs:
		print("after release ",item.get_ref())
		check(item.get_ref()==null,"GPU release")
	print("FAILED" if failure else "SUCCESS")
	Art.release()
	quit(int(failure))
