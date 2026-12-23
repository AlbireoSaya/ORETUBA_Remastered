"""Protect just the six hair lines observed in series 17.
The clip curves are (y,x) in each original rotated eye chart. No new textures.
"""
from __future__ import annotations
import argparse,json,hashlib
import delta, traces, mend
from corners import FOCUS
from recheck import U,pack,sha

BOUNDS={
    (5,0,1):dict(right=[[-17.,58.6],[-8.,57.1],[8.,53.5],[21.,49.6]]),
    (6,0,1):dict(right=[[-16.,61.4],[-7.,60.7],[9.,57.1],[22.,52.1]]),
    (20,0,0):dict(left=[[-22.,-77.2],[-8.,-75.7],[4.,-76.3],[19.,-82.6]]),
    (39,0,1):dict(right=[[-15.,42.5],[-4.,40.9],[6.,39.2],[20.,36.1]]),
    (58,0,0):dict(left=[[-12.,-37.8],[-3.,-35.3],[4.,-34.9],[14.,-31.6]]),
    (185,0,0):dict(left=[[195.,67.1],[210.,71.1],[227.,76.2],[245.,82.2]]),
}
def create(n=18,whole=False,write=False,bounds=BOUNDS,script=traces.repair):
    assert set(k[0] for k in bounds)<=set(FOCUS)
    delta.MORE.update(mend.BOUND)
    delta.MORE.update(traces.MODIFIED)
    delta.MORE.update(bounds)
    delta.OPTION.update(mend.SHAPE)
    delta.OPTION.update(traces.SPECIAL)
    delta.MASKED.update(traces.TOUCH)
    delta.modify=script
    delta.generate(n,whole=whole,write=write,sample=sorted(FOCUS))
    if write:
        base,candidate=[U/f'revisions/{v:02d}' for v in (16,n)]
        if script is traces.repair:
            assert sha(base/'paper.gdshader')==sha(candidate/'paper.gdshader')
        before,after=[json.loads(delta.block((folder/'surface.gd').read_text('utf8'))) for folder in (base,candidate)]
        rows,_,_=pack()
        keyed={r['sha256']:r['n'] for r in rows}
        assert set(before)==set(after)
        assert {(keyed[k],0,int(i)) for k,c in before.items() for i in c if c[i]!=after[k][i]}==set(bounds)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--version',default=18,type=int)
    ap.add_argument('--whole',action='store_true')
    ap.add_argument('--write',action='store_true')
    args=ap.parse_args()
    create(args.version,args.whole,args.write)
