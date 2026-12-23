"""Evaluate optional exact-order shader variants against the same source, same renderer."""
from cold import *

PORTRAIT='motion/faces/portrait.gdshader'

def loop_shader(text):
    # The compiler used to inline the entire painted-eye program twice, for
    # the two consecutive source-ordered calls. A uniform loop preserves order,
    # including the narrow cases where the two eye regions overlap.
    t=edit(text,'void fragment() {','uniform int wingless_eye_passes = 2;\n\nvoid fragment() {')
    for fn in ('drawn_blink','lens_blink'):
        tail='original.rgb,' if fn=='lens_blink' else ''
        src='\n'.join('\t\tbase.rgb = '+fn+'(TEXTURE,UV*motion_size,'+tail+'base.rgb,motion_eye'+str(i)+','+x+');'for i,x in enumerate(['0.25','0.75']))
        dest='''		for (int pass_id = 0; pass_id < wingless_eye_passes; pass_id++) {
			bool left_eye = pass_id == 0;
			base.rgb = '''+fn+'(TEXTURE,UV*motion_size,'+tail+'''base.rgb,left_eye ? motion_eye0 : motion_eye1,left_eye ? 0.25 : 0.75);
		}'''
        t=edit(t,src,dest)
    return t
def probe(tag,variants):
    pk,h,s=pck()
    edits={k:func(s[k].decode()).encode() for k,func in variants.items()}
    out=QA/(tag+'.shader.pck')
    safe_write(out,pk.encode(h,edits))
    return out

def specialized(src,single_loop=True):
    # Only select the fast variant after all uniform assignments, and only
    # for materials which can never enter any of the named override blocks.
    k='motion/faces/face.gd'
    text=src[PORTRAIT].decode()
    draws=set(int(s) for s in re.findall(r'motion_socket==(\d+)\.0',text))
    assert 0 not in draws and len(draws)==29
    assert all('motion_socket==' in l or l=='uniform float motion_socket;' for l in text.splitlines() if 'motion_socket' in l)
    simpler=re.sub(r'motion_socket==\d+\.0(?![0-9])','false',text)
    assert simpler.count('motion_socket')==2 and 'motion_socket>=8.0' in simpler
    if single_loop:simpler=loop_shader(simpler)
    path='motion/faces/portrait_common.gdshader'
    t=src[k].decode()
    t=edit(t,'\t_bind_story_eyes(facial,texture_size)','''	_bind_story_eyes(facial,texture_size)
	var socket_used:Variant=_paint.get_shader_parameter(&"motion_socket")
	if socket_used==null or (socket_used is float and socket_used not in %s):
		_paint.shader=preload("res://%s")'''%(str(sorted(float(d) for d in draws)),path))
    bridge='motion/bridge.gd'
    u=edit(src[bridge].decode(),'face.shader.resource_path == "res://motion/faces/portrait.gdshader"','face.shader.resource_path in ["res://motion/faces/portrait.gdshader","res://'+path+'"]')
    return {path:simpler.encode(),k:t.encode(),bridge:u.encode()}

if __name__=='__main__':
    tag=sys.argv[1]
    if '--common' in sys.argv:
        pk,h,s=pck()
        edits=specialized(s,'--no-loop' not in sys.argv)
        out=QA/(tag+'.shader.pck')
        safe_write(out,pk.encode(h,edits))
    else:out=probe(tag,{PORTRAIT:loop_shader})
    single(tag,uncap=True,helper=out)
