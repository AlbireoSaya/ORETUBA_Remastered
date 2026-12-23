"""Freeze a supervised full-card confirmation using only verified eligible identities."""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib
import json
import revision as selected
from agenda import U,H,read,records,dump,sha
from evidence import pack,checked
from finish import rules_for,surface,replacement
from recheck import PREV,sight
from recapture import compile_probe
from roll import activate

EDITS={'tune02.jsonl':'c598440c14c4688faa0c8725d6c533135dadf2a2d6f7a79044722a0226e0d8fa'}
OWNED=[
    *selected.OWNED,
    (89,0,0,dict(lower={13:233.4,14:224.4})),
    (91,0,0,dict(lower={14:191,15:181.6})),
    (211,1,1,dict(pad=[0.,9.])),
    (214,0,0,dict(pad=[1.65,0.],upper={0:-12.1,1:-12.9,2:-13.5})),
    (214,0,1,dict(pad=[0.,2.1],upper={14:-12.45,15:-12.63,16:-12.75})),
]
EXTRA={
    **selected.FINE,
    **{(n,1,0):dict(pad=[5.2,5.5],left=[[-13,-37],[-4,-41.5],[3,-41.5],[13,-36]]) for n in (100,101)},
    (157,0,0):dict(code=5,lower={2:44.0,3:46.5,4:48.,5:47.},left=[[-24,-63.7],[24,-86.6],[48,-70],[104,-56.5]]),
    (237,0,1):dict(right=[[-18,87],[11,104],[25,109],[50,86]]),
}
STYLES=selected.TITLES|{1,3,4,7}
FINAL_EDGES={
    # Native R08 ear/temple intersections. The location of each corner is
    # specific to the closed eye chart on this individual approved artwork.
    (130,0,0):dict(left=[[228,106],[260,91],[276,87.9],[314,102.7]]),
    (130,0,1):dict(right=[[259,763.3],[278,761.8],[312,752.8],[347,742.9]]),
    (180,0,0):dict(left=[[238,39.6],[267,46.6],[302,58.8],[333,70.9]]),
    (180,0,1):dict(right=[[245,753],[265,750.8],[277,755.7],[300,756]]),
    (236,0,0):dict(lower={0:24.7,1:34.9},pad=[1.6,0.],
                    left=[[-37,-81],[-14,-80],[9,-90],[18,-96.1]]),
    (132,0,0):dict(lower={0:23.6,1:33.3},pad=[1.4,0.],
                    left=[[-33,-74],[-4,-76],[10,-82],[18,-89.2]]),
    (132,0,1):dict(lower={11:72.2,12:48.4}),
}


def corrections(ids):
    def k(r): return r['n'],r['actor'],r['eye']
    cuts={k(q):q for q in selected.read_edges(ids)}
    for file,digest in EDITS.items():
        path=selected.HELD/file
        assert sha(path)==digest
        rows=records(path)
        assert len({k(q) for q in rows})==len(rows)
        for q in rows:
            if q['n'] in ids: cuts[k(q)]=q
    return [cuts[key] for key in sorted(cuts)]


def close_skin():
    # Preserve the hand-matched colour and strands on the four title
    # reference drawings. The revised outer transition joins lid and cheek.
    head,tail=selected.hair_shader().split('vec3 blend_fringe(',1)
    head=replacement(head,'return colour;',"""if(int(cg_finish[i].x)==5) {
        float light = smoothstep(-72.,27.,point.y);
        vec3 cheek = mix(vec3(.997,.938,.858),vec3(1.,.953,.876),light);
        colour=mix(cheek,vec3(.987,.899,.823),smoothstep(-20.,46.,point.x+.16*point.y));
    }
    return colour;""")
    head=replacement(head,'float crease =',"""if(style==1 || style==7) {
        float tint_match = smoothstep(.83,.95,source.r)*smoothstep(.084,.183,source.r-source.b);
        tint_match *= 1.-smoothstep(.085,.23,distance(source,skin));
        float inside = (point.y-curve.x)/max(1.,curve.z-curve.x);
        float chamfer = smoothstep(.67,.99,inside)+.49*smoothstep(.76,.99,wing);
        skin=mix(skin,source,clamp(tint_match*chamfer,0.,1.));
    }
    float crease =""")
    return head+'vec3 blend_fringe('+tail


def assemble(no,save=False,numbers=None):
    rows,_,_=pack()
    notes=sight(rows)
    whole=numbers is None
    active=list(range(1,243)) if whole else sorted(numbers)
    assert len(set(active))==len(active) and all(1<=n<=242 for n in active)
    eyes=sorted(n for n in active if notes[n]['verdict'] in ('watch','issue') and rows[n-1]['eyes'])
    if whole: assert len(eyes)==174
    edits=corrections(eyes)
    extra={**EXTRA,**FINAL_EDGES} if no>=9 else EXTRA
    cfg=rules_for(eyes,deepcopy(edits),own=OWNED,overrides=extra,enabled=STYLES,crowns=selected.STRANDS)
    assert len(cfg)==len(eyes)
    overlay=surface(cfg)
    ink=close_skin()
    body=214 in active
    if body: overlay,ink=activate(overlay,ink)
    from eyelashes import bind,runtime_probe,PAIRS
    linked={a:b for a,b in PAIRS.items() if a in eyes}
    assert set(linked.values()).issubset(active)
    overlay,ink=bind(overlay,ink,linked,rows)
    if no>=8:
        # Godot's compatibility backend forbids passing a canvas built-in
        # and a uniform sampler through the same function argument. Compute
        # the exact same donor-chart UV with a dedicated sampler instead.
        ink=replacement(ink,'vec3 authored=nearby_ink(cg_original_lid,vec2(point.x,curve.w+vertical),i);',
            """vec2 lid_page=(axis*point.x+vec2(-axis.y,axis.x)*(curve.w+vertical))/max(.0001,dot(axis,axis));
        vec2 lash_uv=(cg_chart[i].xy+lid_page/cg_metrics[i].xy-cg_sheet.xy)/cg_sheet.zw;
        vec3 authored=texture(cg_original_lid,lash_uv).rgb;""")
    folder=U/'revisions'/f'{no:02d}'
    metadata={'eyes':eyes,'paper':body,'fringe_inputs':{**selected.INPUTS,**EDITS},'sight':PREV}
    metadata['closed_lash_pairs']=linked
    files={'cuts.jsonl':dump(edits),'surface.gd':overlay.encode('utf8'),'paper.gdshader':ink.encode('utf8'),
           'candidate.gd':runtime_probe(compile_probe(active),linked,rows),'selection.json':dump([active]),'corrections.json':dump([metadata])}
    if save: folder.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():
        print(name,checked(folder/name,data) if save else hashlib.sha256(data).hexdigest())
    print('main',len(active),'eye samples',len(cfg),'actors',sum(len(rows[n-1]['windows']) for n in eyes),
          'eyes',sum(map(len,cfg.values())),'paper',body)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--version',type=int,default=9)
    args=cli.parse_args()
    from eyelashes import PILOT
    assemble(args.version,args.write,PILOT if args.version in (7,8) else None)

