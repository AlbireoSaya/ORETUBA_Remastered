"""Numeric bounds for the final eye curves, mesh perimeter and native OTV framing."""
from collections import Counter
import math
import json
import sys
import re
import numpy as np
from PIL import Image
from measure import OUT,D,checked,encode,sha,inventory,require,write_new,raster
from build import PROJECTION,CONTEXT
from context import HD,SD

STAGE='9ec28b423de4a6a6610edd1e496bac00aec521d40583573724f55b91d374c57b'

def controls(row,card,changes):
    x0,y0,w,h=row['rect']
    j=0
    for a in card['people']:
        for e in a.get('eyes',[]):
            opts=changes.get(card['sha256'],{}).get(str(j),{})
            x,y=e['origin']
            mx,my=e.get('metric',[1.,1.])
            ca,si=math.cos(e['angle'])*e['factor'],math.sin(e['angle'])*e['factor']
            def pt(ox,oy):
                return (x+(ca*ox-si*oy)/mx-x0)/w,(y+(si*ox+ca*oy)/my-y0)/h
            xs=e.get("knots",[]) or [e['lo']+(e["hi"]-e["lo"])*n/16 for n in range(17)]
            ys=[[opts.get(tag,{}).get(str(idx),val) for tag,val in zip(('top','inside','floor','middle'),line)]
                for idx,line in enumerate(e['line'])]
            require(len(xs)==len(ys)==17 and all(b>a for a,b in zip(xs,xs[1:])),'nonmonotone contour')
            ctrl=[pt(ox,oy) for ox,xx in zip(xs,ys)for oy in xx]
            sides=[pt(ox,oy) for ox,xx in [(xs[0],ys[0]),(xs[-1],ys[-1])]for oy in xx]
            weight=e['weight']
            pad=[pt(ox,oy) for ox in [min(xs)-weight,max(xs)+weight]
                 for oy in [min(map(min,ys))-weight,max(map(max,ys))+weight]]
            yield j,ctrl,sides,pad
            j+=1

def margin(points):
    return min(min(u,v,1-u,1-v)for u,v in points)

def valid(points):
    return bool(points) and all(math.isfinite(u) and math.isfinite(v) and 0<=u<=1 and 0<=v<=1 for u,v in points)

def check(curves):
    return all(len(ctrl)==68 and valid(ctrl) and valid(sides) and valid(pad) for _,ctrl,sides,pad in curves)

def frame(item,projection):
    u,v,rx,ry=item['uv']
    dx=min(u-rx,1-u-rx)
    dy=min(v-ry,1-v-ry)
    if min(dx,dy)>=0:
        return 'complete'
    if projection=='center75' and min(.125+.75*dx,dy)>=0:
        return 'new_crop'
    return 'source_crop'

def patch(pic,u,v):
    half_x,half_y=.008,.010
    box=(max(0.,u-half_x)*pic.width,max(0.,v-half_y)*pic.height,
         min(1.,u+half_x)*pic.width,min(1.,v+half_y)*pic.height)
    return np.asarray(pic.resize((9,9),Image.Resampling.BILINEAR,box=box),dtype=np.float32)

def strips(pic):
    canvas=np.asarray(pic.resize((400,300),Image.Resampling.BOX),dtype=np.int16)
    return np.concatenate([canvas[:2].reshape(-1,3),canvas[-2:].reshape(-1,3),
                           canvas[2:-2,:2].reshape(-1,3),canvas[2:-2,-2:].reshape(-1,3)])

def clip(E,reason):
    test=list(E)
    j,ctrl,end,pad=test[0]
    vals=list(ctrl)
    vals[-1]=reason
    test[0]=(j,vals,end,pad)
    return check(test)

def mesh(width=161,height=121):
    points={(i,j)for i in range(width) for j in range(height)if i in {0,width-1}or j in {0,height-1}}
    normal=[]
    for i,j in points:
        u,v=i/(width-1),j/(height-1)
        for uv,length,extent in ((u,600.,63.),(v,600.,65.)):
            if uv in (0.,1.):
                t=min(1.,max(0.,min(uv,1.-uv)*length/extent))
                normal.append(t*t*(3.-2.*t))
    require(len(points)==560 and len(normal)==564 and max(normal)==0.,'edge gain')
    return {'unique':len(points),'corner_duplicate_normals':len(normal),'normal_gain':max(normal)}

def stage(story,views):
    full=json.loads(checked(D/'stage-program.candidate.json',STAGE))
    requests={v['request']['use_id']:v for v in story if v['source']=='OTV'}
    result=[]
    for scene in full['scenes']:
        for step in scene['rows']:
            for b in step['bindings']:
                if b.get('use_id')not in requests:
                    continue
                r=requests[b['use_id']]
                req=r['request']
                require(req['scene']==scene['scene'] and req['site']==f"{step['task']}:L{step['site']['line']}"
                        and req['asset_key']==b['asset_key'] and req['role']==b['role'],'OTV dispatch')
                fields=step['fields_first_occurrence']
                tw,th=b['geometry']['native_size']
                scale=fields.get('Scale',1.)
                x,y=fields['Position'][:2]
                x=x*.75
                y=y*.75+2.
                def visible(uv):
                    u,v=uv[:2]
                    return 0<=x+(u-.5)*tw*scale<=960 and 0<=y+(v-.5)*th*scale<=544
                p=views[r['pair']]
                result.append({'id':r['id'],'use':req['use_id'],'kind':step['kind'],'center':[x,y],'scale':scale,
                               'poses':[visible(v['uv'])for v in p['poses']],
                               'eyes':[visible(v['uv'])for v in p['eyes']],
                               'contours':[sum(visible(pt)for pt in line) for line in p['contours']]})
    require(len(result)==len(requests)==38,'OTV grouping')
    return result

def run(label):
    root=OUT/label
    contract=json.loads((root/'manifest.json').read_bytes())
    f='motion/events/surface.gd'
    shader='motion/events/paper.gdshader'
    surface=checked(root/'project'/f,contract['files'][f]).decode()
    paper=checked(root/'project'/shader,contract['files'][shader]).decode()
    require(all(x in paper for x in ['min(UV,1.-UV)*cg_sheet.zw','smoothstep(vec2(0.),vec2(63.,65.),edge)',
                'VERTEX += motion / cg_sheet.zw;', 'vec2 p = cg_sheet.xy + UV*cg_sheet.zw;']),'mesh contract')
    require('texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED'in surface,'address mode')
    finish=json.loads(surface.split('const FINISH := ',1)[1].split('const COLS :=',1)[0].strip())
    photos=json.loads(checked(OUT/'projection01.json',PROJECTION))['pairs']
    special=json.loads(checked(OUT/'cockpit01.json',CONTEXT))
    cards,pairs,gallery,story,_=inventory()
    broad={k:Counter()for k in ('eyes','poses')}
    samples={}
    checks=0
    geometry={}
    max_error=0.
    minimum=1.
    pad_min=1.
    for (hd,draw),(rid,one,two,size) in sorted(pairs.items()):
        pair=hd+'/'+draw
        row=photos[pair]
        poses=row['poses']
        kind=row['project']
        for name,count in broad.items():
            count.update(frame(w,kind)for w in row[name])
        require(all(valid([w['uv'][:2]]) for w in poses),'pose center outside')
        curves=list(controls(row,cards[rid],finish))
        require(check(curves) and len(curves)==len(row['eyes']),rid)
        geometry[pair]=dict(row,contours=[c for _,c,_,_ in curves])
        if curves:
            for bad in ((-1e-4,.5),(1.001,.5),(.5,-.1),(.5,1.01),(.4,float('nan'))):
                require(not clip(curves,bad),'invalid end accepted')
                checks+=1
        src,start=raster(one,hd,cards[rid]['size'])
        dst,end=raster(two,draw,size)
        require(start and end,'alpha')
        if kind=='center75':
            src=src.crop((240,0,1680,1080))
        borders=np.abs(strips(src)-strips(dst))
        ends=[]
        for n,ctrl,points,pad in curves:
            values=[]
            for x,y in points:
                values.append(round(float(np.mean(np.abs(patch(src,x,y)-patch(dst,x,y)))),3))
            max_error=max(max_error,max(values))
            minimum=min(minimum,margin(ctrl))
            pad_min=min(pad_min,margin(pad))
            ends.append({'eye':n,'screening':frame(row['eyes'][n],kind),'control_margin':round(margin(ctrl),7),
                         'expanded_margin':round(margin(pad),7),'endpoint_patch_mae':values})
        samples[pair]={'id':rid,'projection':kind,'ends':ends,'outer_strip_mae':round(float(borders.mean()),4)}
    otv=stage(story,geometry)
    extra=special['proof'][HD]['projected']
    require(check(list(controls(extra,cards[extra['id']],finish))),'cockpit')
    doc={'schema':'wingless-event-edge/1','manifest':sha(encode(contract)),'preliminary':broad,'eye_pairs':len(samples),
         'negative_rejections':checks,'control_margin':minimum,'pad_margin':pad_min,'mesh':mesh(),'otv':otv,
         'supplement':{'accepted':HD,'declined':SD,'eyes':len(extra['eyes']),'poses':len(extra['poses'])},
         'endpoint_patch_max':max_error,'samples':samples}
    write_new(root/'edges.json',encode(doc))
    print(broad,minimum,pad_min,checks,max_error,sha(encode(doc)))
    print('OTV exposed',sum(sum(v['contours'])for v in otv),'of',sum(68*len(v['contours'])for v in otv))
if __name__=='__main__':
    require(len(sys.argv)==2 and re.fullmatch('[a-z][a-z0-9_-]*',sys.argv[1]),'candidate label')
    run(sys.argv[1])
