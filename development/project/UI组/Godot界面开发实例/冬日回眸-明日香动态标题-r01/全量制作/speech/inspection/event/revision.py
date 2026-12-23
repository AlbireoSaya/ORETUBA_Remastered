"""Deterministic isolated candidate. Source material is already in the approved demo.
The input is the signed 242-row main list, never the historical raw CG inventory.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib
import json
from agenda import U,MASTER,H,read,records,dump,sha,build
from evidence import checked
from finish import OWN,CROWNS,ENABLED,OVERRIDES,rules_for,shader,surface,replacement,SIDES,WATCH
from recapture import compile_probe
from roll import activate

PILOT=[1,44,45,47,88,100,101,107,157,160,165,185,187,196,197,203,218,219,221,222,233,237]
HELD=U.parent/'fringe'
INPUTS={'cuts.jsonl':'184dd7f027c78158309ee56df1c94efadce37f4ddff26a7f0c5d56057302de0f',
        'tune01.jsonl':'98ce061a330ed649a4dd48a7c06c4e2f95335b982957ba6939c77d3a43696571'}
# Shape control in the old, rotated eye chart. 88/100/101/107 hand off
# the measured vertical envelope to tune01; the horizontal margins stay here.
MARGINS={(88,0,0):[0.,6.],(100,1,0):[0.,5.5],(101,0,0):[0.,11.],(107,0,0):[8.,0.]}
OWNED=[(n,i,j,opts) for n,i,j,opts in OWN if (n,i,j) not in MARGINS]
OWNED+=[(n,i,j,dict(pad=pair)) for (n,i,j),pair in MARGINS.items()]
OWNED+=[
    (187,0,0,dict(pad=[3.4,0],left=[[-6,-29],[0,-32],[13,-31.3],[18,-27]])),
    (196,0,1,dict(pad=[9,0][::-1])),
    (197,0,1,dict(pad=[0.,9.8])),
    *[(n,2,1,dict(upper={12:-26,13:-23.8,14:-20.1,15:-14.9,16:-8.4},
                  keep_fringe=[0,1,2])) for n in (203,204)],
    (218,1,0,dict(lower={7:15.9,8:18.1,9:18.7,10:18.9,11:18.3,12:16.3})),
    (219,0,0,dict(lower={6:22,7:24,8:25.5,9:26.1,10:26.1,11:26.2,12:24,13:23.4})),
    (222,0,0,dict(lower={6:14,7:18.6,8:20.1,9:21.7,10:21.6,11:20.6,12:20.2,13:18.1,14:13.0})),
    (221,0,1,dict(code=4)),
    (233,0,1,dict(code=3)),
]
FINE={
    **OVERRIDES,
    (44,0,1):dict(right=[[-25,59],[-7,54],[12,47],[65,35.3]]),
    (233,0,1):dict(right=[[-20,49],[-4,45],[14,39],[54,31.8]]),
    (185,0,1):dict(right=[[152,583],[200,576],[246,568],[263,559]]),
}
STRANDS={
    **CROWNS,
    (185,0,0):[(84,89,91,21),(109,120,125,28),(201,204,198,14),(213,229,217,27),(249,259,244,26)],
    (185,0,1):[(414,424,404,28),(463,479,457,39),(487,495,475,33),(507,526,487,46),(542,549,524,41)],
}
TITLES=ENABLED|{5}


def read_edges(selection):
    values={}
    for name,expected in INPUTS.items():
        assert sha(HELD/name)==expected,name
        file_rows=records(HELD/name)
        assert len(file_rows)==len(set((r['n'],r['actor'],r['eye']) for r in file_rows))
        for r in file_rows:
            if r['n'] in selection: values[(r['n'],r['actor'],r['eye'])]=r
    return [values[k] for k in sorted(values)]


def hair_shader():
    text=shader()
    head,tail=text.split('vec3 blend_fringe(',1)
    # Style 5 in the original title has fixed ink wedges. The original CG
    # paints its bangs at a different angle. Sample the edge on the CG itself.
    head=replacement(head,'style==4 || style==5 || style==7','style==4 || style==7')
    head=replacement(head,'skin = cheek_surface(plate,skin,point,curve,weight,i);',
        """if (style==5) {
            skin=mix(vec3(1.,.812,.746),vec3(1.,.948,.825),smoothstep(413.,575.,point.x));
        } else {
            skin = cheek_surface(plate,skin,point,curve,weight,i);
        }""")
    # The pair of reverse-lit shoulders in YY_10A cast a warm shadow over the
    # eye. Sampled skin on the opposite side is bright yellow.
    head=replacement(head,'return colour;',"""if(int(cg_finish[i].x)==4) {
        float side=smoothstep(-3.,38.,point.x+.46*point.y);
        vec3 tint=mix(vec3(.879,.65,.63),vec3(.941,.773,.72),smoothstep(-14.,21.,point.y));
        colour=mix(tint,vec3(1.,.946,.833),side);
    }
    return colour;""")
    return head+'vec3 blend_fringe('+tail


def write_set(version,numbers,selection,body,write):
    numbers=sorted(numbers)
    selected=sorted(selection)
    rows,cards=build()
    assert len(numbers)==len(set(numbers)) and len(selected)==len(set(selected))
    assert set(selected).issubset(numbers) and all(rows[n-1]['eyes'] for n in selected)
    folder=U/'revisions'/f'{version:02d}'
    cuts=read_edges(selected)
    cfg=rules_for(selected,deepcopy(cuts),own=OWNED,overrides=FINE,enabled=TITLES,crowns=STRANDS)
    assert len(cfg)==len(selected),(len(cfg),len(selected))
    run,ink=surface(cfg),hair_shader()
    if body: run,ink=activate(run,ink)
    files={'cuts.jsonl':dump(cuts),'surface.gd':run.encode('utf8'),'paper.gdshader':ink.encode('utf8'),
           'candidate.gd':compile_probe(numbers),'selection.json':dump([numbers]),
           'corrections.json':dump([{'eyes':selected,'paper':body,'fringe_inputs':INPUTS}])}
    if write: folder.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():
        print(name,checked(folder/name,data) if write else hashlib.sha256(data).hexdigest())
    print('main',len(numbers),'eye samples',len(cfg),'eyes',sum(map(len,cfg.values())),'paper',body)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--version',type=int,default=6)
    args=cli.parse_args()
    folder=U/'revisions'/f'{args.version:02d}'
    if (folder/'corrections.json').exists():
        state=read(folder/'corrections.json')
        write_set(args.version,read(folder/'selection.json'),state['eyes'],state['paper'],args.write)
    elif args.version==6:
        write_set(6,PILOT,[n for n in PILOT if n not in (45,)],False,args.write)
    else: raise ValueError('Provide the signed list for a new revision')

