"""Time GL resource materialization separately from the first actual draw.
A private eight-pixel viewport is the only consumer in this test. The caller
chooses a single variable for each repeat in the same released renderer.
"""
from shader_probe import *
from landing import code_for
import re

def run(tag,mode,*args):
    pk,h,orig=pck()
    base=pk.parse((GAME/PCK).read_bytes())
    k='fast/prepare.gd'
    warm=base[k].decode()
    shader=base[PORTRAIT].decode()
    if 'loops' in mode:shader=loop_shader(shader)
    if 'simple' in mode:
        shader=shader[:shader.index('vec3 drawn_blink')]+'''vec3 drawn_blink(sampler2D source,vec2 pixel,vec3 opened,vec4 box,float row) {return opened;}\n'''+shader[shader.index('void fragment()'):]
    if 'compact' in mode:
        shader=re.sub(r'//[^\n]*','',shader)
        shader=re.sub(r'[ \t]+',' ',shader)
        shader=re.sub(r' *\n+ *','\n',shader)
    if 'no_light' in mode:
        if 'render_mode' not in shader:shader=edit(shader,'shader_type canvas_item;','shader_type canvas_item;\nrender_mode unshaded;')
    warm=edit(warm,'["motion/faces/portrait.gdshader","motion/actors/display.gdshader"]','["motion/faces/portrait.gdshader"]')
    warm=edit(warm,'\t\tvar program :=','\t\tprint("MEASURE START ",Time.get_ticks_usec())\n\t\tvar program :=')
    warm=edit(warm,'\t\t_shaders.append(program)','''		print("MEASURE FILE ",Time.get_ticks_usec())
		_shaders.append(program)
		if not program.get_rid().is_valid():push_error("RID")
		print("MEASURE SHADER ",Time.get_ticks_usec())
		if program.get_shader_uniform_list().size()<2:push_error("uniform list")
		print("MEASURE PARAM ",Time.get_ticks_usec())''')
    warm=edit(warm,'\t\ttile.add_child(sprite)','''		tile.add_child(sprite)
		if not material.get_rid().is_valid():push_error("RID")
		print("MEASURE MATERIAL ",Time.get_ticks_usec())
	print("MEASURE CHILD ",Time.get_ticks_usec())''')
    warm=edit(warm,'\tRenderingServer.frame_post_draw.connect(tile.queue_free,CONNECT_ONE_SHOT)','''	print("MEASURE ATTACH ",Time.get_ticks_usec())
	RenderingServer.frame_pre_draw.connect(func()->void:print("MEASURE PRE ",Time.get_ticks_usec()),CONNECT_ONE_SHOT)
	RenderingServer.frame_post_draw.connect(func()->void:print("MEASURE POST ",Time.get_ticks_usec()),CONNECT_ONE_SHOT)
	RenderingServer.frame_post_draw.connect(tile.queue_free,CONNECT_ONE_SHOT)
	_watch()''')
    warm+='''
func _watch()->void:
	for i in 5:
		await RenderingServer.frame_post_draw
		print("MEASURE CHECK",i," ",Time.get_ticks_usec())
'''
    path=QA/(tag+'.measure.pck')
    safe_write(path,pk.encode(h,{k:warm.encode(),PORTRAIT:shader.encode()}))
    def seed(out):
        if args:warm_from(out,QA/'windows'/args[0]/'enter')
    t=code_for(False,path)
    r=run_case(tag,'enter',t.encode(),85,seed=seed,extra={'WFO_MOUNT':'1'})
    folder=QA/'windows'/tag/'enter'
    clocks=[]
    for l in (folder/'engine.log').read_text('utf8').splitlines():
        if l.startswith('MEASURE '):clocks.append((l.split()[1],int(l.split()[-1])))
    assert clocks
    times=[(k,round((ts-clocks[max(0,i-1)][1])/1e3,1))for i,(k,ts) in enumerate(clocks)]
    print(mode,times)
    save_json(folder/'measure.json',dict(mode=mode,prior=list(args),values=times))
if __name__=='__main__':run(*sys.argv[1:])
