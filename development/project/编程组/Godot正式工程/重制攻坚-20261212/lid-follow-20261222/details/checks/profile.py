"""Compare affected real-window samples against the first contour pass.

These are repeatable locations from visual inspection, not acceptance metrics.
The old dark nib may be either a lash or an actual lock depending on the card.
"""
from screens import *

# native source x, y in the plot eye crop
dots={(776,1):(515,350),(777,1):(504,368),(933,1):(507,336),
      (935,1):(490,346),(977,2):(466,229),(996,1):(257,187),(997,1):(234,126)}

def real(n,i,suite):
    c=Card(n)
    src=images(suite,c,c.plot if suite.startswith('story') else c.gallery)
    meta,frames,pin=src
    sx,sy,sw,sh=meta['geometry'][:4]
    bx,by,w,h=meta['eyes'][i]['box']
    px,py=np.meshgrid(np.arange(w),np.arange(h))
    dx=(px+bx+.5-sx)*800/sw
    dy=(py+by+.5-sy)*600/sh
    x=(dx*c.size[0]/800.-c.left)*c.scale[0]+c.shift[0]-.5
    y=(dy*c.size[1]/600.-c.top)*c.scale[1]+c.shift[1]-.5
    return x,y,frames[i],pin

def verify(suite):
    assert re.fullmatch('(gallery|story)[0-9]{2}[a-z]?',suite)
    prior='story28a' if suite.startswith('story') else 'gallery28'
    out={}
    for (n,i),(xx,yy) in dots.items():
        x,y,m,pack=real(n,i,suite)
        u,v,old,previous=real(n,i,prior)
        assert np.array_equal(m[0],old[0]) and np.allclose(x,u) and np.allclose(y,v)
        j,k=np.unravel_index(np.argmin((x-xx)**2+(y-yy)**2),x.shape)
        sample=dict(native=[xx,yy],window=[int(k),int(j)],prior=old[9,j,k].tolist(),new=m[:,j,k].tolist())
        print(n,i+1,sample['new'][0],sample['prior'],sample['new'][9])
        out[f'{n}.{i+1}']=sample
    return dict(old=previous,new=pack,prior=prior,suite=suite,eyes=out)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('suite')
    cli.add_argument('--emit',action='store_true')
    opts=cli.parse_args()
    data=verify(opts.suite)
    if opts.emit:
        out=T/'checks'/('profile-'+opts.suite+'.json')
        blob=(json.dumps(data,indent=2)+'\n').encode()
        if not out.exists():
            with out.open('xb') as f:f.write(blob)
        assert out.read_bytes()==blob
