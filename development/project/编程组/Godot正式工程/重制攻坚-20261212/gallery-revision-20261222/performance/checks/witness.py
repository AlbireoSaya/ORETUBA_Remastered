"""Measure movement directly on the existing game screenshots, without rewriting them."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from PIL import Image

T = Path('E:/Wingless-Gallery-20261222')
ANCHORS = {
    'MIY04': {
        'eyeL':(596,122),'eyeR':(640,151),'lips':(602,166),
        'phone':(241,336),'knot':(494,241),'wall':(256,63),
    },
    'MIY55': {
        'centre':(401,289),'left':(93,109),'right':(709,481),
        'cuff':(662,347),'ribbon':(382,101),
    },
    'YY_01': {
        'white':(128,80),'red':(455,73),'girl':(319,202),
        'radio':(331,292),'grip':(340,246),'front':(206,295),
        'green':(680,72),'island':(417,445),
    },
    'YY_71': {
        'mouth':(381,175),'chin':(432,241),'hair':(603,290),'hem':(430,605),
        'sky':(172,334),
    },
}


def locate(before, after, sx, sy):
    # Local normalized correlation, robust to broad changes in stage light.
    x,y=round(sx),round(sy)
    r=12
    dx=15
    dy=32
    ref=before[y-r:y+r,x-r:x+r].astype(np.float32)
    search=after[y-r-dy:y+r+dy,x-r-dx:x+r+dx].astype(np.float32)
    candidates=np.lib.stride_tricks.sliding_window_view(search,ref.shape)
    ref -= ref.mean()
    shifted=candidates-candidates.mean(axis=(2,3),keepdims=True)
    scale=np.sqrt(np.sum(ref**2)*np.einsum('ijkl,ijkl->ij',shifted,shifted))
    values=np.einsum('kl,ijkl->ij',ref,shifted)/np.maximum(1.,scale)
    best=np.unravel_index(values.argmax(),values.shape)
    return [int(best[1])-dx,int(best[0])-dy,round(float(values[best]),4)]


def scan(name, tags):
    path=T/'qa'/name/'lids'
    meta=json.loads((path/'result.json').read_bytes())
    assert meta.get('ok') and not meta['errors']
    def photo(key):
        file=path/key
        assert hashlib.sha256(file.read_bytes()).hexdigest()==meta['screens'][key]
        with Image.open(file) as im:
            assert im.size==(1920,1080)
            return np.asarray(im.convert('L'))
    result={}
    for key,m in meta['samples'].items():
        family=next((s for s in ANCHORS if key.startswith(s)),None)
        if not family or (tags and key not in tags): continue
        assert m['card']['performance'] in ('stance','live','rise','aloft')
        w,h=(967,725) if family=='YY_71' else (800,600)
        ox,oy=(-4,-.5) if key.endswith('82595') else (0,0)
        spots={p: (240+1440*(x+ox)/w,1080*(y+oy)/h) for p,(x,y) in ANCHORS[family].items()}
        data={p:[] for p in spots}
        base=photo(f'{key}-original.png')
        for i in range(m['distinct']):
            frame=photo(f'{key}-p{i:02d}.png')
            for p,(x,y) in spots.items():
                data[p].append(locate(base,frame,x,y))
        report={}
        for p,track in data.items():
            q=np.asarray(track)
            report[p]={'span_px':np.ptp(q[:,:2],axis=0).astype(int).tolist(),
                       'min_ncc':float(q[:,2].min())}
        print(key,' '.join(f'{p}={r["span_px"]}' for p,r in report.items()))
        result[key]=dict(anchors=report,track=data,shader=m['shader'],count=m['distinct'])
    return dict(source=str(path/'result.json'),receipt=hashlib.sha256((path/'result.json').read_bytes()).hexdigest(),measurements=result)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('suite')
    cli.add_argument('tags',nargs='*')
    cli.add_argument('--emit',action='store_true')
    opts=cli.parse_args()
    assert opts.suite.isalnum()
    payload=scan(opts.suite,opts.tags)
    if opts.emit:
        assert not opts.tags
        where=T/'performance'/'checks'/(opts.suite+'.json')
        where.parent.mkdir(parents=True,exist_ok=True)
        raw=(json.dumps(payload,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
        if not where.exists():
            with where.open('xb') as f:f.write(raw)
        assert where.read_bytes()==raw
