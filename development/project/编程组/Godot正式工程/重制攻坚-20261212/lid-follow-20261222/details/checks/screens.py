"""Measure the actual eye-region captures and check reciprocal poses."""
import argparse
from pathlib import Path
import re,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reference import *

def images(suite,subject,which):
    folder=T.parent/'qa'/suite/'lids'
    report=load(folder/'result.json')
    assert not report['errors'] and report['ok']
    selected=[(k,v) for k,v in report['samples'].items() if subject.key==v['name']]
    if not selected:
        return None
    tag,meta=selected[0]
    assert meta['source']==which['sha']
    assert meta['open']==meta['return']!=meta['closed']
    assert meta['p68']==meta['r68'] and meta['p17']==meta['r17']
    assert meta['mode']=='motion'
    frames=[]
    for i,row in enumerate(meta['eyes']):
        w,h=row['box'][2:]
        with Image.open(folder/f'{tag}-eye{i+1:02d}.png') as im:
            assert im.size==(w*4,h*3)
            frames.append(np.array(im.convert('RGB')).reshape(3,h,4,w,3).transpose(0,2,1,3,4).reshape(12,h,w,3))
    return meta,frames,report['pin']

def scan(c,meta,new,old,guide,i):
    bx,by,w,h=meta['eyes'][i]['box']
    sx,sy,sw,sh=meta['geometry'][:4]
    eye=c.chart[i]
    x0,y0=eye['origin']
    mx,my=eye.get('metric',[1.,1.])
    cp,sp=math.cos(eye['angle'])*eye['factor'],math.sin(eye['angle'])*eye['factor']
    xx=eye['lo']+np.linspace(-.14,1.14,65)*(eye['hi']-eye['lo'])
    def photo(frame,x,y):
        X=sx+(x0+(x*cp-y*sp)/mx)*sw/800-bx-.5
        Y=sy+(y0+(y*cp+x*sp)/my)*sh/600-by-.5
        return sampler(frame,X,Y)
    ridge=guide[0,:,0]
    lines=guide[0,:,2]
    dx=guide[0,:,1]*.96
    def contrast(frame):
        l=photo(frame,xx,ridge-dx)
        r=photo(frame,xx,ridge+dx)
        mid=photo(frame,xx,ridge)
        return np.minimum(l[:,1],r[:,1])-mid[:,1],np.minimum(l[:,0],r[:,0])
    first,sides=contrast(old[0])
    visible=(lines>.34)&(first>8)&(sides>143)
    compare=[]
    if visible.any():
        for f in [old[9],new[3],new[4],new[7],new[9]]:
            signal,allowed=contrast(f)
            z=visible&(allowed>136)
            if z.any():
                compare.append([int(z.sum()),round(float(np.median(signal[z])),1),
                                round(float(np.max(signal[z])),1)])
            else:compare.append([])
    assert np.array_equal(old[0],new[0])
    delta=np.max(np.abs(new.astype(np.int16)-old.astype(np.int16)),axis=3)
    return dict(eye=i+1,visible=int(visible.sum()),contrast=compare,delta_gt8=(delta>8).sum(axis=(1,2)).tolist())

def inspect(suite,version):
    assert re.fullmatch('[A-Za-z0-9]+',suite)
    guide=load(P/'eyes'/version/'guides.json')
    out={}
    packs=set()
    kind='story' if suite.startswith(('story','cs')) else 'gallery'
    for n in selected:
        c=Card(n)
        which=c.plot if kind=='story' else c.gallery
        src=images(suite,c,which)
        if src is None:continue
        old,reference,orig=images(kind+'00a',c,which)
        meta,frames,candidate=src
        assert orig==pin
        assert old['pose_time']==meta['pose_time'] and old['name']==meta['name']
        assert len(frames)==len(c.chart)==len(reference)
        table=np.array(guide[c.key]).reshape(len(c.chart),4,65,4)
        out[n]=[]
        for i,frame in enumerate(frames):
            assert old['eyes'][i]['box']==meta['eyes'][i]['box']
            out[n].append(scan(c,meta,frame,reference[i],table[i],i))
        print(n,' | '.join(str([row[1] if row else None for row in item['contrast']]) for item in out[n]))
        packs.add(candidate)
    assert len(packs)==1
    return dict(suite=suite,guide=version,pack=next(iter(packs)),eyes=out,
                receipt=sha((T.parent/'qa'/suite/'lids/result.json').read_bytes()))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('suite')
    parser.add_argument('guide')
    parser.add_argument('--emit',action='store_true')
    args=parser.parse_args()
    result=inspect(args.suite,args.guide)
    if args.emit:
        file=T/'checks'/(args.suite+'-'+args.guide+'.json')
        file.parent.mkdir(exist_ok=True,parents=True)
        content=(json.dumps(result,indent=2)+'\n').encode()
        if not file.exists():
            with file.open('xb') as out:out.write(content)
        assert file.read_bytes()==content
