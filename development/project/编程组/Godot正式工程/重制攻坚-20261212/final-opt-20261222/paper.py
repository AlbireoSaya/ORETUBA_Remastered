"""Compile the two existing stationery programs and AA line variant early."""
from overlay import read,edit
import re

def install(new):
    k='flowchart/flow_cards.gd'
    source=new[k].decode()
    pattern=r'\tvar shader := Shader\.new\(\)\n\tshader\.code = """(shader_type canvas_item;.*?)"""'
    body,=re.findall(pattern,source,re.S)
    assert body.count('void fragment(')==1 and 'texture(city,crop)' in body
    new['fast/chart.gdshader']=body.encode()
    # Hold one Shader resource. Keep every material and all uniforms local.
    new[k]=re.sub(pattern,'\tvar shader:=preload("res://fast/chart.gdshader")',source,count=1,flags=re.S).encode()
    k='formal/title_startup.gd'
    s=new[k].decode()
    before=s[s.index('\tif boot!=null and not boot.has_node("WarmPortrait")'):s.index('\t\tboot.add_child(warm)')]
    assert 'motion_quality' in before and 'reduce_motion' in before
    repl='''	var with_actors:bool=settings.get_value("formal_ui","motion_quality","auto")!="off" and settings.get_value("formal_ui","reduce_motion",false)!=true
	var key:="WarmPortrait" if with_actors else "WarmPaper"
	if boot!=null and not boot.has_node(key) and DisplayServer.get_name()=="Windows" \\
			and (with_actors or (OS.get_processor_count()>=6 and not OS.has_environment("WINGLESS_CAPTURE_MANAGED"))):
		var warm:=preload("res://fast/prepare.gd").new()
		warm.name=key
		warm.prepare_actors=with_actors
		warm.chart_idle=_chart_idle
'''
    s=edit(s,before,repl)
    new[k]=(s+'''


func _chart_idle()->bool:
	return _selected!=1 and _product.is_empty() and not _opening_requested and not _opening.active()
''').encode()
    k='fast/prepare.gd'
    warm=edit(new[k].decode(),'var _pending := false','var prepare_actors:=true\nvar chart_idle:Callable\nvar _pending := false')
    warm=edit(warm,'\tvar tile := SubViewport.new()', '''	var prepare_chart:=chart_idle.is_valid() and bool(chart_idle.call())
	chart_idle=Callable()
	if not prepare_actors and not prepare_chart:return
	var tile := SubViewport.new()''')
    warm=edit(warm,'\tfor name: String in ["motion/faces/portrait.gdshader","motion/actors/display.gdshader"]:', '''	if prepare_chart:_paper(tile,tex)
	var actor_shaders:=["motion/faces/portrait.gdshader","motion/actors/display.gdshader"] if prepare_actors else []
	for name:String in actor_shaders:''')
    warm=edit(warm,'\tif OS.get_processor_count()>=4 and not OS.has_feature("nothreads"):', '\tif prepare_actors and OS.get_processor_count()>=4 and not OS.has_feature("nothreads"):')
    new[k]=(warm+'\n\n'+read('paper.gdpart')).encode()
