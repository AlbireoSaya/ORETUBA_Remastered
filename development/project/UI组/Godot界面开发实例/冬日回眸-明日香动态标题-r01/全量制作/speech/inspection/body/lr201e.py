"""Validate the LR201E exposed finger independently of the misregistered hand anchor."""
from measure import S, roster, receipt, lines, read, sha, Mesh, PHASES, length, frame_span, json_value
from PIL import Image
from itertools import combinations
import io,json
import numpy as np


def audit(label):
    rows,profiles,saved=roster()
    k='portrait:lr201e'
    folder,probe=receipt(label,'inspector',saved)
    stamp=probe['details']['landmarks']
    assert stamp['ok'] and sha(folder/'landmarks.jsonl')==stamp['marks']
    data=[r for r in lines(folder/'landmarks.jsonl') if r['id']==k]
    assert [r['t']for r in data]==PHASES
    frames=[r['body']for r in data]
    assert all(r['ok'] and r['group_id']==k for r in frames)
    body=profiles[k]['body']
    mesh=Mesh((folder/'body.mesh').read_bytes(),frames[0]['meta'],frames,body)
    source=S/'project/motion/asset_map.json'
    assert sha(source)==saved['project/motion/asset_map.json']
    table=read(source)
    row=rows[k]
    at,n,w,h,inline,keys=table['items'][row['file']]
    assert not inline and k in keys and row['size']==[w,h]
    with (S/'Windows/AsukaMotion.assets').open('rb') as f:
        assert f.read(8)==b'AWINGS01' and f.read(32).hex()==table['identity']
        f.seek(at)
        block=f.read(n)
        assert sha(block)==row['sha256']
    with Image.open(io.BytesIO(block)) as im:
        pic=np.asarray(im,dtype='i2')
    reg=body['hands'][0]
    p=np.rint(reg['center']).astype(int)
    center=pic[p[1],p[0]]
    assert list(center)==[204,206,203,255]
    # Deliberately use the observed *finger* region, not a color centroid over
    # the full artwork. Explicit bounded grid and alpha/color tests are recorded.
    xx,yy=np.meshgrid(np.arange(2096,2220,8),np.arange(1220,1421,8))
    r,g,b,a=pic[yy,xx].transpose(2,0,1)
    keep=(a>225)&(r>130)&(r-b>38)&(g>95)
    q=np.column_stack([xx[keep],yy[keep]])
    delta,in_mesh,alpha=mesh.project(q)
    xy=mesh.z*q+mesh.shift
    assert len(q)>100 and in_mesh.all() and np.all((xy>=0)&(xy<[1440,1080]))
    radial=length((q-np.array(reg['center']))/np.array(reg['radius']))
    samples=np.asarray(list(combinations(range(len(q)),2)))
    i,j=samples.T
    rest=length(xy[i]-xy[j])
    motions=length((xy[i]-xy[j])[None,:,:]+delta[:,i]-delta[:,j])
    d=np.abs(motions-rest)
    peak=np.unravel_index(d.argmax(),d.shape)
    return dict(run=label,id=k,hash=sha(block),mesh=frames[0]['meta']['group'],registration=reg,
        anchor_rgba=center,anchor_screen=mesh.shift+mesh.z*np.array(reg['center']),samples=len(q),
        bbox=[xy.min(axis=0),xy.max(axis=0)],ellipse_radii=[min(radial),max(radial)],
        motion=frame_span(delta),pairs=len(samples),pair_max=d.max(),time=PHASES[peak[0]],at=q[samples[peak[1]]])


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    import sys
    print(json.dumps(audit(sys.argv[1]),default=json_value))
