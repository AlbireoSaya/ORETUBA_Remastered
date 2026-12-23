extends RefCounted
## Paint visible chapter stationery only. Never render any identifying artwork on a closed card.
const H := preload("res://formal/ui/h12.gd")
const Book := preload("res://flowchart/flow_library.gd")
const Index := preload("res://flowchart/flow_cover_index.gd")
const Paths := preload("res://formal/data_paths.gd")
const PAPER := Color("#ffffff")
const SOFT := Color("#7996a8")
const DARK := Color("#496785")
var _covers := {}
var _queue := {}
var _job: Thread
var _path := ""
var _root := ""
var _failed := {}
var _normal: GradientTexture2D
var _current: GradientTexture2D
var _gems := {}
var _faded := {}
var _layouts := {}

func configure(c: Control) -> void:
	_root = Paths.root().path_join("image-library")
	_normal = GradientTexture2D.new()
	_normal.gradient = Gradient.new()
	_normal.gradient.colors = PackedColorArray([PAPER,Color("#eaf6fd")])
	_normal.fill_from = Vector2(.55,.5)
	_normal.fill_to = Vector2(1.,.525)
	_current = GradientTexture2D.new()
	_current.gradient = Gradient.new()
	_current.gradient.colors = PackedColorArray([Color("#d4f0ff"),PAPER])
	_current.fill_to = Vector2(1.,.25)
	for key in ["gold","blue"]:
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
	vec2 dim=vec2(910.,620.);
	vec2 pixel=UV*dim;
	vec2 edge=min(pixel,dim-pixel);
	float rim=min(edge.x,edge.y);
	vec3 paper=mix(vec3(.955,.978,1.),vec3(.9,.95,.99),UV.x*.65+UV.y*.35);
	float dots=length(mod(pixel,20.45)-10.22);
	paper=mix(paper,vec3(.48,.61,.71),.22*(1.-smoothstep(.65,1.45,dots)));
	vec2 crop=(UV-vec2(.5,.49))*vec2(.833,.76)+.5;
	vec4 wash=texture(city,crop);
	paper*=mix(vec3(1.),wash.rgb,wash.a*.092);
	paper=mix(vec3(.65,.78,.86),paper,smoothstep(.55,1.35,rim));
	COLOR=vec4(paper,1.)*tint;
}"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("city",H.twin())
	paper.material = mat

# High-resolution vector copies of the chapter question medallions.
static func _gem(key: String) -> Texture2D:
	var gold := key=="gold"
	var stops := [[0,"f3c363"],[54,"ffedbf"],[100,"f3c669"]] if gold else [[0,"0a426f"],[52,"548cb8"],[56,"0c3159"],[100,"0c3159"]]
	var ramp := ""
	for pair in stops:
		ramp += '<stop offset="%d%%" stop-color="#%s"/>'%pair
	var body := '<defs><linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="'+("47%" if gold else "119%")+'">'+ramp+'</linearGradient></defs>'
	body += '<circle cx="25" cy="26" r="24" fill="#20456d" fill-opacity=".16"/><circle cx="25" cy="25" r="23.5" fill="#ffffff" stroke="'+("#b27d2f" if gold else "#236a9d")+'"/>'
	body += '<circle cx="25" cy="25" r="19.5" fill="url(#g)" stroke="'+("#ffe2a5" if gold else "#1c5184")+'" stroke-width="1.5"/>'
	body += '<circle cx="25" cy="25" r="18" fill="none" stroke="#fff" stroke-opacity=".53"/>'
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
	var max_width := 177. if pair else 238.
	var top := 20 if pair else 25
	if title.length() > 17:
		top = 15 if pair else 19
	elif title.length() > 13:
		top = 18 if pair else 21
	var paragraph: TextParagraph
	for pixels in range(top,11,-1):
		paragraph = TextParagraph.new()
		paragraph.width = max_width
		paragraph.break_flags = TextServer.BREAK_MANDATORY | TextServer.BREAK_GRAPHEME_BOUND
		paragraph.add_string(title,H.hui(),pixels)
		if paragraph.get_size().y <= 68. and paragraph.get_line_count() <= 3:
			break
	# Balance wrapped text. Preserve all characters and the admitted line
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
	if d.get("locked",false):
		return "待探索"
	if d.get("current",false):
		return "当前章"
	if not d.get("conditional_ending",{}).is_empty():
		return d.conditional_ending.label
	if d.get("ending",false):
		return "结局"
	if d.get("personal_entry",false):
		return "个人线起点"
	if d.get("joint",false):
		return "共通第 166 章"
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
	var d: Dictionary = item.data
	var hot := hover == "card"
	if d.get("bundle",false):
		_bundle(c,rect,d,hot or focused,hover=="bridge")
		return
	var pair := rect.size.x<420.
	var current: bool = d.get("current",false)
	var dim: bool = d.locked or d.get("trial_state","")=="bypass" or d.get("choice_state","")=="not_chosen" and not d.has("trial_state")
	var chosen: bool = d.get("trial_state","")=="test" or d.get("choice_state","")=="chosen" and not d.has("trial_state")
	var mark := Book.sticker(d)
	var accent := H.RED if current else Color("#af5360") if dim else Color("#18766a") if chosen else H.MUTED
	var ink := Color("#0e5a92") if current else Color("#667b8b") if dim else H.INK
	var edge := Color("#147dbb") if current else Color("#b6c8d6") if dim else Color("#8bb3cf")
	c.draw_style_box(H.box(PAPER,edge,1,2,6),rect)
	c.draw_texture_rect(_current if current else _normal,rect,false)
	if dim:
		c.draw_rect(rect,Color("#edf4f8"))
	if arrival > 0. and not current:
		c.draw_rect(rect,Color("#fff5e1"))
		edge = Color("#ba7f72")
		c.draw_rect(Rect2(rect.position+Vector2(0,rect.size.y-3),Vector2(rect.size.x,4)),Color("#ae655b"))
	if current:
		c.draw_rect(Rect2(rect.position,Vector2(5,rect.size.y)),H.RED)
	if hot:
		c.draw_rect(rect,Color("#bdeaff66") if held else Color("#cceaff4a"))
	c.draw_rect(rect,edge,false,1.25,true)
	if hot or focused:
		c.draw_rect(rect.grow(2),Color("#248abc"),false,1.8,true)
	var pos := rect.position
	var picture := Rect2(pos+Vector2(11,15),Vector2(67,71)) if pair else Rect2(pos+Vector2(15,12),Vector2(92,77))
	c.draw_rect(picture,Color("#d5e5f0"))
	if d.locked:
		_fit(c,H.icon("lock",42),Rect2(picture.get_center()-Vector2(12,12),Vector2(24,24)),H.MUTED)
	else:
		var art := _cover(d.node_id)
		if not art:
			_fit(c,H.icon("book",38),Rect2(picture.get_center()-Vector2(14,14),Vector2(28,28)),H.MUTED)
		else:
			var crop := picture.size * minf(art.get_width()/picture.size.x,art.get_height()/picture.size.y)
			c.draw_texture_rect_region(_muted(art,.28) if dim else art,picture,Rect2((art.get_size()-crop)*.5,crop),Color(1,1,1,.72 if dim else 1.))
		var badge_size := Vector2(71,72) if pair else Vector2(99,84)
		if mark not in Book.SHORT:
			badge_size.y = 54
		if d.has("choice_options"):
			badge_size.x -= 10
		var badge := Rect2(Vector2(rect.end.x-(12 if pair else 15)-badge_size.x-(9 if d.has("choice_options") else 0),rect.get_center().y-badge_size.y*.5),badge_size)
		_fit(c,H.sticker(mark),badge,Color(1,1,1,.73 if dim else 1.))
	var title:String = "尚未解锁" if d.locked else d.title
	var paragraph := shape(title,pair)
	var x := picture.end.x+(10 if pair else 14)
	var text_end := x+(177 if pair else 238)
	var y := rect.get_center().y-(paragraph.get_size().y+23)*.5
	var baseline := y+15
	var number := "№ "+Book.chapter_no(d)
	c.draw_string(H.roman(),Vector2(x,baseline),number,HORIZONTAL_ALIGNMENT_LEFT,-1,17,H.MUTED)
	var line_x := x+H.roman().get_string_size(number,HORIZONTAL_ALIGNMENT_LEFT,-1,17).x+8
	var tag := _tag(d)
	var source: String = Book.ORIGIN.get(str(d.get("node_id","")).get_slice(":",0),"")
	var person: String = Book.SHORT.get(mark,"")
	if pair and not tag.is_empty() or d.get("personal_entry",false) and source!="本篇":
		person = ""
	if not pair and source not in ["","本篇"] and not d.locked:
		person += " "+source
	var font_size := 13 if pair else 15
	var tag_width := H.sans().get_string_size(tag,HORIZONTAL_ALIGNMENT_LEFT,-1,font_size).x
	var marker: bool = current or d.get("personal_entry",false)
	if marker:
		tag_width += 10
	if not tag.is_empty():
		var chip := Rect2(text_end-tag_width,y-1,tag_width,21)
		if marker:
			c.draw_style_box(H.box(H.RED if current else Color.WHITE,H.RED,1,1),chip)
		c.draw_string(H.sans(),Vector2(chip.position.x,baseline),tag,HORIZONTAL_ALIGNMENT_CENTER,tag_width,font_size,Color.WHITE if current else accent)
	var line_end := text_end-tag_width-6
	if not person.is_empty() and line_end-line_x>person.length()*15:
		c.draw_string(H.hui(),Vector2(line_x,baseline),person,HORIZONTAL_ALIGNMENT_LEFT,-1,15,H.MUTED)
		line_x += H.hui().get_string_size(person,HORIZONTAL_ALIGNMENT_LEFT,-1,15).x+6
	if line_end>line_x:
		c.draw_line(Vector2(line_x,baseline-5),Vector2(line_end,baseline-5),Color("#93afc36b"),1.)
	paragraph.draw(c.get_canvas_item(),Vector2(x,y+23),ink)
	if (dim or chosen) and not d.locked and not current:
		var tick := rect.end-Vector2(5,6)
		c.draw_circle(tick,12.5,Color.WHITE)
		c.draw_circle(tick,11,accent)
		_fit(c,H.icon("check" if chosen else "close",30),Rect2(tick-Vector2(7,7),Vector2(14,14)))
	if not d.get("choice_options",[]).is_empty():
		_badge(c,Vector2(rect.end.x+1,rect.get_center().y),item.guide=="cg",false,hover=="choices")
	if not d.get("route_targets",[]).is_empty():
		_badge(c,Vector2(rect.position.x-1,rect.get_center().y),false,true,hover=="targets")

func _badge(c: Control, at: Vector2, gold: bool, cross: bool, hot: bool) -> void:
	var radius := 24. if hot else 22.
	c.draw_texture_rect(_gems.gold if gold else _gems.blue,Rect2(at-Vector2.ONE*radius,Vector2.ONE*radius*2.),false)
	if cross:
		_fit(c,H.icon("right",48),Rect2(at-Vector2(11,11),Vector2(22,22)))
	else:
		c.draw_string(H.roman(),at+Vector2(-17,9),"?",HORIZONTAL_ALIGNMENT_CENTER,34,30,Color("#66400e") if gold else Color.WHITE)

func _bundle(c: Control, box: Rect2, data: Dictionary, hot: bool, bridge_hot: bool) -> void:
	for shift in [8.,4.,0.]:
		c.draw_style_box(H.box(Color("#f6fcff"),Color("#82acc5"),1,3,2),Rect2(box.position+Vector2(0,shift),box.size))
	var twin := H.twin()
	if twin:
		var extent := twin.get_size()
		c.draw_texture_rect_region(twin,box,Rect2(0,extent.y*.45,extent.x*.61,extent.y*.17),Color(1,1,1,.14))
	if hot:
		c.draw_rect(box.grow(2),H.RED,false,1.5,true)
	_fit(c,H.icon("book",64),Rect2(box.position+Vector2(37,30),Vector2(40,40)),H.RED)
	c.draw_string(H.hui(),box.position+Vector2(126,47),"共通线",HORIZONTAL_ALIGNMENT_LEFT,-1,32,H.INK)
	c.draw_string(H.sans(),box.position+Vector2(126,74),"共通第 166 章已通过"+(" · 当前章在此" if data.inside else ""),HORIZONTAL_ALIGNMENT_LEFT,-1,15,H.MUTED)
	c.draw_string(H.sans(),box.position+Vector2(405,59),"展开",HORIZONTAL_ALIGNMENT_LEFT,-1,18,H.RED)
	_fit(c,H.icon("down",36),Rect2(box.position+Vector2(449,43),Vector2(16,16)),H.RED)
	if data.bridge > 0:
		var pill := Rect2(box.get_center()+Vector2(-83,68),Vector2(166,31))
		c.draw_style_box(H.box(Color("#daefff") if bridge_hot else Color("#f7fcff"),Color("#abc7d9"),1,16),pill)
		c.draw_string(H.sans(),pill.position+Vector2(13,21),"衔接章节　%d 章" % data.bridge,HORIZONTAL_ALIGNMENT_LEFT,-1,15,H.INK)
		_fit(c,H.icon("up" if data.middle else "down",32),Rect2(pill.position+Vector2(137,8),Vector2(15,15)),H.RED)
