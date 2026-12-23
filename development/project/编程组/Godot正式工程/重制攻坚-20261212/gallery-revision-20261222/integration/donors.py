"""Use only the eye regions of the three same-pose, already-admitted closed drawings."""
import ast
import math
from copy import deepcopy
from functools import lru_cache
import numpy as np
from PIL import Image
import source as b

DRAW = b.D/'polish-20261221/cg/build-r03.py'
DRAW_SHA = '71d147144a2aa7d26c3b21614bc9bb88a56fd3513acc4387027b3388424fd1af'
PAIRS = {616:617,769:770,771:770,772:770,912:913,914:913,915:913}
assert set(PAIRS)|set(PAIRS.values()) <= b.missing

@lru_cache(maxsize=20)
def gallery(slot):
    im = b.mapping[slot]['row']['image']
    path = b.DATA/im['file']
    assert b.sha(path.read_bytes()) == im['sha256']
    with Image.open(path) as src:
        assert list(src.size) == im['size']
        return src.convert('RGB')

def old_brush():
    # Import just the previous transparent crop/curve compiler. The older
    # command-line driver executes its own build at top level.
    raw = DRAW.read_bytes()
    assert b.sha(raw)==DRAW_SHA
    tree=ast.parse(raw)
    names={'clean','digest','protected_eye','source_lids'}
    tree.body=[f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name in names-{'digest'}]
    assert {f.name for f in tree.body}==names-{'digest'}
    env=dict(math=math,np=np,digest=b.sha,catalog=set(PAIRS.values()),gallery=gallery)
    exec(compile(tree,str(DRAW),'exec'),env)
    return env['source_lids']

# Lash axes and protected outlines, in original 800 x 600 donor pixel coordinates.
# Exclude the eyebrows, mouth, face outline, snow, bow and hair highlights.
def path(*values):
    assert len(values)%2==0
    return list(map(list,zip(values[::2],values[1::2])))

def region(lash,poly):
    return dict(lash=lash,polygon=poly)

PROFILES={
 617:[
  region(path(125,200, 127,194, 129,188, 133,181, 137,177, 141,174, 146,172.5, 151,173),
         path(113,178, 125,164, 139,160, 150,166, 158,178, 151,190, 139,202, 123,206, 116,198)),
  region(path(173,147, 175,141, 179,136, 184,131, 191,127, 197,124.7, 202,124.7, 206,126),
         path(159,132, 170,117, 188,112, 200,112, 208,118, 210,130, 202,140, 186,154, 171,152))],
 770:[
  region(path(495,155, 498,152, 503,149.6, 508,149.1, 514,149.8, 520,152, 525,155.6, 530,161),
         path(489,141, 496,132, 512,130, 527,133, 535,147, 533,163, 525,169, 504,168, 494,160)),
  region(path(565,170, 569,166.8, 575,165.2, 581,165.3, 586,166.4, 593,170.1, 598,174.6, 602,178.5),
         path(561,159, 569,149, 580,148, 598,151, 609,162, 606,181, 595,186, 568,181, 562,173))],
 913:[
  region(path(568,171, 574,168.4, 580,167.7, 586,168.4, 592,170.1, 597,173.2, 602,176.6),
         path(564,146, 573,138, 589,137, 604,141, 610,156, 606,174, 600,187, 576,182, 566,173)),
  region(path(640,187, 646,185.8, 652,185.8, 658,187.6, 664,190.1, 670,193.7, 676,199.1, 681,204),
         path(638,176, 647,159, 662,158, 678,164, 694,178, 690,196, 678,211, 662,214, 642,205))]
}
# Blend only where the native brow exists on the same side of BOTH expressions.
# The blushing and worried poses have lower brow ink.
def protect(slot,profiles):
    p=deepcopy(profiles)
    if slot==772:
        p[0]['polygon'][1:4]=path(496,138, 513,138, 526,141)
        p[1]['polygon'][1:4]=path(569,156, 580,155, 598,158)
    if slot==914:
        p[0]['polygon'][:5]=path(565,149, 576,149, 592,150, 603,153, 610,161)
        p[1]['polygon'][:5]=path(638,176, 648,168, 663,172, 678,178, 691,188)
    if slot==915:
        p[0]['polygon'][:5]=path(565,147, 576,143, 586,141, 601,140, 610,154)
    return p

def contour(eye,rect):
    # Map the legacy, sometimes anamorphic, reference coordinates onto the
    # actual gallery raster. Keep the original eye spacing and scale.
    sx,sy=800/rect[2],600/rect[3]
    m,n=eye.get('metric',(1,1))
    ca=math.cos(eye['angle'])*eye['factor']
    sa=math.sin(eye['angle'])*eye['factor']
    ox,oy=eye['origin']
    knots=eye.get('knots',np.linspace(eye['lo'],eye['hi'],17))
    def pos(x,y):
        return [(ox+(ca*x-sa*y)/m-rect[0])*sx,(oy+(sa*x+ca*y)/n-rect[1])*sy]
    return dict(top=[pos(x,v[0]) for x,v in zip(knots,eye['line'])],
                bottom=[pos(x,v[2]) for x,v in zip(knots,eye['line'])])

def apply(cards,links,out):
    brush=old_brush()
    key=b.PREFIX+'lids.bin'
    payload=bytearray(out[key])
    for s,target in PAIRS.items():
        g=links['gallery'][b.picture[s]]
        c=cards[g['id']]
        assert g['mode']=='motion' and b.eyes(c)==2 and len(c['people'])==1
        assert gallery(s).size==gallery(target).size==(800,600)
        assert links['gallery'][b.picture[target]]['mode']=='breath'
        assert b.eyes(cards[links['gallery'][b.picture[target]]['id']])==0
        eyes=c['people'][0]['eyes']
        rect=g['rect']
        raw=[contour(e,rect) for e in eyes]
        if s==915:
            raw[0]['top']=path(573,154, 578,148, 583,145, 590,144, 596,144, 601,147, 606,153)
        c.update(finish={'0':{},'1':{}},iris_slot=s)
        for i,e in enumerate(eyes):
            # Source-line width, in donor pixels. No inherited cool shadows
            # are needed since the closed sample is the actual matching ink.
            e.update(metric=[1.,1.],factor=1,style=0,weight={617:5.75,770:5.15,913:5.6}[target],
                     shade=[0,0,0],fringe=[])
        specs={s:dict(closed=target,eyes=protect(s,PROFILES[target]))}
        record=dict(id=s,people=[dict(eyes=raw)])
        profile=c|{'size':[800,600]}
        brush(profile,record,specs,payload)
        c['paired']=profile['paired']|dict(raster=[800,600])
        for e in eyes:
            x,y=e['origin']
            e['origin']=[rect[0]+x*rect[2]/800,rect[1]+y*rect[3]/600]
            e['metric']=[800/rect[2],600/rect[3]]
        assert all(e['lo']<e['hi'] and len(e['knots'])==17 for e in eyes)
    out[key]=bytes(payload)
    assert out[key].startswith(b.F[key])
    assert b.verify_atlas(out[key],{k:{'iris_patch':c['paired']} for k,c in cards.items() if 'paired'in c})==24
    surface=b.PREFIX+'surface.gd'
    line=b'\t_mat.set_shader_parameter(&"cg_raster",Vector2(card["size"][0],card["size"][1]))'
    repl=b'\tvar raster: Array = proof.get("raster",card["size"])\n\t_mat.set_shader_parameter(&"cg_raster",Vector2(raster[0],raster[1]))'
    assert out[surface].count(line)==1
    out[surface]=out[surface].replace(line,repl)
