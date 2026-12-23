"""Selective on-screen follow-up to 09. Uses no new art and never writes a live overlay."""
from __future__ import annotations
from confirm import (U,PREV,pack,read,checked,sha,selected,corrections,rules_for,deepcopy,
    FINAL_EDGES,EXTRA,OWNED,STYLES,surface,compile_probe,replacement,dump)
from eyelashes import PAIRS,runtime_probe
import argparse
import hashlib
import json

BASE=U/'revisions/09'
PINS09={'surface.gd':'982845aedb1449ca898effcad60963de6889bfbf2881e6ae95f3d1c376bfb741',
    'paper.gdshader':'0ca7449e6f3d5f831ac3a31f2fd5dbd0976ffef95f15160d03c7c4fe24214ae8',
    'candidate.gd':'398b85d1c0185e9b9dd58fc45e7f4a243758b4d338e78500283af33d8c2c46c3'}

# Scene, actor and eye indices are mapped once through the signed 242-ID
# roster. All points are in the rotated eye chart, not screen coordinates.
MORE={
    (8,0,1):dict(upper={13:-48.4,14:-46.2,15:-41.,16:-34.},
        right=[[-40,55.7],[-28,55.7],[-8,49.7],[35,32.5]],pad=[1.,2.]),
    (27,0,1):dict(upper={11:-46.,12:-45.7,13:-43.2,14:-35.,15:-17.}),
    **{(n,0,1):dict(lower={1:2.1,2:21.,3:25.5,4:24.5}) for n in (28,29)},
    (77,1,0):dict(pad=[11.8,12.2],left=[[-26,-48],[-11,-55.4],[-5,-52],[3,-41.8]],
        right=[[-29,48],[-17,56],[-8,55],[0,45]]),
    (212,0,0):dict(left=[[-19,-40],[3,-42],[17,-29],[30,-19]]),
    **{(n,0,0):dict(pad=[0.,8.1],right=[[-40,84],[-16,90],[-8,95.5],[9,95.5]]) for n in (59,60)},
    (102,0,0):dict(upper={14:-22.8,15:-23.6,16:-21.5},pad=[0,7.1]),
    (113,0,1):dict(right=[[-9,84],[6,86],[21,70],[51,54]],pad=[0.,5.]),
    (114,0,1):dict(right=[[-8,86.5],[9,88.],[15,82.1],[46,57]],pad=[0.,8.5],upper={16:-9.3}),
    (114,0,0):dict(left=[[-16,-72],[-1,-82],[16,-89],[29,-78]],pad=[16.,0.]),
    (135,1,0):dict(lower={14:43.0,15:42.5,16:32.0}),
    (135,1,1):dict(lower={11:44.5,12:44.0,13:40.5}),
    (136,1,0):dict(right=[[-11,36.4],[1,34.1],[8,32.8],[16,30.9]]),
    (179,0,1):dict(right=[[-6,37.8],[3,42],[7.8,38.2],[15,34.5]]),
    (202,0,0):dict(pad=[0.,2.5]),
    (223,0,0):dict(pad=[3.,0.],lower={4:24,5:26.7,6:27.8,7:27.,8:25.8,9:25.1}),
    (223,0,1):dict(lower={11:25.,12:25.5,13:24.,14:19.7}),
    (237,0,0):dict(pad=[0.,6.5]),
}

# This is a runtime choice only for the keyed eye. Data for other eyes and
# the original material remain identical. 2 and 5 already identify 8 and 157.
OPTION={(70,0,1):6,(80,0,1):7,(81,0,1):7,(154,0,1):8,(65,0,0):9,
    (82,0,1):10,(84,0,1):11,(211,0,1):12,(211,1,1):13,(18,0,0):14,(18,0,1):15}
MASKED={(130,0,0),(180,0,0),(180,0,1),(157,0,0)}

def modify(program):
    head,tail=program.split('vec3 blend_fringe(',1)
    def change(before,after):
        nonlocal head
        head=replacement(head,before,after)
    change('float extent = min(knot.w*.82,1.58*width);',
    '''float extent = min(knot.w*.82,1.58*width);
        if (int(cg_finish[i].x)==9) {
            extent = j==1 ? 18.8 : 14.8;
            if (j==1) { knot.z=20.5; }
        }''')
    # 8, the lit cheek is brighter toward the centre. The previous curve
    # ended at the iris and let a few old lash tips through.
    change('colour = mix(vec3(1.,.799,.607),vec3(.985,.687,.521),smoothstep(-34.,39.,travel));',
    '''float descend = dot(point,vec2(.564642,.825336));
        float side_dim=smoothstep(10.,53.,travel);
        colour=vec3(1.,.776,.610)-vec3(0.,.00168,.00132)*(descend+.19*travel)
              -vec3(.008,.089,.054)*side_dim;''')
    change('float center = mix((curve.x+curve.y)*.5,curve.w,shut);',
    '''int finish_code=int(cg_finish[i].x);
    float start_center=(curve.x+curve.y)*.5;
    float open_depth=curve.y-curve.x;
    // Separate the ink trajectory from the source coverage. The upper
    // envelope has kinks at the brow and the crossing hair, not in the lash.
    if (finish_code==6) {
        float k=point.x;
        float focus=smoothstep(-37.,-17.,k)*(1.-smoothstep(21.,42.,k));
        start_center=mix(start_center,.0047252*k*k+.19693*k-36.528,focus);
    }
    if (finish_code==7) {
        float d=point.x-47.5;
        float focus=smoothstep(-2.,16.,d);
        start_center=mix(start_center,-36.4+.834*d-.0039*d*d,focus);
        open_depth=mix(open_depth,18.5-5.*smoothstep(22.,48.,d),focus);
    }
    float center = mix(start_center,curve.w,shut);''')
    change('float width = mix(curve.y-curve.x,weight*(1.-.35*wing*wing),shut);',
           'float width = mix(open_depth,weight*(1.-.35*wing*wing),shut);')
    change('float cover = max(top,bottom);',
    '''float cover = max(top,bottom);
    if (cg_has_lid && (int(cg_complexion[i].w)==10 || int(cg_complexion[i].w)==6) && cg_margins[i].z<0.) {
        cover=max(cover,smoothstep(.61,.79,wing)*smoothstep(.14,.52,shut));
    }''')
    change('vec2(84.,303.)',
    '''vec2(92.75+.30*clamp(y-center,-19.,24.),295.-15.*smoothstep(7.,14.,center-y))''')
    change('float crease = (1.-smoothstep(.35,1.85,abs(y-center+weight*1.54)))',
    '''if(finish_code==5) {
        float side_light=smoothstep(39.,61.,point.x+.21*y)*smoothstep(12.,53.,y);
        skin=mix(skin,vec3(1.,.965,.882),.81*side_light);
    }
    if (finish_code==14 || finish_code==15) {
        bool first=finish_code==14;
        float inner=first ? point.x : -point.x;
        float soften=smoothstep(first ? -24. : -6.,first ? 51. : 56.,inner);
        skin=mix(skin,vec3(1.,.964,.882),soften*smoothstep(-23.,26.,y));
        float highlight=smoothstep(76.,81.,y)*smoothstep(.951,.99,source.g)*smoothstep(.895,.96,source.b);
        skin=mix(skin,source,highlight);
    }
    float crease = (1.-smoothstep(.35,1.85,abs(y-center+weight*1.54)))''')
    change('if(style==21 || style==22) {',
    '''// A lash covers the edge of the hair in the open artwork. When it
    // moves out of the way, extend only this plate's adjacent hair colour
    // up to the measured cheek line. Neither adjustment paints the high pose.
    if (finish_code==5) {
        float edge_x=-68.25+4.5*(1.-smoothstep(-24.,16.,y))+1.1*smoothstep(26.,54.,y);
        float d=point.x-edge_x;
        float lock_weight=smoothstep(-24.,-11.,y)*(1.-smoothstep(43.,54.,y));
        vec3 local_tone=nearby_ink(plate,vec2(min(point.x,-89.5),y),i);
        vec3 reflected=mix(vec3(.235,.247,.349),vec3(.318,.372,.455),smoothstep(-22.,-7.,y));
        reflected=mix(reflected,vec3(.325,.388,.463),smoothstep(36.,50.,y));
        reflected=mix(reflected,local_tone,.62*(1.-smoothstep(.045,.13,distance(reflected,local_tone))));
        reflected=mix(reflected,vec3(.17,.113,.16),.63*smoothstep(-2.8,-.4,d));
        out_rgb=mix(out_rgb,reflected,lock_weight*(1.-smoothstep(-1.3,.76,d))*strength*cover);
    }
    if (finish_code==8) {
        float edge_x=82.3-2.7*smoothstep(6.,18.,y)-10.3*smoothstep(15.,46.,y);
        float d=edge_x-point.x;
        vec3 neighbour=nearby_ink(plate,vec2(edge_x+16.,y),i);
        vec3 reflected=mix(vec3(.322,.38,.412),vec3(.353,.42,.455),smoothstep(8.,35.,y));
        reflected=mix(reflected,neighbour,.62*(1.-smoothstep(.045,.13,distance(reflected,neighbour))));
        reflected=mix(reflected,vec3(.184,.213,.241),.61*smoothstep(-2.5,-.4,d));
        float lock_weight=smoothstep(2.,10.,y)*(1.-smoothstep(33.,43.,y));
        out_rgb=mix(out_rgb,reflected,lock_weight*(1.-smoothstep(-1.18,.64,d))*strength*cover);
    }
    if (finish_code>=10 && finish_code<=13) {
        // The open silhouette carries dark lash ink several pixels over
        // the hair. Follow the hair line hidden immediately below it.
        float edge_x;
        vec3 reflected;
        if (finish_code==10) {
            edge_x=edge_value(y,vec4(-14.,64.5,4.,67.),vec4(30.,62.,75.,47.));
            reflected=vec3(.217,.254,.395);
        } else if (finish_code==11) {
            edge_x=edge_value(y,vec4(-17.,62.,7.,66.),vec4(37.,60.6,79.,49.));
            reflected=vec3(.217,.254,.395);
        } else if (finish_code==12) {
            edge_x=edge_value(y,vec4(-23.,38.,-6.,50.),vec4(15.,46.9,40.,39.));
            reflected=mix(vec3(.22,.173,.216),vec3(.135,.102,.13),smoothstep(-4.,24.,y));
        } else {
            edge_x=edge_value(y,vec4(-13.,66.8,8.,67.4),vec4(23.,65.1,60.,61.));
            reflected=mix(vec3(.278,.290,.353),vec3(.317,.353,.42),smoothstep(-13.,12.,y));
        }
        float d=edge_x-point.x;
        vec3 neighbour=nearby_ink(plate,vec2(edge_x+17.,y),i);
        reflected=mix(reflected,neighbour,.87*(1.-smoothstep(.084,.205,distance(reflected,neighbour))));
        reflected*=1.-.43*smoothstep(-2.4,-.7,d);
        out_rgb=mix(out_rgb,reflected,(1.-smoothstep(-1.35,.84,d))*strength*cover);
    }
    if (cg_has_lid && style==6) {
        // Here the closed drawing also reveals the cheek edge hidden by
        // the open lash. This uses registered positions, never a moving
        // sample of the donor's fringe or the whole alternative expression.
        bool first=cg_margins[i].z<0.;
        float zone=first ? smoothstep(264.,285.,point.x)*(1.-smoothstep(208.,235.,y)) : smoothstep(731.,750.,point.x);
        vec3 contour_colour=texture(cg_original_lid,(p-cg_sheet.xy)/cg_sheet.zw).rgb;
        out_rgb=mix(out_rgb,contour_colour,zone*strength*cover*faded);
    }
    if(style==21 || style==22) {''')
    return head+'vec3 blend_fringe('+tail

def block(text):
    return text.split('const FINISH := ',1)[1].split('\n}',1)[0]+'\n}'

def generate(no,whole=False,write=False,sample=None):
    assert 10<=no<=99 and all(sha(BASE/name)==sig for name,sig in PINS09.items())
    rows,cards,_=pack()
    baseline=read(BASE/'corrections.json')
    allowed=baseline['eyes']
    active=set(MORE)|set(OPTION)|MASKED
    changed={n for n,i,j in active}
    assert changed<=set(allowed) and len(allowed)==174
    edits=corrections(allowed)
    more=deepcopy({**EXTRA,**FINAL_EDGES})
    for key,fields in MORE.items():
        more.setdefault(key,{}).update(deepcopy(fields))
    cfg=rules_for(allowed,deepcopy(edits),own=OWNED,overrides=more,enabled=STYLES,crowns=selected.STRANDS)
    for (n,i,j),code in OPTION.items():
        q=rows[n-1]
        chart=cards[q['id']]['people']
        serial=sum(len(p['eyes']) for p in chart[:i])+j
        assert 0<=j<len(chart[i]['eyes']) and 6<=code<32
        rule=cfg[q['sha256']][str(serial)]
        assert rule['code']==1
        rule['code']=code
    fixed=(BASE/'surface.gd').read_text('utf8')
    ink=(BASE/'paper.gdshader').read_text('utf8')
    old=json.loads(block(fixed))
    assert set(cfg)==set(old)
    encoded=json.loads(block(surface(cfg)))
    assert {q['n'] for q in rows if old.get(q['sha256'])!=encoded.get(q['sha256'])}<=changed
    overlay=replacement(fixed,block(fixed),block(surface(cfg)))
    updated=modify(ink)
    nos=set(range(1,243)) if whole else (changed if sample is None else set(sample))|{44,45,47}
    linked={a:b for a,b in PAIRS.items() if a in nos}
    nos.update(linked.values())
    numbers=sorted(nos)
    metadata={**baseline,'eyes':sorted(nos&set(allowed)),'paper':214 in nos,'closed_lash_pairs':linked,
        'based_on':PINS09,'target_eyes':sorted(active),'target_cards':sorted(changed)}
    folder=U/'revisions'/f'{no:02d}'
    files={'surface.gd':overlay.encode(),'paper.gdshader':updated.encode(),
        'candidate.gd':runtime_probe(compile_probe(numbers),linked,rows),
        'selection.json':dump([numbers]),'corrections.json':dump([metadata])}
    if write: folder.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():
        print(name,checked(folder/name,data) if write else hashlib.sha256(data).hexdigest())
    print('target',len(changed),'actors',len({(n,i) for n,i,j in active}),'eyes',len(active),'sample',len(numbers),numbers)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--version',type=int,required=True)
    cli.add_argument('--whole',action='store_true')
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    generate(args.version,args.whole,args.write)

