"""Timestamp chapter work, previous-frame tail, process and driver submission."""
from profile_motion import *
import re

def trial(full,stages):
    if 'shelf' in stages:
        import preshow
        new={'fast/shelf.gd':full['fast/shelf.gd']}
        preshow.install(full,new)
        k='fast/shelf.gd'
        a=new[k].decode()
        a=edit(a,'\t\t_loaded[path]=shader','\t\tprint("WARM ",path," ",Time.get_ticks_usec())\n\t\t_loaded[path]=shader')
        new[k]=a.encode()
        return new
    warm=full['fast/prepare.gd'].decode()
    capture='formal/presentation_stage.gd'
    programs=['r40/reading/reader','formal/ui/h12_veil','ot_transition_basics','ot_transition_approx']
    out={}
    if 'clip'in stages:
        t=full[capture].decode()
        code,=re.findall('const CANVAS_CLIP_SHADER := """(.*?)"""',t,re.S)
        out['fast/clip.gdshader']=code.encode()
        out[capture]=edit(t,'_canvas_clip_shader = Shader.new()\n\t\t\t_canvas_clip_shader.code = CANVAS_CLIP_SHADER','_canvas_clip_shader = preload("res://fast/clip.gdshader")').encode()
        programs.append('fast/clip')
    if 'reader'in stages:programs=programs[:1]
    if 'transition'in stages:programs=programs[2:4]
    if 'both'in stages:programs=[p for p in programs if 'veil' not in p]
    if stages:
        warm=edit(warm,'\tvar outline:=EdgeSample.new()','''	for hold:String in %s:
		var paint=load("res://"+hold+".gdshader")
		_shaders.append(paint)
		var mat:=ShaderMaterial.new()
		mat.shader=paint
		for u:Dictionary in paint.get_shader_uniform_list():
			if u.get("type")==TYPE_OBJECT:
				mat.set_shader_parameter(u.name,tex)
		var item:=TextureRect.new()
		item.texture=tex
		item.size=Vector2(8,8)
		item.material=mat
		tile.add_child(item)
	var outline:=EdgeSample.new()'''%json.dumps(programs))
        out['fast/prepare.gd']=warm.encode()
    return out

def test(tag,*stages):
    pk,h,src=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    helper=QA/(tag+'.graph.pck')
    active='active' in stages
    out=trial(full,[x for x in stages if x!='active'])
    t=story_source(False,False)
    if out:
        safe_write(helper,pk.encode(h,out))
        t=edit(t,'\tdata.baseline=false','\tif not ProjectSettings.load_resource_pack("'+helper.as_posix()+'"):get_tree().quit(81);return\n\tdata.baseline=false')
    t=edit(t,'func trace()->void:', '''var before_draw:=0
var before_process:=0
func pre()->void:
	before_draw=Time.get_ticks_usec()

func frames()->void:
	before_process=Time.get_ticks_usec()

func trace()->void:''')
    t=edit(t,'\tRenderingServer.frame_post_draw.connect(trace)','''	get_tree().process_frame.connect(frames)
	RenderingServer.frame_pre_draw.connect(pre)
	RenderingServer.frame_post_draw.connect(trace)''')
    t=edit(t,'\tvar elapsed:=now-tick','''	current.timings.append([Engine.get_frames_drawn(),tick,before_process,before_draw,now])
	var elapsed:=now-tick''')
    t=edit(t,'current={"chapter":source,','current={"timings":[],"chapter":source,')
    t=edit(t,'\tnav._confirm_jump()','''	current.jump=Time.get_ticks_usec()
	nav._confirm_jump()
	current.confirmed=Time.get_ticks_usec()''')
    r=run_case(tag,'ot',t.encode(),260,base=False,extra={'WFO_MOUNT':'1'} if out else None,foreground=active)
    dump(tag)
def dump(tag):
    p=QA/'windows'/tag/'ot';r=load(p/'result.json')
    v=r['visits']['ot']
    print(tag,r['ok'],v['count'],'jump',(v['confirmed']-v['jump'])/1000)
    times={a[0]:a for a in v['timings']}
    for f,now,dt,id,x,moved in sorted(v['draws'],key=lambda x:-x[2])[:10]:
        _,a,b,c,d=times[f]
        print(f,id[:30],round(dt/1000,2),[round((v-u)/1e3,1) for u,v in [(a,b),(b,c),(c,d)]],moved)
if __name__=='__main__':test(*sys.argv[1:])
