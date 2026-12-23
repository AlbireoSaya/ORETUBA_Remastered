"""Measure colour continuity across the first atlas row in one real eye.

Follow the dark edge of each lock, not a screen column. These samples
are registered to the illustrated section above the old eye line.
"""
from edges import *

def check(suite):
    assert re.fullmatch('(gallery|story)[0-9]{2}[a-z]?',suite)
    c=Card(994)
    which=c.plot if suite.startswith('story') else c.gallery
    before='story38' if suite.startswith('story') else 'gallery38'
    result={}
    for source in (before,suite):
        meta,frames,pack=images(source,c,which)
        V=[]
        for step in [2,4,9,10,11]:
            f=frames[0][step]
            x=np.array([24.,30.5,35.5,41.,53.5,61.3,69.])
            probes=[]
            for level in (4.,6.,7.,8.,9.,11.,13.,16.):
                rgb,hit=read(meta,c,0,f,x,np.full_like(x,level))
                assert hit.all()
                probes.append([level,rgb.round().astype(int).tolist()])
            jump=np.array(probes[3][1])-np.array(probes[1][1])
            V.append(dict(index=step,columns=x.tolist(),rgb=probes,jump=jump.tolist()))
            print(source,step,'change in red component',jump[:,0].tolist())
        assert V[0]['rgb']==V[4]['rgb']
        result[source]=dict(pack=pack,poses=V)
    return result

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('suite')
    cli.add_argument('--emit',action='store_true')
    args=cli.parse_args()
    data=check(args.suite)
    if args.emit:
        out=T/'checks'/('threads-'+args.suite+'.json')
        blob=(json.dumps(data,indent=2)+'\n').encode()
        if not out.exists():
            with out.open('xb') as f:f.write(blob)
        assert out.read_bytes()==blob
