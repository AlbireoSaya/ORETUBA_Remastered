extends RefCounted
## UI-only shaders, shared programs and a single cached variation of the dialogue font.
const H := preload("res://formal/ui/h12.gd")
const UI := preload("res://flowchart/flow_ui.gd")
static var _wash: Shader
static var _halo: Shader
static var _still_wash: Shader
static var _still_halo: Shader
static var _strong: FontVariation
static var _blue: Texture2D
static var _gold: Texture2D

static func steady(book) -> bool:
	return H.reduced or (book.player_available() and book.host._ui.values.get("reduce_flash",false))

static func typeface(selected: bool) -> Font:
	if not selected:return H.hui()
	if _strong==null:
		_strong=FontVariation.new()
		_strong.base_font=H.hui()
		_strong.variation_embolden=.67
		_strong.spacing_glyph=1
	return _strong

static func layer(parent: Control, key: String, sh: Shader) -> ColorRect:
	var node:=ColorRect.new()
	node.name=key
	node.mouse_filter=Control.MOUSE_FILTER_IGNORE
	var mat:=ShaderMaterial.new()
	mat.shader=sh
	node.material=mat
	parent.add_child(node)
	return node

static func beacon(parent: Control,quiet:bool) -> ColorRect:
	if _halo==null:
		_halo=Shader.new()
		_halo.code="""shader_type canvas_item;
render_mode unshaded;
// Shared by visible chapter badges; no per-frame rebuild of the chart.
uniform bool still=false;
varying float fade;
void vertex(){fade=COLOR.a;}
float glint(vec2 v){
	v=abs(v);
	return exp(-v.x*6.-v.y*49.)+exp(-v.x*47.-v.y*5.);
}
void fragment(){
	vec2 q=2.*UV-1.;
	float t=still?1.0:TIME*2.15;
	float r=length(q);
	float amp=.5+.5*sin(t);
	float halo=(1.-smoothstep(.54,1.,r))*smoothstep(.47,.62,r);
	float star=glint(q-vec2(.43,-.42))*(.55+.43*amp)+glint(q-vec2(-.52,.29))*(.95-.7*amp);
	float fillet=1.-smoothstep(.0,.037,abs(r-(.61+.033*amp)));
	star+=.28*fillet*(.6+.4*cos(atan(q.y,q.x)*3.-t));
	vec3 tint=mix(vec3(1.,.71,.12),vec3(1.,.997,.89),smoothstep(.26,.74,star));
	COLOR=vec4(tint,min(.98,star+halo*(.22+.27*amp))*fade);
}
"""
	var node:=layer(parent,"GuideGlow",_halo)
	tune(node,quiet)
	return node

static func tune(node:ColorRect,quiet:bool)->void:
	if quiet and _still_halo==null:
		_still_halo=Shader.new()
		_still_halo.code=_halo.code.replace("TIME","0.0")
	var mat:ShaderMaterial=node.material
	var wanted:=_still_halo if quiet else _halo
	if mat.shader!=wanted:mat.shader=wanted
	mat.set_shader_parameter("still",quiet)

static func cg_width(caption:String)->float:
	return 112. if caption=="分支 CG" else 94.

static func tag(b: Control,text: String, right: float, height: float, gold: bool) -> float:
	var wide:=cg_width(text) if gold else 118.
	var box:=Panel.new()
	box.name="NewCG" if gold else "Recommended"
	b.add_child(box)
	box.mouse_filter=Control.MOUSE_FILTER_IGNORE
	box.position=Vector2(right-wide,roundf((height-32.)*.5))
	box.size=Vector2(wide,32)
	var ink:=Color("#854004") if gold else Color("#094d8f")
	var edge:=Color("#dc8a1a") if gold else Color("#3684c7")
	box.add_theme_stylebox_override("panel",H.box(Color("#fff9e9ef") if gold else Color("#f6fdffef"),edge,1,16,1))
	if _blue==null:
		_blue=H.svg('<path fill="#0c5ebc" d="M1 9 6 3H18L23 9 12 22Z"/><path fill="#52cfff" d="M1 9 6 3 9 9 12 22ZM15 9 18 3 23 9Z"/><path fill="#e0ffff" d="M6 3H18L15 9H9Z"/><path fill="#2392ef" d="M9 9H15L12 22Z"/><path stroke="white" stroke-opacity=".83" d="M1 9H23M9 9 12 3 15 9"/>',44,44,"0 0 24 24")
		_gold=H.svg('<path fill="#f6990c" stroke="#d77a07" stroke-width=".6" d="M10 1Q11 11 20 12 11 13 10 23 9 13 0 12 9 11 10 1Z"/><path fill="#ffbc21" d="M19 0 20.4 4 24 5 20.4 6 19 10 17.6 6 14 5 17.6 4Z"/><path fill="#fff5cf" d="M10 7 11 11 15 12 11 13 10 17 9 13 5 12 9 11Z"/>',44,44,"0 0 24 24")
	H.pic(box,_gold if gold else _blue,Rect2(10,6,20,20))
	UI.caption(box,text,Rect2(31,0,wide-38,32),16,ink,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	return right-wide-9.

static func option(b:Button,index:int,info:Dictionary,height:float,width:float,book) -> void:
	var blue:bool=info.blue
	var gold:bool=info.gold
	var selected:bool=info.selected
	var color:=Color("#1f669b") if selected else Color("#83aed2") if blue else Color("#dc9629") if gold else Color("#b9d3e6")
	var deep:=Color("#80460e") if gold and not blue else Color("#10365e")
	if selected:color=deep
	for key:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		var over:=key not in ["normal","disabled"]
		b.add_theme_stylebox_override(key,H.box(Color("#eff8ff"),Color("#1488ce") if over else color,2 if selected or over else 1,7,2 if over else 0))
	var focus:=H.box(Color.TRANSPARENT,Color("#0972af"),2,7)
	b.add_theme_stylebox_override("focus",focus)
	if _wash==null:
		_wash=Shader.new()
		_wash.code="""shader_type canvas_item;
render_mode unshaded;
// The blue field is faceted. The amber field is smooth translucent ink,
// with two drifting currents of light. A dual affordance retains both fields.
uniform bool blue = false;
uniform bool amber = false;
uniform bool selected = false;
uniform bool still = false;
uniform bool strong = false;
uniform vec2 extent = vec2(800.,72.);
varying float fade;
void vertex(){fade=COLOR.a;}

float seed(vec2 p){
	return fract(sin(dot(p,vec2(71.73,159.37)))*5173.63);
}
float spark(vec2 p,float x,float y,float t){
	vec2 d=abs(p-vec2(x,y))*extent;
	float s=exp(-d.x*.20-d.y*1.35)+exp(-d.x*1.35-d.y*.20);
	return s*(.24+.76*pow(max(0.,cos(t)),6.));
}
vec3 crystal(vec2 p,float t,float beam) {
	// A tilted rhombus lattice, split by each facet's straight diagonal.
	vec2 v=vec2(p.x*8.45+p.y*1.13,p.y*1.24-p.x*7.88)+vec2(.68,.21);
	vec2 tile=floor(v);
	vec2 f=fract(v);
	float cut=seed(tile+8.67)>.48 ? f.x-f.y:f.x+f.y-1.;
	float k=seed(tile+vec2(6.1,step(0.,cut)*19.5))*.78+.19*step(0.,cut);
	k=clamp(k+.12*(f.y-f.x),0.,1.);
	float edge=min(abs(cut)*.72,min(min(f.x,1.-f.x),min(f.y,1.-f.y)));
	float line=1.-smoothstep(.0,.024,edge);
	vec3 lo=selected?vec3(.06,.37,.72):vec3(.21,.56,.89);
	vec3 hi=selected?vec3(.54,.85,1.):vec3(.81,.96,1.);
	vec3 base=mix(lo,hi,k);
	float coat=mix(.49,.035,smoothstep(.19,.61,p.x));
	base=mix(base,selected?vec3(.40,.73,.99):vec3(.88,.97,1.),coat);
	base+=vec3(.13,.16,.15)*line*(.4+.6*beam);
	base+=vec3(.32,.36,.4)*beam*(.4+.6*k);
	base=mix(base,vec3(.09,.46,.84),.15*smoothstep(.9,1.,p.y));
	return base;
}
vec3 glow(vec2 p,float t,float beam) {
	float a=sin(p.x*5.4+t+.2)*.26+.54;
	float b=cos(p.x*7.5-t)*.17+.64;
	float h=(p.y-a);
	float g=(p.y-b);
	float wave=.28*exp(-14.*h*h)+.22*exp(-43.*g*g)+.11*(1.-smoothstep(.0,.023,abs(h)));
	vec3 low=selected?vec3(.99,.625,.16):vec3(1.,.769,.29);
	vec3 high=selected?vec3(1.,.871,.47):vec3(1.,.952,.76);
	vec3 base=mix(high,low,smoothstep(.01,.98,p.x)*.76+.2*p.y);
	return mix(base,vec3(1.,1.,.925),wave+beam*.44);
}
void fragment(){
	vec2 p=UV;
	vec2 edge=abs((p-.5)*extent)-extent*.5+5.;
	float corner=length(max(edge,vec2(0.)))-5.;
	float alpha=(1.-smoothstep(-1.,.15,corner))*fade;
	float moving=still?.24:fract(TIME/5.85);
	float t=moving*6.2831853;
	float travel=fract(.77*p.x+.037*p.y-moving+.53)-.5;
	float beam=exp(-travel*travel/.0049);
	vec3 base=selected?mix(vec3(.56,.77,.923),vec3(.80,.923,1.),p.x):mix(vec3(.947,.976,.998),vec3(1.),p.x);
	if(blue){base=crystal(p,t,beam);}
	if(amber){
		float border=blue?smoothstep(.53,.86,p.x+.035*sin(t+p.y*2.)):1.;
		base=mix(base,glow(p,t,beam),border);
	}
	if(blue||amber){
		float star=spark(p,.54,.28,t-2.6)+spark(p,.13,.73,t-1.3)+spark(p,.80,.19,t-3.9)+spark(p,.41,.88,t-.4)+spark(p,.947,.69,t-4.45);
		base+=vec3(.65,.65,.7)*min(1.,star);
		base=mix(base,vec3(1.),.30*(1.-smoothstep(.0,.08,p.y)));
	}
	if(strong){base=mix(base,vec3(1.),.22);}
	COLOR=vec4(base,alpha);
}
"""
	# Plain rows and reduced-effects settings use a TIME-free program. They
	# cannot request continuous redraw on an otherwise idle chart.
	var quiet:=not (gold or blue) or steady(book)
	if quiet and _still_wash==null:
		_still_wash=Shader.new()
		_still_wash.code=_wash.code.replace("TIME","0.0")
	var wash:=layer(b,"Light",_still_wash if quiet else _wash)
	wash.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT,Control.PRESET_MODE_MINSIZE,2)
	var mat:ShaderMaterial=wash.material
	for key:String in ["blue","gold","selected"]:
		mat.set_shader_parameter("amber" if key=="gold" else key,info[key])
	mat.set_shader_parameter("strong",H.contrast)
	mat.set_shader_parameter("extent",Vector2(790.,height))
	mat.set_shader_parameter("still",quiet)
	var medallion:=Panel.new()
	b.add_child(medallion)
	medallion.mouse_filter=Control.MOUSE_FILTER_IGNORE
	medallion.position=Vector2(19,roundf((height-36.)*.5))
	medallion.size=Vector2(36,36)
	medallion.add_theme_stylebox_override("panel",H.box(deep if selected else Color("#ffffffad"),Color.WHITE if selected else color,1,18))
	UI.caption(medallion,"%02d"%index,Rect2(0,0,36,36),17,Color.WHITE if selected else deep,"roman",HORIZONTAL_ALIGNMENT_CENTER)
	var ink:=deep if selected or blue or gold else H.MUTED if b.disabled else H.INK
	var label:=UI.wrapped(b,info.text,Rect2(73,0,width,height),23,ink)
	label.name="OptionText"
	label.add_theme_font_override("font",typeface(selected))
	if selected or blue or gold:
		label.add_theme_constant_override("outline_size",4 if selected else 2)
		label.add_theme_color_override("font_outline_color",Color.WHITE if selected else Color("#ffffffc9"))
	var labels:=Control.new()
	b.add_child(labels)
	labels.mouse_filter=Control.MOUSE_FILTER_IGNORE
	labels.set_anchors_and_offsets_preset(Control.PRESET_RIGHT_WIDE)
	labels.offset_left=-300
	labels.offset_right=0
	var x:=281.
	if gold:x=tag(labels,info.cg_caption,x,height,true)
	if blue:x=tag(labels,info.caption,x,height,false)
	if not info.detail.is_empty():
		var note:=UI.caption(labels,info.detail,Rect2(x-66,0,66,height),15,deep,"sans",HORIZONTAL_ALIGNMENT_CENTER)
		note.add_theme_constant_override("outline_size",3)
		note.add_theme_color_override("font_outline_color",Color.WHITE)
