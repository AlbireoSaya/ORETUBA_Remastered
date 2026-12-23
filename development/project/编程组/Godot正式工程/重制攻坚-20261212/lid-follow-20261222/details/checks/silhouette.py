"""Locate any hair-coloured support taking on skin at the outer eye edge.

Measurements are on the actual screenshots. An old lash and glints near a
corner can also yield a positive signal, so each region needs comparison
with its original cross section before taking action.
"""
from edges import *

def evaluate(c,i,meta,frames):
    eye=c.chart[i]
    sx,sy,sw,sh=meta['geometry'][:4]
    bx,by,w,h=meta['eyes'][i]['box']
    px,py=np.meshgrid(np.arange(w),np.arange(h))
    dx=(px+bx+.5-sx)*800/sw;dy=(py+by+.5-sy)*600/sh
    x=(dx*c.size[0]/800.-c.left)*c.scale[0]+c.shift[0]-.5
    y=(dy*c.size[1]/600.-c.top)*c.scale[1]+c.shift[1]-.5
    cp,sp=np.cos(eye['angle']),np.sin(eye['angle'])
    ox,oy=eye['origin'];mx,my=eye.get('metric',[1.,1.])
    nx=(dx-ox)*mx/eye['factor'];ny=(dy-oy)*my/eye['factor']
    u=nx*cp+ny*sp;v=ny*cp-nx*sp
    knots=eye.get('knots') or np.linspace(eye['lo'],eye['hi'],len(eye['line']))
    rim=np.interp(u,knots,np.array(eye['line'])[:,0])
    q=(v-rim)/eye['weight']
    side=(u-eye['lo'])/(eye['hi']-eye['lo'])
    arc,d=corners(c,i)(x,y)
    r,g,b=frames[0].transpose(2,0,1).astype(float)
    ar,ag,ab=frames[9].transpose(2,0,1).astype(float)
    if c.slot in [933,935]:
        source=(b-r>3)&(r<135)&(g>32)
    elif c.slot in [776,777]:
        source=(r<111)&(g>20)&(b-g>3)
    elif c.slot==977:
        source=(r<129)&(g>19)&(b>28)&(r-b>4)
    elif c.slot==994:
        source=(b>89)&(r<224)&(g<177)&(r-b>7)
    elif c.slot in (996,997):
        source=(r>125)&(r<225)&(g>53)&(g<156)&(r-b>35)
    else:
        source=(r<186)&(b>38)&(r-b>26)&(g>46)
    lifted=(ar>213)&(ag>143)&(ag-g>45)&(ar-r>28)
    candidates=source&lifted
    shoulder=(q<-.15)&((np.abs(d)>1.4)|(np.abs(arc)>1.03))
    temple=((side<.03) if i%2==0 else (side>.97))&(q<3.6)
    border=shoulder|temple
    out={}
    for label,gate in [('side',temple),('shoulder',shoulder),('above',q<.07)]:
        mask=candidates&gate
        ii,jj=np.nonzero(mask)
        snips=[]
        if len(ii):
            while mask.any() and len(snips)<5:
                votes=np.zeros(mask.shape,dtype=float)
                for dh in range(-2,3):
                    for dw in range(-2,3):
                        votes+=np.roll(mask,(dh,dw),axis=(0,1))
                yy,xx=np.unravel_index(np.argmax(votes*mask),mask.shape)
                snips.append([int(votes[yy,xx]),round(x[yy,xx]),round(y[yy,xx])])
                mask[max(0,yy-6):yy+7,max(0,xx-6):xx+7]=False
        out[label]=(len(ii),snips)
    return out

def check(suite,emit):
    assert suite.isalnum()
    result={}
    for n in selected:
        c=Card(n)
        which=c.plot if suite.startswith(('story','cs')) else c.gallery
        src=images(suite,c,which)
        if not src:continue
        meta,frames,digest=src
        for i,frame in enumerate(frames):
            item=evaluate(c,i,meta,frame)
            result[f'{n}.{i+1}']=item
            print(n,i+1,' '.join(f'{name}:{count} {at[:2]}' for name,(count,at) in item.items() if count))
    if emit:
        out=T/'checks'/('silhouette-'+suite+'.json')
        data=(json.dumps(dict(pack=digest,eyes=result),indent=2)+'\n').encode()
        if not out.exists():
            with out.open('xb') as f:f.write(data)
        assert out.read_bytes()==data

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('suite')
    parser.add_argument('--emit',action='store_true')
    args=parser.parse_args()
    check(args.suite,args.emit)
