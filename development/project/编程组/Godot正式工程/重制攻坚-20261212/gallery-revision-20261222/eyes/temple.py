"""Audit the tiny NAR01 forehead tone revision against the approved r11."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compare import load_capture,eye_shot,np,sha,G,frozen,re
from PIL import Image

def gap(rgb,x,y):
    # Equal-size 5x5 patches in the eyelid tone and under the fringe.
    left=rgb[445-y:450-y,737-x:742-x].mean((0,1))
    right=rgb[445-y:450-y,752-x:757-x].mean((0,1))
    return [int(round(v)) for v in right-left]

def audit(label):
    f,samples,rev=load_capture(label)
    prefix=re.sub('[0-9]','',label)
    base,before,_=load_capture(prefix+'11')
    assert samples.keys()==before.keys()
    for tag,r in samples.items():
        prior=before[tag]
        assert prior['source']==r['source'] and prior['geometry']==r['geometry']
        if prefix=='cue':
            assert prior['original']==r['original']
            x=y=0
            def grid(path):
                def one(i):
                    with Image.open(path/(tag+f'-p{i:02d}.png')) as im:
                        return np.asarray(im.convert('RGB'))
                return np.stack([one(i) for i in range(5)])
            phases={1:'50',2:'100',3:'68'}
        else:
            assert prior['open']==r['open']==r['return']
            assert [eye['box'] for eye in prior['eyes']]==[eye['box'] for eye in r['eyes']]
            for n in [2,3]:
                name=tag+f'-eye{n:02d}.png'
                assert sha((base/name).read_bytes())==sha((f/name).read_bytes())
            x,y=r['eyes'][0]['box'][:2]
            def grid(path):
                return eye_shot((652,29833),1,path,tag)
            phases={4:'50',9:'100',10:'68'}
        old,new=grid(base),grid(f)
        dt=np.any(old!=new,axis=-1)
        t,h,w=np.where(dt)
        assert len(t)>0 and dt[0].sum()==0
        box=[int(w.min()+x),int(h.min()+y),int(w.max()+x),int(h.max()+y)]
        assert box[0]>=737 and box[1]>=420 and box[2]<=790 and box[3]<=464,box
        print(label,tag,rev,'changed bounds',box)
        for n,p in phases.items():
            a,b=gap(old[n],x,y),gap(new[n],x,y)
            print(p,a,b)
            yield [label,rev,tag,p,*a,*b,*box]

if __name__=='__main__':
    argv=list(sys.argv[1:])
    save=argv.pop()[7:] if argv[-1].startswith('--save=') else ''
    rows=[r for label in argv for r in audit(label)]
    if save:
        assert re.fullmatch('[a-z0-9-]+',save)
        assert all(max(map(abs,r[4:7]))>max(map(abs,r[7:10])) for r in rows)
        head='capture\teyes_version\ttag\tclosure\told_dR\told_dG\told_dB\tnew_dR\tnew_dG\tnew_dB\tx0\ty0\tx1\ty1'
        body=('\n'.join([head]+['\t'.join(map(str,r)) for r in rows])+'\n').encode('utf-8')
        print(save,frozen(G/'verification'/(save+'.tsv'),body))
