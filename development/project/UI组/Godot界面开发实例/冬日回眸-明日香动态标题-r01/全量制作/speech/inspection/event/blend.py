"""Generate an isolated pair of Godot files. No operation touches the old code or any artwork."""
from __future__ import annotations
from candidate2 import second
from evidence import EXTRA_PINS,MASTER,sha,checked,build,records,U,H,dump
import json
import math
from subset import scope

A_CUTS=[
    (1,0,0,dict(left=[[-9,-53.4],[0,-50.3],[23,-44.1],[52,-37.2]])),
    (8,0,1,dict(code=2,right=[[-30,55],[-5,49],[12,41],[41,31]],keep_fringe=[0,3])),
    (10,1,1,dict(right=[[-2,28.5],[8,25.9],[20,21.6],[31,14.4]])),
    *[(n,0,1,dict(right=[[0,39.8],[13,34],[39,26.8]])) for n in (13,15,16)],
    (25,0,1,dict(right=[[-7,36],[9,30.7],[32,25.1]])),
    (31,0,1,dict(right=[[-4,55],[11,51.2],[27,44.8],[47,33.5]])),
    (44,0,1,dict(code=3,right=[[-26,55],[-3,49.5],[15,44.8],[65,35.3]])),
    (44,1,0,dict(right=[[1,88],[17,80.5],[47,80.5]])),
    (49,0,1,dict(right=[[0,49],[15,46],[35,44]])),
    (49,1,0,dict(left=[[0,-37],[10,-32],[21,-28.4],[37,-23.8]])),
    (50,0,1,dict(right=[[-11,44],[2,36],[11,30],[34,25.7]])),
    (51,0,1,dict(right=[[-10,44],[3,35],[10,29],[32,25.1]])),
    *[(n,1,0,dict(left=[[0,-28.5],[12,-25.5],[23,-21.7],[31,-19.5]])) for n in (50,51)],
    (61,0,0,dict(lower={1:29.,2:37.,3:36.,10:35.,11:30.,12:28.5,14:24.,16:13.5})),
    (62,0,0,dict(lower={2:71.,10:65.,11:54.,12:46.,13:38.,14:30.})),
]

def validate_clip(side,eye):
    assert 2<=len(side)<=4
    assert all(len(row)==2 and all(math.isfinite(c) for c in row) for row in side)
    assert all(u[0]<v[0] for u,v in zip(side,side[1:]))
    assert all(eye['lo']-160<x<eye['hi']+160 and abs(y)<450 for y,x in side)
    return [v for pt in (side+[side[-1]]*(4-len(side))) for v in pt]


def profile(rows,cards,active,cuts):
    assert sorted(set(active))==active
    by_eye={}
    for n,i,j,p in cuts:
        q=rows[n-1]
        e=cards[q['id']]['people'][i]['eyes'][j]
        assert e['style']==0
        key=(n,i,j)
        if key in by_eye: raise ValueError('Duplicate eye '+str(key))
        by_eye[key]=p
    output={}
    for n in active:
        q=rows[n-1]
        assert q['n']==n and q['eyes']
        c=cards[q['id']]
        entry={}
        serial=0
        for i,p in enumerate(c['people']):
            for j,e in enumerate(p['eyes']):
                meta=by_eye.get((n,i,j),{})
                if e['style']==0:
                    fields={'code':int(meta.get('code',1))}
                    for side in ('left','right'):
                        if side in meta: fields[side]=validate_clip(meta[side],e)
                    if 'keep_fringe' in meta:
                        keep=meta['keep_fringe']
                        assert len(set(keep))==len(keep) and all(0<=h<len(e['fringe']) for h in keep)
                        fields['keep']=keep
                    if 'lower' in meta:
                        fields['floor']={str(k):v for k,v in meta['lower'].items()}
                        for k,y in fields['floor'].items():
                            old=e['line'][int(k)]
                            assert 0<=int(k)<=16 and old[1]<y and abs(y-old[2])<=max(40.,3*e['weight'])
                    entry[str(serial)]=fields
                elif meta: raise ValueError('Special title eye '+q['id'])
                serial+=1
        assert q['sha256'] not in output
        if entry: output[q['sha256']]=entry
    return output


def surface(chart):
    src=MASTER.with_name('surface.gd')
    assert sha(src)==EXTRA_PINS[src]
    raw=src.read_text('utf8')
    def patch(old,new):
        nonlocal raw
        assert raw.count(old)==1,old
        raw=raw.replace(old,new)
    data=',\n'.join('\t"'+k+'": '+json.dumps(v,ensure_ascii=False,separators=(',',':')) for k,v in sorted(chart.items()))
    patch('const COLS := 161',"""# Generated from the admitted card digest and the existing actor/eye order.
# Each side is an ordered (local y, x) polyline. The original plate supplies
# the hair outside it, including at intermediate closures.
const FINISH := {
"""+data+'\n}\nconst COLS := 161')
    patch('\tvar count := 0',"""	var corrections: Dictionary = FINISH.get(card.get("sha256",""),{})
	var finishes := _v4s(MAX_EYES)
	var edges := _v4s(4*MAX_EYES)
	var count := 0""")
    patch('\t\t\tvar hairs := mini(5,fringe.size())',"""			var adjust: Dictionary = corrections.get(str(k),{})
			var floor_y: Dictionary = adjust.get("floor",{})
			if adjust.has("keep"):
				var kept: Array = []
				for point in adjust.keep:
					kept.append(fringe[int(point)])
				fringe = kept
			finishes[k] = Vector4(adjust.get("code",0),1. if adjust.has("left") else 0.,1. if adjust.has("right") else 0.,0.)
			for side in 2:
				var path: Array = adjust.get("left" if side==0 else "right",[])
				if path.size()==8:
					edges[4*k+side*2] = Vector4(path[0],path[1],path[2],path[3])
					edges[4*k+side*2+1] = Vector4(path[4],path[5],path[6],path[7])
			var hairs := mini(5,fringe.size())""")
    patch('Vector4(v[0],v[1],v[2],v[3])','Vector4(v[0],v[1],floor_y.get(str(j),v[2]),v[3])')
    patch('\t_mat.set_shader_parameter(&"cg_complexion",skin)',"""	_mat.set_shader_parameter(&"cg_complexion",skin)
	_mat.set_shader_parameter(&"cg_finish",finishes)
	_mat.set_shader_parameter(&"cg_hair_edges",edges)""")
    return raw


CORNER="""// Up to four measured points per side in the rotated eye coordinate system.
float edge_value(float y, vec4 lower_points, vec4 upper_points) {
    vec2 a=lower_points.xy;
    vec2 b=lower_points.zw;
    if (y>b.x && upper_points.x>b.x) {
        a=b;
        b=upper_points.xy;
    }
    if (y>b.x && upper_points.z>b.x) {
        a=b;
        b=upper_points.zw;
    }
    return mix(a.y,b.y,clamp((y-a.x)/max(.001,b.x-a.x),0.,1.));
}

float corner_profile(vec2 pt, int i) {
    vec4 rule=cg_finish[i];
    float mask=1.;
    if(rule.y>.5) {
        float left_bound=edge_value(pt.y,cg_hair_edges[4*i],cg_hair_edges[4*i+1]);
        mask*=smoothstep(left_bound-1.23,left_bound+.67,pt.x);
    }
    if(rule.z>.5) {
        float right_bound=edge_value(pt.y,cg_hair_edges[4*i+2],cg_hair_edges[4*i+3]);
        mask*=1.-smoothstep(right_bound-.74,right_bound+1.23,pt.x);
    }
    return mask;
}

"""


def shader():
    current=second()
    old=MASTER.with_name('paper.gdshader').read_text('utf8')
    raw=current[:current.index('float corner_profile(')]+CORNER+current[current.index('vec3 blend_fringe('):]
    def patch(previous,nxt):
        nonlocal raw
        assert raw.count(previous)==1,previous
        raw=raw.replace(previous,nxt)
    patch('uniform bool cg_wire;','uniform vec4 cg_finish[8];\nuniform vec4 cg_hair_edges[32];\nuniform bool cg_wire;')
    # Keep the original eyelid implementation as the default when no
    # matching picture and eye was approved for the new finish.
    raw=raw.replace('blend_fringe(', 'finish_fringe(').replace('eye_at(sampler2D','finish_eye(sampler2D')
    original=old[old.index('vec3 blend_fringe('):old.index('void fragment()')]
    patch('void fragment()',original+'void fragment()')
    patch('if(shut>.0001) { texel.rgb = eye_at(TEXTURE,texel.rgb,p,i,shut); }',
        """if(shut>.0001) {
            if(cg_finish[i].x>.5) { texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut); }
            else { texel.rgb = eye_at(TEXTURE,texel.rgb,p,i,shut); }
        }""")
    patch('distance(cg_chart[i].xy,vec2(309.410548,168.827586))<.01','int(cg_finish[i].x)==3')
    patch('if(distance(cg_chart[i].xy,vec2(451.,168.5))<.01 && knot.x>29.) {continue;}','')
    raw=raw.replace('distance(cg_chart[i].xy,vec2(451.,168.5))<.01','int(cg_finish[i].x)==2')
    patch('vec3 colour = mix(lateral.rgb/max(.001,lateral.a),below,.19+.81*y01);',"""vec3 colour = mix(lateral.rgb/max(.001,lateral.a),below,.19+.81*y01);
    float wing_d = min(point.x-b.x,b.y-point.x);
    if(wing_d<2.62*width) {
        // Rejoin an unobstructed, illuminated temple at the actual height.
        float anchor = u<.5 ? b.x-.49*width : b.y+.49*width;
        vec4 side_tint = vec4(colour,1.)*.13;
        side_tint += tone_point(plate,anchor,point.y,.55,colour,i);
        side_tint += tone_point(plate,anchor,point.y-.41*width,.25,colour,i);
        side_tint += tone_point(plate,anchor,point.y+.41*width,.25,colour,i);
        vec3 rim_col = side_tint.rgb/max(.001,side_tint.a);
        colour = mix(colour,rim_col,1.-smoothstep(-.2*width,2.62*width,wing_d));
    }""")
    patch('curve.x -= 2.6*side_pad;', 'curve.x -= 2.6*side_pad;')
    patch('curve.z += 5.3*side_pad;','curve.z += 5.3*side_pad;')
    patch('smoothstep(.61,.98,wing)*smoothstep(.04,.51,depth)','smoothstep(.54,.95,wing)*smoothstep(.01,.38,depth)')
    assert 'distance(cg_chart[i]' not in raw
    return raw


def build_files(no,active,cuts,focus=None):
    rows,cards=build()
    target=U/'revisions'/f'{no:02d}'
    target.mkdir(exist_ok=True,parents=True)
    compiled=profile(rows,cards,active,cuts)
    files={'surface.gd':surface(compiled).encode('utf8'),'paper.gdshader':shader().encode('utf8')}
    if focus: files['candidate.gd']=scope(focus)
    for label,data in files.items(): print(label,checked(target/label,data))
    print('adjusted',len(compiled),sum(len(v) for v in compiled.values()))


if __name__=='__main__':
    # A small, explicitly selected trial before broad use.
    chosen=[1,2,5,6,8,10,13,15,16,17,18,25,31,34,36,44,49,50,51,61,62]
    build_files(3,chosen,A_CUTS,chosen)

