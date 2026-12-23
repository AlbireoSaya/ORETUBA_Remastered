"""Check the physical role assignment and both triangles of the actual mesh."""
import json, sys
from pathlib import Path
import numpy as np
import zlib
T=Path('E:/Wingless-Gallery-20261222/performance')


def check(table,offset):
    sin=np.sin
    # Both sheet origins use the same grid, interpolated in catalogue space.
    y,x=np.mgrid[0:601:5,0:801:5]
    xoff,yoff=offset
    iy,ix=y//5,x//5
    q=np.concatenate([table[:122],table[122:,:,:1]],axis=2)/255.
    fx,fy=xoff/5,yoff/5
    w=((1-fy)*((1-fx)*q[iy,ix]+fx*q[iy,ix+1])
       +fy*((1-fx)*q[iy+1,ix]+fx*q[iy+1,ix+1]))
    clamp_x=np.minimum(np.minimum(800-x,x)/8,1)
    clamp_y=np.minimum(np.minimum(600-y,y)/15,1)
    anchors=[(0,125,80),(1,450,70),(2,315,184),(2,333,293),
             (2,342,241),(3,202,286),(4,686,73)]
    for actor,ax,ay in anchors:
        assert w[round((ay-yoff)/5),round((ax-xoff)/5),actor]>.998
    assert np.max(w[(x>=377)&(x<=428)&(y>=418)&(y<=498)])==0
    assert np.max(w[(y<15)&(x>221)&(x<296)])==0
    min_det=1.
    max_det=1.
    # Drive the lattice from just before the first asymmetric shoulder lift,
    # through multiple beat periods. The original and translated borders coincide.
    for t in np.arange(0,25,.0625):
        wave=1.37*t+.092*sin(.532*t)
        l=9.68*sin(wave+.52)
        r=9.53*sin(wave-.57)
        xc=np.array([.78*sin(.8*t),1.03*sin(.92*t+.2),1.27*sin(1.12*t+2.),
                     .92*sin(1.18*t-1.),.73*sin(.83*t+4.)])
        yc=np.array([l+.71*sin(2.12*t),r+.67*sin(2.47*t),
                     11.81*sin(wave-.11)+.72*sin(2.62*t),l-.92*sin(1.94*t+.4),
                     r-.92*sin(1.73*t-.18)])
        u=x+np.einsum('yxp,p->yx',w,xc)*clamp_x
        v=y+np.einsum('yxp,p->yx',w,yc)*clamp_y
        assert not u[:,0].any() and not v[0].any() and (u[:,-1]==800).all() and (v[-1]==600).all()
        du,dv=np.diff(u,axis=1),np.diff(v,axis=1)
        ru,rv=np.diff(u,axis=0),np.diff(v,axis=0)
        a=(du[:-1]*rv[:,1:]-dv[:-1]*ru[:,1:])/25
        b=(du[1:]*rv[:,:-1]-dv[1:]*ru[:,:-1])/25
        if min(a.min(),b.min())<min_det:
            low=np.minimum(a,b)
            at=np.unravel_index(low.argmin(),low.shape)
            lowest=(float(t),int(x[at]),int(y[at]))
        min_det=min(min_det,a.min(),b.min())
        max_det=max(max_det,a.max(),b.max())
    assert min_det>0.
    return {'source_offset':offset,'worst_txy':lowest,'frames':400,'triangles_per_frame':38400,
            'min_signed_area_ratio':round(float(min_det),6),'max_signed_area_ratio':round(float(max_det),6)}


if __name__=='__main__':
    if len(sys.argv)==1:
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        import fields
        data=fields.aloft()
    else:
        raw=(T/sys.argv[1]/'project/motion/events/aloft.bin').read_bytes()
        data=np.frombuffer(zlib.decompress(raw),np.uint8).reshape(244,162,4)
    report=[check(data,origin) for origin in [(0,0),(4,.5)]]
    print(json.dumps(report))
    if len(sys.argv)>1:
        target=T/sys.argv[1]/'lattice.json'
        payload=json.dumps(report,indent=2).encode()+b'\n'
        if not target.exists():
            with target.open('xb') as f:f.write(payload)
        assert target.read_bytes()==payload
