"""Time the first graph draw and verify navigable pages, no slot interaction."""
from cold import *

PROBE='''var _chart_t:=0
var _chart_prev:=0
var _phase:=""
var _samples:=[]
var _seen:Dictionary={}
var _seen_fonts:Dictionary={}

func _before()->void:
	_chart_t=Time.get_ticks_usec()

func _after()->void:
	var now:=Time.get_ticks_usec()
	if _phase!="":_samples.append([_phase,now-_chart_prev,now-_chart_t])
	_chart_prev=now

func _inspect(attached:Node)->void:
	if attached is CanvasItem and attached.material is ShaderMaterial:
		var mat:ShaderMaterial=attached.material
		if mat.shader!=null and not _seen.has(mat.shader):
			_seen[mat.shader]=mat
			data.paints.append([str(game.get_path_to(attached)),mat.shader.code.length()])
	if attached is Label or attached is Button:
		var font:Font=attached.get_theme_font("font")
		var size:int=attached.get_theme_font_size("font_size")
		var key:=[font,size]
		if font!=null and not _seen_fonts.has(key):
			_seen_fonts[key]=true
			data.fonts.append([font.get_font_name(),size])
	for child in attached.get_children():_inspect(child)

class Marker extends Control:
	func _draw()->void:
		draw_circle(Vector2(4,4),3,Color.WHITE,true,-1,true)
		draw_dashed_line(Vector2.ZERO,Vector2(12,12),Color.WHITE,1.5,2)
		draw_rect(Rect2(2,2,6,6),Color.WHITE,false,1.25,true)
		draw_polyline(PackedVector2Array([Vector2(1,1),Vector2(3,8),Vector2(12,1)]),Color.WHITE,2,true)

func _warm(kind:String)->void:
	_phase="prepare"
	var test:=SubViewport.new()
	test.size=Vector2i(16,16)
	test.disable_3d=true
	test.transparent_bg=true
	test.gui_disable_input=true
	test.render_target_update_mode=SubViewport.UPDATE_ONCE
	if kind in ["materials","combined","paper","veil","city","ink","both"]:
		for shader:Shader in _seen:
			if kind in ["both","city","ink"] and shader.code.contains("hint_screen_texture"):continue
			if kind=="city" and not shader.code.contains("uniform sampler2D city"):continue
			if kind=="ink" and shader.code.contains("uniform sampler2D city"):continue
			if kind=="paper" and not shader.code.contains("uniform sampler2D city"):continue
			if kind=="veil" and not shader.code.contains("hint_screen_texture"):continue
			var mark:=ColorRect.new()
			mark.size=Vector2(16,16)
			mark.material=_seen[shader]
			test.add_child(mark)
	if kind in ["shape","both"]:
		var shape:=Marker.new()
		shape.size=Vector2(16,16)
		test.add_child(shape)
	if kind in ["letters","combined"]:
		for pair:Array in _seen_fonts:
			var txt:=Label.new()
			txt.add_theme_font_override("font",pair[0])
			txt.add_theme_font_size_override("font_size",pair[1])
			txt.text="1A篇"
			test.add_child(txt)
	add_child(test)
	await settle(2)
	test.queue_free()
	_phase=""

func run_case()->void:
	var nav=game._navigation
	data.paints=[]
	data.fonts=[]
	data.visit=[]
	var kind:=OS.get_environment("WFO_KIND")
	data.warm=kind
	var pref:=OS.get_environment("WFO_PREF")
	if pref!="":
		var guard:=get_node_or_null("/root/WinglessBoot/WarmPaper")
		if not check(guard!=null and not guard.prepare_actors and not has_node("/root/WinglessBoot/WarmPortrait"),pref+" title"):return
		if not check(guard._next==0 and guard._hold.is_empty() and guard._shaders.size()==2,pref+" warm"):return
		var expected:=["res://formal/ui/h12_paper.gdshader","res://fast/chart.gdshader"]
		for i in expected.size():
			if not check(guard._shaders[i].resource_path==expected[i],pref+" shader "+str(i)):return
		data.static_mode=pref
	_chart_prev=Time.get_ticks_usec()
	RenderingServer.frame_pre_draw.connect(_before)
	RenderingServer.frame_post_draw.connect(_after)
	_inspect(nav._flow_screen)
	await settle(3)
	if kind!="none":await _warm(kind)
	await settle(3)
	for i in 3:
		_phase=str(i)
		var start:=Time.get_ticks_usec()
		game._open_title_flow("common")
		var ready:=Time.get_ticks_usec()
		await settle(1)
		var shown:=Time.get_ticks_usec()
		if not check(nav._flow_screen.is_open() and nav.is_visible_in_tree() and nav.cleared_catalog_available(),"flow "+str(i)):return
		var view:Dictionary=nav._flow_screen._view
		data.visit.append([ready-start,shown-start,view.size(),nav._flow_screen._sections.size()])
		await settle(9)
		_phase=""
		nav.close()
		await settle(6)
		if not check(not game._playing and game._overlay==null and not nav.visible,"close "+str(i)):return
	data.samples=_samples
	RenderingServer.frame_pre_draw.disconnect(_before)
	RenderingServer.frame_post_draw.disconnect(_after)
'''
def run(tag,kind='none',prior=None):
    code=story_source(False,False)
    a=code.index('func run_case()->void:')
    t=code[:a]+PROBE
    pref=kind if kind in ('off','reduce') else ''
    if pref:kind='none'
    def seed(out):
        cleared(out)
        if pref:
            line='motion_quality="off"' if pref=='off' else 'reduce_motion=true'
            safe_write(out/PROFILE/'formal-saves-cleared/settings.cfg',('[formal_ui]\n'+line+'\n').encode())
        if prior:warm_from(out,QA/'windows'/prior/'ot')
    r=run_case(tag,'ot',t.encode(),111,seed=seed,extra={'WFO_KIND':kind,'WFO_PREF':pref})
    if pref:assert r['static_mode']==pref
    assert r['ok'] and len(r['visit'])==3 and all(k[2:] == r['visit'][0][2:] for k in r['visit'])
    print(tag,kind,[(x[0]//1000,x[1]//1000)for x in r['visit']],{v[0]:v[2]//1000 for v in reversed(r['samples'])})
    print(r['paints'][:4],len(r['fonts']))
if __name__=='__main__':run(*sys.argv[1:])
