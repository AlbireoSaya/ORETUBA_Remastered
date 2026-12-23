extends RefCounted
## Paint visible chapter stationery only. Never render any identifying artwork on a closed card.
const H := preload("res://formal/ui/h12.gd")
const Book := preload("res://flowchart/flow_library.gd")
const Index := preload("res://flowchart/flow_cover_index.gd")
const Paths := preload("res://formal/data_paths.gd")
const PAPER := Color("#fffdf6")
const SOFT := Color("#7996a8")
const DARK := Color("#496785")
var _covers := {}
var _queue := {}
var _job: Thread
var _path := ""
var _root := ""
var _failed := {}
var _normal: GradientTexture2D
var _frank: Texture2D
var _gems := {}
var _faded := {}
var _layouts := {}

func configure(c: Control) -> void:
	_root = Paths.root().path_join("image-library")
	_normal = GradientTexture2D.new()
	_normal.gradient = Gradient.new()
	_normal.gradient.colors = PackedColorArray([PAPER,Color("#f5f5ed")])
	_normal.fill_from = Vector2(.55,.5)
	_normal.fill_to = Vector2(1.,.525)
	var paths := ""
	for y in [14,23,32,41]:
		paths += '<path d="M0 %d c19 -11 38 -11 58 0s39 11 58 0" />'%y
	_frank = H.svg('<g stroke="#5586a1" stroke-width="1.35" fill="none">'+paths+'</g>',348,162,"0 0 116 54")
	for key in ["plain","gold","blue","cross"]:
		_gems[key] = _gem(key)
	var paper := ColorRect.new()
	paper.name = "MapPaper"
	c.add_child(paper)
	paper.show_behind_parent = true
	paper.mouse_filter = Control.MOUSE_FILTER_IGNORE
	paper.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var shader := Shader.new()
	shader.code = """shader_type canvas_item;
render_mode unshaded;
uniform sampler2D city : source_color, filter_linear;
varying vec4 tint;
void vertex(){ tint=COLOR; }
void fragment(){
	vec2 dim=vec2(906.,597.);
	vec2 pixel=UV*dim;
	vec2 edge=min(pixel,dim-pixel);
	float rim=min(edge.x,edge.y);
	float distance_from_center=length((UV-vec2(.45,.47))/vec2(.778,.75));
	vec3 paper=mix(vec3(.996,.992,.949),vec3(.954,.971,.953),clamp(distance_from_center/.72,0.,1.));
	paper=mix(paper,vec3(.85,.91,.925),smoothstep(.72,1.,distance_from_center));
	float dots=length(mod(pixel,21.)-10.5);
	paper=mix(paper,vec3(.486,.64,.69),.33*(1.-smoothstep(.7,1.5,dots)));
	float mask=max(0.,(UV.y-.32)/.68);
	vec2 crop=vec2(UV.x,(mask-.52)*(.68*597./906.)*1.333333+.52);
	float gray=dot(texture(city,crop).rgb,vec3(.2126,.7152,.0722));
	paper*=mix(1.,gray,mask*.13);
	paper=mix(paper,vec3(.145,.271,.345),.095*(1.-smoothstep(0.,8.,rim)));
	paper=mix(vec3(.455,.58,.659),paper,smoothstep(.6,1.4,rim));
	COLOR=vec4(paper,1.)*tint;
}"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("city",H.art("bg14.jpg"))
	paper.material = mat

# r05 .query gradients, inset highlight and surrounding white rim. Rasterize
# the SVG at four times the logical size so the roundels survive 240% zoom.
static func _gem(key: String) -> Texture2D:
	var gold := key=="gold"
	var bright := gold or key=="blue"
	var tint := "#375779" if key=="cross" else "#b84a50"
	var ramp := ""
	if bright:
		var stops := [[0,"ffc652"],[34,"ffeeb3"],[35,"ffd777"],[68,"edac39"],[69,"ffdf8b"],[100,"ffdb86"]] if gold else [[0,"244e79"],[38,"346c9a"],[39,"3c81b0"],[62,"346491"],[63,"214a75"],[100,"214a75"]]
		for pair in stops:
			ramp += '<stop offset="%d%%" stop-color="#%s"/>'%pair
		ramp = '<defs><linearGradient id="g" x1="0%%" y1="0%%" x2="100%%" y2="%d%%">'%(63 if gold else 119)+ramp+'</linearGradient></defs>'
		tint = "url(#g)"
	var body := ramp+'<circle cx="25" cy="26" r="24" fill="#2a4257" fill-opacity=".22"/><circle cx="25" cy="25" r="23" fill="#fffaf1" stroke="#ae8581"/><circle cx="25" cy="25" r="19.5" fill="'+tint+'"/>'
	if bright:
		body += '<circle cx="25" cy="25" r="17" fill="none" stroke="#fff" stroke-opacity=".47"/>'
	return H.svg(body,200,200,"0 0 50 50")

func stop() -> void:
	if _job != null:
		_job.wait_to_finish()
		_job = null
	_queue.clear()

func clear() -> void:
	stop()
	_covers.clear()
	_faded.clear()
	_layouts.clear()

func frame() -> bool:
	var refresh := false
	if _job != null:
		if _job.is_alive():
			return false
		var loaded: Variant = _job.wait_to_finish()
		_job = null
		if loaded is Image and not loaded.is_empty():
			if _covers.size() >= 36:
				_covers.erase(_covers.keys().front())
			_covers[_path] = ImageTexture.create_from_image(loaded)
			refresh = true
		else:
			_failed[_path] = true
	if not _queue.is_empty():
		_path = _queue.keys().front()
		_queue.erase(_path)
		_job = Thread.new()
		if _job.start(_decode.bind(_root.path_join(_path)), Thread.PRIORITY_LOW) != OK:
			_failed[_path] = true
			_job = null
	return refresh

static func _decode(path: String) -> Image:
	if not FileAccess.file_exists(path):
		return null
	var frame_image := Image.load_from_file(path)
	if frame_image != null and frame_image.get_width() > 384:
		frame_image.resize(384, maxi(1, roundi(384. * frame_image.get_height() / frame_image.get_width())), Image.INTERPOLATE_BILINEAR)
	return frame_image

func _cover(node: String) -> Texture2D:
	if not Index.INDEX.has(node):
		return null
	var path: String = Index.OBJECTS[Index.INDEX[node]]
	if _covers.has(path):
		return _covers[path]
	if (_job == null or _path != path) and not _failed.has(path):
		_queue[path] = true
	return null

func _muted(source: Texture2D, amount: float) -> Texture2D:
	if not source: return null
	var key := source.get_instance_id()
	if _faded.has(key): return _faded[key]
	var original := source.get_image()
	if not original: return source
	if original.is_compressed() and original.decompress()!=OK: return source
	if original.get_width()>360: original.resize(360,roundi(360.*original.get_height()/original.get_width()))
	original.adjust_bcs(1.,1.,amount)
	original.generate_mipmaps()
	if _faded.size()>=36: _faded.erase(_faded.keys().front())
	_faded[key] = ImageTexture.create_from_image(original)
	return _faded[key]

static func _dashed(c: Control, rect: Rect2, color: Color, width := 1.) -> void:
	var corners := [rect.position,Vector2(rect.end.x,rect.position.y),rect.end,Vector2(rect.position.x,rect.end.y)]
	for i in 4:
		c.draw_dashed_line(corners[i],corners[(i+1)%4],color,width,5.,true,true)

static func _fit(c: Control, texture: Texture2D, at: Rect2, color := Color.WHITE) -> void:
	if not texture:
		return
	var ratio := at.size / texture.get_size()
	var dim := texture.get_size() * minf(ratio.x,ratio.y)
	c.draw_texture_rect(texture,Rect2(at.get_center()-dim*.5,dim),false,color)

func shape(title: String, pair: bool) -> TextParagraph:
	var key := [title,pair]
	if _layouts.has(key):
		return _layouts[key]
	var max_width := 196. if pair else 250.
	var top := 22 if pair else 26
	if title.length() > 17:
		top = 17 if pair else 22
	elif title.length() > 13:
		top -= 2
	var paragraph: TextParagraph
	for pixels in range(top,11,-1):
		paragraph = TextParagraph.new()
		paragraph.width = max_width
		paragraph.break_flags = TextServer.BREAK_MANDATORY | TextServer.BREAK_GRAPHEME_BOUND
		paragraph.add_string(title,H.hui(),pixels)
		if paragraph.get_size().y <= 68. and paragraph.get_line_count() <= 3:
			break
	# r05 text-wrap:balance. Preserve all characters and the admitted line
	# count. Avoid a detached punctuation mark at the end of a long title.
	var lines := paragraph.get_line_count()
	if lines>1:
		var lower := 1.
		var upper := max_width
		for n in 8:
			var trial := (lower+upper)*.5
			paragraph.width = trial
			if paragraph.get_line_count()>lines:
				lower = trial
			else:
				upper = trial
		paragraph.width = minf(max_width,ceilf(upper)+1.)
	if _layouts.size() > 300:
		_layouts.clear()
	_layouts[key] = paragraph
	return paragraph

static func _tag(d: Dictionary) -> String:
	if d.get("current",false):
		return "当前章"
	if not d.get("conditional_ending",{}).is_empty():
		return d.conditional_ending.label
	if d.get("ending",false):
		return "结局"
	if d.get("personal_entry",false):
		return "个人线起点"
	if d.has("trial_state"):
		return "试选" if d.trial_state=="test" else "未试选"
	if d.has("choice_state"):
		return "已选择" if d.choice_state=="chosen" else "未选择"
	if d.has("entry_id") and not d.get("preview_read",false):
		return "入口"
	if d.get("unresolved_choice",false):
		return "待选择"
	return ""

func card(c: Control, item: Dictionary, rect: Rect2, hover: String, held: bool, focused: bool, arrival: float) -> void:
	var hot := hover == "card"
	var d: Dictionary = item.data
	var offset := Vector2(0,2 if held and hot else -2 if hot and not H.reduced else 0)
	rect.position += offset
	if d.locked:
		c.draw_rect(rect,Color("#e4eae8e8"))
		_dashed(c,rect,Color("#8198a1"))
		_fit(c,H.icon("lock",42),Rect2(rect.get_center()-Vector2(19,19),Vector2(38,38)),H.MUTED)
		return
	var current: bool = d.get("current",false)
	var pair := rect.size.x < 500.
	var state: String = d.get("trial_state",d.get("choice_state",""))
	var muted := state in ["not_chosen","bypass"]
	var test := state == "test"
	var edge := H.RED if current else Book.GREEN if test else SOFT
	var fill := Color("#fff5e1") if current else Color("#e6e9e5") if muted else Color("#f1fcf4") if test else PAPER
	var shadow := Color("#af4252") if current else Color("#488574") if test else Color("#b5bcb9") if muted else Color("#a3bbc6")
	var origin := rect.position
	var width := rect.size.x
	if arrival>0. and not current:
		fill = fill.lerp(Color("#fff3d8"),arrival)
		edge = edge.lerp(Color("#b7414b"),arrival)
		shadow = shadow.lerp(Color("#b44754"),arrival)
		c.draw_style_box(H.box(Color(0.81,.42,.38,.2*arrival),Color.TRANSPARENT,0,8),rect.grow(6))
	var base := H.box(shadow,shadow,0,3,9)
	base.shadow_color = Color("#8521311f") if current else Color("#203c5119")
	base.shadow_offset = Vector2(0,3)
	c.draw_style_box(base,Rect2(origin+Vector2(0,4),rect.size))
	c.draw_style_box(H.box(fill,edge,2,3),rect)
	if fill == PAPER:
		c.draw_texture_rect(_normal,rect.grow(-2.),false)
	if hot or (focused and (not current or H.contrast) and arrival<=0.):
		_dashed(c,rect.grow(5.),Color("#ad4050"),2.)
	var photo := Rect2(origin+(Vector2(11,17) if pair else Vector2(17,14)),Vector2(69,74) if pair else Vector2(96,80))
	var cover := _cover(d.node_id)
	var tint := Color(1,1,1,.75 if muted else 1.)
	c.draw_set_transform(c._origin+photo.get_center()*c.ratio(),deg_to_rad(-1.75),Vector2.ONE*c.ratio())
	photo.position = -photo.size*.5
	var stock := H.box(Color.WHITE,Color.TRANSPARENT,0,0,4)
	stock.shadow_color = Color("#172c491a")
	c.draw_style_box(stock,photo)
	_dashed(c,photo.grow(1.5),Color("#8299a7"))
	if cover:
		if muted: cover = _muted(cover,.25)
		var crop := cover.get_size()
		var ratio := photo.grow(-3).size / crop
		var region := photo.grow(-3).size / maxf(ratio.x,ratio.y)
		c.draw_texture_rect_region(cover,photo.grow(-3),Rect2((crop-region)*.5,region),tint)
	else:
		c.draw_rect(photo.grow(-3),Color("#edf3f2"))
		_fit(c,Book.art(Book.source(d.node_id)),photo.grow(-5),tint)
	c.draw_set_transform(c._origin,0,Vector2.ONE*c.ratio())
	var key := Book.sticker(d)
	var label_x := 92. if pair else 130.
	var text_width := 196. if pair else 250.
	var left := origin + Vector2(label_x,0)
	var title: String = d.get("title","")
	var paragraph := shape(title,pair)
	var ty := 54. - (26.+paragraph.get_size().y)*.5
	var number := "№ " + Book.chapter_no(d)
	var px := 17 if pair else 19
	var tag := _tag(d)
	var mark_size := 13 if pair else 14
	var t_width := H.sans().get_string_size(tag,HORIZONTAL_ALIGNMENT_LEFT,-1,mark_size).x
	var tx := left.x + text_width - t_width - (8 if current else 0)
	if t_width > text_width - 70:
		number = Book.chapter_no(d)
		while mark_size > 11 and t_width > text_width - 43:
			mark_size -= 1
			t_width = H.sans().get_string_size(tag,HORIZONTAL_ALIGNMENT_LEFT,-1,mark_size).x
		tx = left.x + text_width - t_width
	c.draw_string(H.roman(),left+Vector2(0,ty+17),number,HORIZONTAL_ALIGNMENT_LEFT,-1,px,DARK)
	var end_num := left.x + H.roman().get_string_size(number,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x + 8
	var owner: String = Book.SHORT.get(key,"")
	var owner_width := H.hui().get_string_size(owner,HORIZONTAL_ALIGNMENT_LEFT,-1,17).x
	if not owner.is_empty() and (tag.is_empty() or (not pair and tag.length()<6)) and owner_width + 20 < tx-end_num:
		c.draw_string(H.hui(),Vector2(end_num,origin.y+ty+17),owner,HORIZONTAL_ALIGNMENT_LEFT,-1,17,DARK)
		end_num += owner_width+10
	if end_num + 12 < tx:
		c.draw_line(Vector2(end_num,origin.y+ty+11),Vector2(tx-10,origin.y+ty+11),H.RULE,1.)
	if not tag.is_empty():
		var seal: bool = d.get("personal_entry",false) or d.get("ending",false) or d.has("conditional_ending")
		var badge := Rect2(tx-5,origin.y+ty-1,t_width+10,23)
		if current:
			c.draw_rect(badge,H.RED)
		elif seal:
			c.draw_rect(badge,H.RED,false,1.)
		c.draw_string(H.sans(),Vector2(tx,origin.y+ty+16),tag,HORIZONTAL_ALIGNMENT_LEFT,-1,mark_size,
			Color.WHITE if current else H.RED if seal or muted else Book.GREEN)
	paragraph.draw(c.get_canvas_item(),left+Vector2(0,ty+26),H.RED if current else H.INK if not muted or H.contrast else Color("#697882"))
	var mark_width := 84. if pair else 107.
	var mark_center := origin + Vector2(width-(11. if pair else 17.)-mark_width*.5,54.)
	if not d.get("choice_options",[]).is_empty():
		mark_center.x -= 5.
		mark_width -= 9.
	var sep := mark_center.x - mark_width*.5-3.
	c.draw_dashed_line(Vector2(sep,origin.y+16),Vector2(sep,origin.y+92),H.RULE,1.,4.)
	var frank_size := Vector2(1.,54./116.)*mark_width*.95
	c.draw_set_transform(c._origin+mark_center*c.ratio(),deg_to_rad(-9.),Vector2.ONE*c.ratio())
	c.draw_texture_rect(_frank,Rect2(-frank_size*.5,frank_size),false,Color(1,1,1,.18))
	var h := 49. if pair and key=="common" else 57. if key=="common" else 74. if pair else 90. if Book.SHORT.has(key) else 65.
	var bounds := Vector2(mark_width-3.,h)
	c.draw_set_transform(c._origin + mark_center*c.ratio(), deg_to_rad(3 if Book.SHORT.has(key) else -4),Vector2.ONE*c.ratio())
	var mark := Book.art(key)
	if muted: mark = _muted(mark,.45)
	_fit(c,mark,Rect2(-bounds*.5+Vector2(1,2),bounds),Color(.24,.2,.16,.14))
	_fit(c,mark,Rect2(-bounds*.5,bounds),Color(1,1,1,.78 if muted else 1.))
	c.draw_set_transform(c._origin,0,Vector2.ONE*c.ratio())
	if state in ["chosen","test","not_chosen"]:
		var at := rect.end-Vector2(5,7)
		c.draw_circle(at,14.,Color.WHITE,true,-1,true)
		c.draw_circle(at,12.,Color("#b96761") if muted else Color("#428577"),true,-1,true)
		_fit(c,H.icon("close" if muted else "check",20),Rect2(at-Vector2(9,9),Vector2(18,18)))
	if not d.get("choice_options",[]).is_empty():
		_badge(c,Vector2(rect.end.x+1,rect.get_center().y),item.guide,false,hover=="choices",held)
	if not d.get("route_targets",[]).is_empty():
		_badge(c,Vector2(origin.x-1,rect.get_center().y),"",true,hover=="targets",held)

func _badge(c: Control, at: Vector2, hint: String, cross: bool, hot: bool, held: bool) -> void:
	var key := "cross" if cross else "gold" if hint=="cg" else "blue" if not hint.is_empty() else "plain"
	var scale: float = c.ratio()*(.96 if held and hot else 1.13 if hot and not H.reduced else 1.)
	c.draw_set_transform(c._origin+at*c.ratio(),0,Vector2.ONE*scale)
	c.draw_texture_rect(_gems[key],Rect2(-25,-25,50,50),false)
	if cross:
		_fit(c,H.icon("right",32),Rect2(-12,-12,24,24))
	else:
		c.draw_string(H.roman(),Vector2(-14,10),"?",HORIZONTAL_ALIGNMENT_CENTER,28,31,Color("#674016") if key=="gold" else Color.WHITE)
	c.draw_set_transform(c._origin,0,Vector2.ONE*c.ratio())
