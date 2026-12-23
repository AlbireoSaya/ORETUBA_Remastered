"""Read back the native colour along real bang centrelines in game captures.

This is only a numerical aid to locating seams in the original plate. It
does not assert a visual pass or detect a blink from source-level numbers.
"""
from screens import *
from fringe import RUNS,hermite
from restore import fit
from creases import PATHS

def corners(c,i):
    centre,scale,axis,length,coeff,width,_,_,_=fit(c,i)
    centre=(centre*c.size/[800.,600.]-[c.left,c.top])*c.scale+c.shift-.5
    def relative(x,y):
        u=((x-centre[0])*axis[0]+(y-centre[1])*axis[1])/length
        d=(-(x-centre[0])*axis[1]+(y-centre[1])*axis[0])-np.polynomial.polynomial.polyval(u,coeff)
        return u,d/width
    return relative


def read(meta,c,i,frame,x,y):
    sx,sy,sw,sh=meta['geometry'][:4]
    bx,by,w,h=meta['eyes'][i]['box']
    X=sx+(c.left+(x-c.shift[0]+.5)/c.scale[0])*sw/c.size[0]-bx-.5
    Y=sy+(c.top+(y-c.shift[1]+.5)/c.scale[1])*sh/c.size[1]-by-.5
    hit=(X>1)&(X<w-2)&(Y>1)&(Y<h-2)
    return sampler(frame,X,Y),hit


def quality(meta,c,i,frames):
    lines=[]
    for number,run in enumerate(RUNS[c.slot,i]):
        axis,*points=run.split()
        tab=np.array([[float(v) for v in q.split(',')] for q in points])
        z=np.arange(tab[0,0],tab[-1,0],.66)
        l,r=hermite(z,tab).T
        a=.5*(r+l)
        x,y=(z,a) if axis=='x' else (a,z)
        u,d=corners(c,i)(x,y)
        closed,hit=read(meta,c,i,frames[9],x,y)
        valid=hit&(np.abs(u)<1.04)&(np.abs(d)<2.61)&((r-l)>3.7)
        core=valid&(np.abs(d)<1.4)
        ahead=valid&(d<-1.4)
        tail=valid&(d>1.4)
        if not core.any() or not ahead.any() or not tail.any():continue
        ref=closed[ahead].mean(axis=0)
        far=closed[tail].mean(axis=0)
        mid=closed[core]
        # A skin-coloured notch inside a dark lock will produce a strong
        # positive peak. Larger values in the reverse direction can be a
        # normal highlight, the thin native crease or the new stroke.
        pale=mid[:,0]-max(ref[0],far[0])
        hot=np.argmax(pale)
        lines.append(dict(lock=number+1,at=[round(float(z[core][hot]),1),round(float(a[core][hot]),1)],
                          source=ref.round().astype(int).tolist(),end=far.round().astype(int).tolist(),
                          peak=mid[hot].round().astype(int).tolist(),
                          gap=round(float(pale[hot]),2)))
    return lines


def summary(suite,emit):
    assert re.fullmatch('[A-Za-z0-9]+',suite)
    report={}
    for n in selected:
        c=Card(n)
        which=c.plot if suite.startswith(('story','cs')) else c.gallery
        sample=images(suite,c,which)
        if sample is None:continue
        meta,frames,pack=sample
        for i,frame in enumerate(frames):
            observed=quality(meta,c,i,frame)
            report[f'{n}.{i+1}']=observed
            print(f'{n}.{i+1}',','.join(str(a['lock'])+'@'+str(round(a['gap'])) for a in observed))
    if emit:
        path=T/'checks'/('edges-'+suite+'.json')
        buf=(json.dumps(dict(pin=pack,report=report),indent=2)+'\n').encode()
        if not path.exists():
            with path.open('xb') as f:f.write(buf)
        assert path.read_bytes()==buf

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('suite')
    parser.add_argument('--emit',action='store_true')
    opts=parser.parse_args()
    summary(opts.suite,opts.emit)
