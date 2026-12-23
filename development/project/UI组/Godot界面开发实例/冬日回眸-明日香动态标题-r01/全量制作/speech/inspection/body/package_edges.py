"""Read-only boundary and contact checks on the approved actor assets only."""
from __future__ import annotations

from collections import Counter
import io
import json
import sys
from PIL import Image
import numpy as np
from measure import Mesh, PHASES, ROOT, S, json_value, lines, read, roster, sha, scalar, frame_span, length


def run1(alpha):
    hit=np.flatnonzero(np.diff(np.r_[0,(alpha>=128).astype('i1'),0]))
    if not len(hit):return [0,0,0]
    runs=hit.reshape(-1,2)
    n=(runs[:,1]-runs[:,0]).argmax()
    a,b=runs[n]
    return [int(a),int(b),int(b-a)]


def from_package():
    rows,profiles,saved=roster()
    table=S/'project/motion/asset_map.json'
    assert saved['project/motion/asset_map.json']==sha(table)
    atlas=read(table)
    target=S/'Windows/AsukaMotion.assets'
    assert target.stat().st_size==atlas['bytes'] and atlas['format']=='AWINGS01'
    source={}
    for k,r in rows.items():
        for i,p in enumerate(r.get('parts',[r])):
            if i:
                # Every actual replacement is strictly interior, so none of
                # the four original edge strips changes during composition.
                assert all(0<x<x+w<limit for x,w,limit in zip(p['offset'],p['size'],r['size']))
            info=atlas['items'][p['file']]
            assert p['id']in info[5] and p['eligible'] and p['size']==info[2:4]
            assert p['file']=='res://motion/assets/'+p['sha256']+'.blob'
            source[p['sha256']]=info
    snippets={}
    statistics=Counter()
    lr={}
    with target.open('rb') as stream:
        assert stream.read(8)==b'AWINGS01' and stream.read(32).hex()==atlas['identity']
        for h,rec in sorted(source.items(),key=lambda pair:pair[1][0]):
            if rec[4]:
                key='project/'+rec[4].removeprefix('res://')
                assert saved[key]==h
                block=(S/key).read_bytes()
            else:
                stream.seek(rec[0])
                block=stream.read(rec[1])
            assert sha(block)==h and len(block)==rec[1]
            with Image.open(io.BytesIO(block)) as im:
                assert im.format=='PNG' and list(im.size)==rec[2:4]
                statistics[im.mode]+=1
                if 'A' in im.getbands():
                    channel=np.asarray(im.getchannel('A'))
                elif im.mode=='RGB' and 'transparency' not in im.info:
                    channel=np.full(im.size[::-1],255,dtype='u1')
                else: raise ValueError((rec[5],im.mode))
                snippets[h]=[run1(row) for row in (channel[0],channel[:,0],channel[:,-1],channel[-1])]
                if h==rows['portrait:lr201e']['sha256']:
                    for xy in [(1879,1279),(2162,1320),(2170,1336),(2206,1250),(2191,1285)]:
                        lr[str(xy)]=im.getpixel(xy)
    cases={}
    for k,r in rows.items():
        b=profiles[k]['body']
        size=np.array(b['size'])
        scale=b['scale']
        x,y=np.array([720,1081])-np.array(b['pivot'])*scale
        anchor=[y,x,x+size[0]*scale,y+size[1]*scale]
        offset=[x,y,y,x]
        limit=[1080,1440,1440,1080]
        runs=snippets[r.get('parts',[r])[0]['sha256']]
        visible={}
        for edge,(a,c,n) in enumerate(runs):
            start=max(offset[edge]+a*scale,0)
            finish=min(offset[edge]+c*scale,1080 if edge in (1,2) else 1440)
            if n and 0<anchor[edge]<limit[edge] and finish-start>=8:
                visible[('top','left','right','bottom')[edge]]=[scalar(start),scalar(finish),scalar(anchor[edge])]
        cases[k]={'runs':runs,'frame':visible}
    return {'map':sha(table),'archive_id':atlas['identity'],'unique':len(source),'modes':statistics,
            'lr':lr,'rows':cases}


def fingers(label):
    # The visible tip of the rightmost finger is well outside the nominal
    # hand ellipse. Inspect actual material shifts, not the jacket centre.
    table=ROOT/label
    target='portrait:lr201e'
    row,profiles,saved=roster()
    frames=[x['body'] for x in lines(table/'landmarks.jsonl') if x['id']==target]
    assert len(frames)==len(PHASES) and frames[0]['group_id']==target
    rig=Mesh((table/'body.mesh').read_bytes(),frames[0]['meta'],frames,profiles[target]['body'])
    hand=profiles[target]['body']['hands'][0]
    points=np.array([[2162,1320],[2170,1336],[2206,1250],[2191,1285]])
    moved,inside,alpha=rig.project(points)
    at=points*rig.z+rig.shift
    ellipse=length((points-hand['center'])/hand['radius'])
    assert (ellipse>1).all() and inside.all()
    distance=length(at[:,None,:]-at[None,:,:])
    current=at[None,:,:]+moved
    jitter=np.abs(length(current[:,:,None,:]-current[:,None,:,:])-distance[None,:,:])
    return dict(points=points,projected=at,alpha=alpha,hand_registration=rig.shift+np.array(hand['center'])*rig.z,
                radii=ellipse,max_length_error=scalar(jitter.max()),max_travel=frame_span(moved))


if __name__=='__main__':
    if not __debug__: raise ValueError('Assertions required')
    result=from_package()
    result['fingers']=fingers(sys.argv[1])
    print(json.dumps(result,ensure_ascii=False,default=json_value))
