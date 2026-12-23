"""Signed, card-specific eyelid refinements. Build isolated evidence first.
No image is read or generated. The stage and catalog stay byte-for-byte unchanged.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
import json
import math
import re
from agenda import U,P,H,MASTER,read,records,dump,sha,build
from blend import A_CUTS,validate_clip,surface as base_surface,shader as base_shader
from evidence import checked
from subset import scope

SIDES=U.parent/'fringe'/'cuts.jsonl'
WATCH=H.parent/'event_sight'
# Corrections for visible ink or sclera outside the old lid envelope.
# Keys address the existing 17 horizontal samples, in the unrotated eye frame.
OWN=[
    *A_CUTS,
    (77,1,0,dict(pad=[0.,10.],right=[[-29,48],[-17,54],[-8,54],[0,44]])),
    (88,0,0,dict(pad=[0.,6.],lower={15:12.5,16:12.8})),
    (100,0,0,dict(pad=[0.,5.],lower={16:3.5})),
    (100,1,0,dict(pad=[0.,5.5],lower={16:3.5})),
    (101,0,0,dict(pad=[0.,8.],upper={15:-12.5,16:-11.0})),
    (101,1,0,dict(pad=[0.,5.5])),
    *[(n,0,0,dict(pad=[14.,0.],left=[[-12,-72],[-1,-80],[19,-86],[27,-81]],lower={0:26.1})) for n in (113,114)],
    (120,0,1,dict(lower={11:46.7,12:42.7,13:40.0})),
    (122,0,1,dict(lower={10:54.9,11:50.2,12:44.8,13:40.9,14:36.2})),
    (123,0,1,dict(pad=[0.,2.4])),
    (124,0,1,dict(pad=[0.,2.4])),
    (129,0,0,dict(pad=[9.,0.],left=[[-10,-37],[-2,-42],[13,-47],[16,-40]],lower={0:16.2})),
    (132,0,1,dict(lower={12:48.4})),
    (140,0,0,dict(upper={6:-34.05,7:-36.8,8:-38.25,9:-39.8,10:-40.3,11:-39.2,
                         12:-37.4,13:-35.5,14:-32.4},keep_fringe=[1,2,3])),
    *[(n,0,1,dict(lower={1:26.5,2:33.5,3:43.5,12:45.1,13:40.6,14:35.9})) for n in (147,149)],
    (161,0,1,dict(pad=[0.,5.])),
    (175,0,1,dict(lower={11:58.,12:52.8})),
    (177,0,1,dict(lower={12:56.4},pad=[0.,3.])),
    (181,0,1,dict(center={3:22.8,4:24.7})),
]

# Existing title eyes are already rotated on their own local canvases.
# These strands are short continuations of the edge strokes on the original.
# The first four coordinates are left root, right root, tip x, and length.
CROWNS={
    (78,0,0):[(106,136,107,34),(170,179,169,17),(289,298,295,18),(316,327,314,23),(349,356,356,15)],
    (130,0,0):[(86,106,109,33),(133,139,140,22),(164,171,173,24),(198,229,232,46),(258,290,296,48)],
    (130,0,1):[(504,528,504,43),(555,571,551,31),(624,636,621,28),(654,674,650,39),(726,744,723,35)],
    (133,0,0):[(83,92,91,19),(119,134,131,23),(143,154,154,19),(163,168,169,16)],
    (133,0,1):[(248,253,251,15),(267,273,273,15),(282,289,287,16),(306,312,309,14),(348,353,349,12)],
    (180,0,0):[(53,75,72,34),(106,119,121,27),(138,144,145,23),(230,234,230,10),(288,299,282,22)],
    (180,0,1):[(480,518,480,48),(539,574,532,46),(616,638,616,34),(642,664,648,34),(700,716,701,27)],
}
ENABLED={0,2,6,9,10,11,12,21,22}
TITLE=U.parent/'stage'/'r03'/'lid.gdshader'
TITLE_SHA='16e0cfdad0e805006df6caa5d356ce45914fcdbd52a1bc0e1073597c76aa479f'
OVERRIDES={
    (78,0,0):dict(right=[[126,352],[151,354],[185,348],[264,331]]),
}


def rules_for(selection,extra,own=OWN,overrides=OVERRIDES,enabled=ENABLED,crowns=CROWNS):
    rows,cards=build()
    active=set(selection)
    assert len(active)==len(selection) and all(1<=v<=len(rows) for v in active)
    all_edits=defaultdict(dict)
    for q in extra:
        n=q['n']
        assert rows[n-1]['id']==q['id'] and rows[n-1]['sha256']==q['sha256']
        if n not in active: continue
        k=(n,q['actor'],q['eye'])
        assert k not in all_edits,k
        data={v:q[v] for v in q if v not in ('n','actor','eye','id','sha256','note')}
        all_edits[k]=data
    for n,i,j,opts in own:
        if n in active:
            target=all_edits[(n,i,j)]
            assert set(opts).isdisjoint(target),(n,i,j,set(opts)&set(target))
            target.update(opts)
    for k,opts in overrides.items():
        if k[0] in active: all_edits[k].update(opts)
    result={}
    for n in sorted(active):
        q=rows[n-1]
        c=cards[q['id']]
        assert n==q['n'] and q['eyes']>0
        card={}
        serial=0
        for i,person in enumerate(c['people']):
            for j,eye in enumerate(person['eyes']):
                k=(n,i,j)
                opts=all_edits.pop(k,{})
                if eye['style'] in enabled:
                    rule={'code':int(opts.pop('code',1))}
                    assert 1<=rule['code']<=5
                    if 'pad' in opts:
                        padding=opts.pop('pad')
                        assert len(padding)==2 and all(0<=v<=16 for v in padding)
                        rule['pad']=padding
                    if k in crowns: rule['roots']=crowns[k]
                    for side in ('left','right'):
                        if side in opts: rule[side]=validate_clip(opts.pop(side),eye)
                    if 'keep_fringe' in opts:
                        spec=opts.pop('keep_fringe')
                        assert len(set(spec))==len(spec) and all(0<=s<len(eye.get('fringe',[])) for s in spec)
                        rule['keep']=spec
                    if 'keep_brow' in opts:
                        path=opts.pop('keep_brow')
                        width=opts.pop('brow_width')
                        assert 0<width<16 and 2<=len(path)<=4 and all(u[0]<v[0] for u,v in zip(path,path[1:]))
                        rule['brow']=[z for xy in (path+[path[-1]]*(4-len(path))) for z in xy]
                        rule['brow_width']=width
                    for key,target in [('upper','top'),('lower','floor'),('center','middle')]:
                        if key not in opts: continue
                        rule[target]={str(ind):val for ind,val in opts.pop(key).items()}
                        for ind,y in rule[target].items():
                            assert 0<=int(ind)<=16 and math.isfinite(y)
                            original=eye['line'][int(ind)]
                            previous=original[{'upper':0,'lower':2,'center':3}[key]]
                            assert abs(previous-y)<max(48.,4*eye['weight']),(k,y,previous)
                            if key=='lower': assert original[1]<y,(k,ind)
                            if key=='center': assert 0<int(ind)<16 and abs(y-previous)<=4.
                    card[str(serial)]=rule
                assert not opts,(k,opts)
                serial+=1
        assert serial==q['eyes'] and q['sha256'] not in result
        if card: result[q['sha256']]=card
    assert not all_edits,all_edits.keys()
    return result


def replacement(text,old,new):
    assert text.count(old)==1,(text.count(old),old)
    return text.replace(old,new)


def surface(data):
    text=base_surface(data)
    def patch(old,new):
        nonlocal text
        text=replacement(text,old,new)
    patch('var edges := _v4s(4*MAX_EYES)','var edges := _v4s(4*MAX_EYES)\n\tvar brows := _v4s(2*MAX_EYES)')
    patch('var brows := _v4s(2*MAX_EYES)','var brows := _v4s(2*MAX_EYES)\n\tvar margins := _v4s(MAX_EYES)')
    patch('var floor_y: Dictionary = adjust.get("floor",{})',"""var pad: Array = adjust.get("pad",[0.,0.])
			margins[k] = Vector4(pad[0],pad[1],0.,0.)
			var floor_y: Dictionary = adjust.get("floor",{})""")
    patch('var floor_y: Dictionary = adjust.get("floor",{})',"""var floor_y: Dictionary = adjust.get("floor",{})
			var top_y: Dictionary = adjust.get("top",{})
			var middle_y: Dictionary = adjust.get("middle",{})
			if adjust.has("roots"):
				fringe = []
				for root_line: Array in adjust.roots:
					fringe.append(root_line+[0.,0.,0.])
			var brow: Array = adjust.get("brow",[])
			if brow.size()==8:
				brows[2*k] = Vector4(brow[0],brow[1],brow[2],brow[3])
				brows[2*k+1] = Vector4(brow[4],brow[5],brow[6],brow[7])""")
    patch('1. if adjust.has("right") else 0.,0.)','1. if adjust.has("right") else 0.,adjust.get("brow_width",0.))')
    patch('Vector4(v[0],v[1],floor_y.get(str(j),v[2]),v[3])',
          'Vector4(top_y.get(str(j),v[0]),v[1],floor_y.get(str(j),v[2]),middle_y.get(str(j),v[3]))')
    patch('_mat.set_shader_parameter(&"cg_hair_edges",edges)',
          '_mat.set_shader_parameter(&"cg_hair_edges",edges)\n\t_mat.set_shader_parameter(&"cg_brow",brows)\n\t_mat.set_shader_parameter(&"cg_margins",margins)')
    return text


def shader(include_title=True):
    text=base_shader()
    end=text.index('vec3 blend_fringe(')
    # Leave the original fallback implementation untouched.
    original=text[end:]
    text=text[:end]
    def patch(old,new):
        nonlocal text
        text=replacement(text,old,new)
    patch('uniform vec4 cg_hair_edges[32];','uniform vec4 cg_hair_edges[32];\nuniform vec4 cg_brow[16];\nuniform vec4 cg_margins[8];')
    patch('return mask;',"""if(rule.w>.0) {
        vec4 ends_a = cg_brow[2*i];
        vec4 ends_b = cg_brow[2*i+1];
        float brow_y = edge_value(pt.x,ends_a,ends_b);
        float taper = smoothstep(ends_a.x-.9,ends_a.x+.4,pt.x)*(1.-smoothstep(ends_b.z-.4,ends_b.z+.9,pt.x));
        mask *= 1.-taper*(1.-smoothstep(rule.w-.52,rule.w+.74,abs(pt.y-brow_y)));
    }
    return mask;""")
    patch('vec3 tone = mix(pigment,cg_strand_inks[5*i+j].rgb,t*.33);',
          'vec3 dye = cg_strand_inks[5*i+j].rgb;\n\t\tvec3 tone = mix(pigment,dye,t*.33*step(.001,dot(dye,dye)));')
    text=text.replace('point.y*.36,','mix((curve.x+curve.z)*.5,point.y,.36),')
    patch('float border = clamp(b.z*.23,1.1,3.8);',
          """float border = clamp(b.z*.23,1.1,3.8);
    vec2 wing_pad = cg_margins[i].xy;""")
    patch('point.x>b.y+border','point.x>b.y+border+wing_pad.y')
    patch('point.x<b.x-border','point.x<b.x-border-wing_pad.x')
    patch('smoothstep(b.x-border,b.x+.3,point.x)','smoothstep(b.x-border-wing_pad.x,b.x+.3-wing_pad.x,point.x)')
    patch('smoothstep(b.y-.3,b.y+border,point.x)','smoothstep(b.y-.3+wing_pad.y,b.y+border+wing_pad.y,point.x)')
    patch('float extra_edge = cg_complexion[i].w<.5 ? (.84*weight+1.6)*(1.-smoothstep(.65,.96,wing)) : 0.;',
          'float extra_edge = (.84*weight+1.6)*(1.-smoothstep(.65,.96,wing));')
    if include_title:
        assert sha(TITLE)==TITLE_SHA
        source=TITLE.read_text('utf8')
        strand=source[source.index('vec3 misaki_strand('):source.index('void fragment()')]
        patch('vec3 finish_eye(',strand+'vec3 finish_eye(')
        patch('skin = skin_at(point,style);',"""if(style==11 || style==12) {
            // Reconstruct the original source-local chart coordinates using
            // the same Jacobian as nearby_ink, including non-square scaling.
            vec2 page_scale = cg_metrics[i].xy * cg_sheet.zw * max(.0001,dot(axis,axis));
            vec2 origin_uv = (cg_chart[i].xy-cg_sheet.xy)/cg_sheet.zw;
            vec2 du = axis/page_scale;
            vec2 dv = vec2(-axis.y,axis.x)/page_scale;
            skin = misaki_lids(plate,origin_uv,du,dv,point,style);
        } else {
            skin = skin_at(point,style);
        }""")
        patch('skin *= vec3(1.)-vec3(.021,.059,.044)*crease;',"""if(style==11 || style==12) {
        crease *= smoothstep(.53,.94,skin.r);
    }
    skin *= vec3(1.)-vec3(.021,.059,.044)*crease;""")
        patch('float base = mix(curve.z,curve.w,smoothstep(.52,.96,shut));',"""float base = mix(curve.z,curve.w,smoothstep(.52,.96,shut));
    if(int(cg_complexion[i].w)==11 || int(cg_complexion[i].w)==12) {
        base=mix(base,min(base,center-.4),smoothstep(.105,1.01,wing)*smoothstep(.49,.72,shut));
    }""")
    return text+original


def collect(selection):
    return [q for q in records(SIDES) if q['n'] in selection]


def materialize(no,selection,write=False):
    folder=U/'revisions'/f'{no:02d}'
    extra=folder/'cuts.jsonl'
    current=records(extra) if extra.exists() else collect(selection)
    compiled=rules_for(selection,current)
    if no==4:
        # R04 predates the three-pixel right canthus extension on NAR10B.
        rows,_=build()
        if 177 in selection: compiled[rows[176]['sha256']]['1'].pop('pad',None)
    files={'cuts.jsonl':dump(current),'surface.gd':surface(compiled).encode('utf8'),
           'paper.gdshader':shader(no>=5).encode('utf8'),'candidate.gd':scope(selection),
           'selection.json':dump([selection])}
    if write: folder.mkdir(exist_ok=True,parents=True)
    for name,data in files.items():
        print(name,checked(folder/name,data) if write else hashlib.sha256(data).hexdigest())
    print('eligible eyes',sum(map(len,compiled.values())),'cards',len(compiled),'sample',len(selection))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--version',type=int,default=4)
    cli.add_argument('--select',type=int,nargs='+')
    args=cli.parse_args()
    scene=U/'revisions'/f'{args.version:02d}'/'selection.json'
    selected=args.select or (read(scene) if scene.exists() else [65,66,67,70,76,77,78,80,81,82,84,90,120,122,130,133,140,147,149])
    materialize(args.version,selected,args.write)

