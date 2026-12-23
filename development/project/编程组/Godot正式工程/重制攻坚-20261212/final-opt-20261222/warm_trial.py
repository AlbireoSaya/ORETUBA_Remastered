"""Measure real first-actor display, including the cost of preparing a mesh shader."""
from profile_motion import *
from overlay import read
import re

def mesh(warm,mode):
    if mode=='plain':return warm
    assert mode in ('triangle','both','linear','combo')
    if mode!='linear':
        warm+= '\n\n'+read('triangle.gdpart')
        warm=edit(warm,'\t\tvar sprite := Sprite2D.new()','''			var body:=BodySample.new()
			body.base=tex
			body.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR
			body.texture_repeat=CanvasItem.TEXTURE_REPEAT_DISABLED
			body.material=material
			tile.add_child(body)
'''+('' if mode=='both' else '\t\t\tcontinue\n')+'''\t\tvar sprite := Sprite2D.new()''')
    if mode in ('combo','linear'):
        warm=edit(warm,'\t\tsprite.centered=false','''		sprite.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR
		sprite.texture_repeat=CanvasItem.TEXTURE_REPEAT_DISABLED
		sprite.centered=false''')
    return warm

def trial(label,mode):
    pk,h,src=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    k='fast/prepare.gd'
    warm=mesh(full[k].decode(),mode)
    warm=edit(warm,'\tadd_child(tile)\n','''	var _measured:=Time.get_ticks_usec()
	add_child(tile)
	RenderingServer.frame_post_draw.connect(func()->void:print("BODY SAMPLE ",Time.get_ticks_usec()-_measured),CONNECT_ONE_SHOT)
''')
    sample=QA/(label+'.warm.pck')
    safe_write(sample,pk.encode(h,{k:warm.encode()}))
    t=read_old('after01')
    t=edit(t,'\tdata.perf=preload("res://formal/portrait_reuse.gd").profile()','\tdata.motion_cache=load("res://motion/asset_io.gd").stats()')
    t=identity(t,False,sample)
    r=run_case(label,'ot',t.encode(),160,extra={'WFO_MOUNT':'1'})
    assert len(r['visits'])==1 and r['visits']['ot']['restored']
    m=QA/'windows'/label/'ot'
    before,=map(int,re.findall(r'BODY SAMPLE (\d+)',(m/'engine.log').read_text('utf8',errors='replace')))
    first=next(f for f in r['visits']['ot']['draws'] if f[-1])
    values=summary(r)['ot']
    values.update(warm_ms=before/1000,mode=mode,first_ms=first[2]/1000)
    save_json(m/'gpu.json',values)
    print(label,mode,'warm',values['warm_ms'],'first',values['first_ms'])
if __name__=='__main__':trial(*sys.argv[1:])
