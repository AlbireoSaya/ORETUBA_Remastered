"""Sample the same tiny slivers in the measured, real-window frames.

The eyelash may obscure these positions during closure. The closed sample
must be viewed with the rest of the sequence, especially where a lock is
intentionally darker than the surrounding cheek.
"""
from profile import real
from screens import *

def check(suite):
    assert re.fullmatch('(gallery|story)[0-9]{2}[a-z]?',suite)
    probes=[[777,1,363.,233.,3.2],[977,1,185.4,501.3,3.5],
            [977,2,525.8,193.8,6.],[994,0,100.3,31.2,3.],
            [994,1,258.,135.,2.2],[997,1,271.55,150.,2.4],
            [1068,1,690.,101.,3.],[1070,1,599.,75.,2.]]
    captures={}
    result={}
    for n,i,cx,cy,r in probes:
        rows=[]
        for suffix in ('31','35',suite.removeprefix('gallery').removeprefix('story')):
            label=('story' if suite.startswith('story') else 'gallery')+suffix
            x,y,frames,pack=real(n,i,label)
            captures[label]=pack
            mask=(x-cx)**2+(y-cy)**2<=r*r
            v=frames[9][mask]
            assert len(v)
            rows.append(dict(batch=label,center=[cx,cy],radius=r,n=len(v),
                             low=v.min(axis=0).tolist(),median=np.median(v,axis=0).tolist()))
        key=f'{n}.{i+1}'
        print(key,[h['low'][0] for h in rows])
        result[key]=rows
    return dict(captures=captures,spots=result)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('suite')
    cli.add_argument('--emit',action='store_true')
    args=cli.parse_args()
    record=check(args.suite)
    if args.emit:
        out=T/'checks'/('remnants-'+args.suite+'.json')
        data=(json.dumps(record,indent=2)+'\n').encode()
        if not out.exists():
            with out.open('xb') as f:f.write(data)
        assert out.read_bytes()==data
