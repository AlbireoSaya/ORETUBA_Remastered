"""Measure matched r16 vs candidate eyes from independent Godot captures.

Run python -B -I -X utf8 compare.py gallery06 story06 [incremental labels].
An optional final --save=filename creates a new frozen audit file.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reference import read,scope,OUT,meta,sha,G,eye_shot,proof
from build import frozen
from lines import allowed
import numpy as np
import re,collections

root=OUT.parent/'qa'
bytag={row['原标签']:s for s,row in scope.items() if allowed[s] and s!=614}
def load_capture(label):
    out=root/label
    spec=read(root/'spec'/(label+'.json'))
    version='r'+spec['version'][3:]
    stamp=G.parent/'integration'/version/'manifest.json'
    m=read(stamp)
    src=next(s for s in m['sources'] if s.startswith('eyes/') and s.endswith('checks.json'))
    assert m['sources'][src]==sha((G.parent/src).read_bytes())
    report=read(out/'complete.json')
    data=(out/'lids/result.json').read_bytes()
    assert sha(data)==report['receipt']['result.json'] and not report['exit']
    result=read(out/'lids/result.json')
    assert spec['pck']==result['pin'] and result['ok'] and not result['errors']
    return out/'lids',result['samples'],src.split('/')[1]

def common(earlier,new,old_frame,new_frame):
    a,b,w,h=earlier
    x,y,m,n=new
    l,t=max(a,x),max(b,y)
    r,d=min(a+w,x+m),min(b+h,y+n)
    assert r>l and d>t
    a=old_frame[:,t-b:d-b,l-a:r-a]
    b=new_frame[:,t-y:d-y,l-x:r-x]
    return np.max(abs(a.astype(np.int16)-b.astype(np.int16)),axis=-1)

def records(labels):
    shots={}
    for label in labels:
        f,items,rev=load_capture(label)
        for tag,q in items.items():
            is_story=label.startswith('story')
            name,uid=tag.rsplit('_',1) if is_story else (tag,None)
            if name not in bytag:continue
            slot=bytag[name]
            k=(slot,int(uid)) if uid else slot
            if k in (652,662):
                # These galleries had no previous motion card. Compare the
                # original promoted pose to its first unretouched render.
                key=(k,29833 if k==652 else 37442)
                fold=root/'gallery01/lids'
                base=read(fold/'result.json')['samples'][tag]
                before=tag
            else:
                key=k
                _,fold,before,base=meta(k)
            assert q['open']==q['return']
            assert base['source']==q['source'] and q['name']==base['name']
            assert q['geometry']==base['geometry'] and len(q['eyes'])==len(base['eyes'])
            if slot not in (613,615): assert base['open']==q['open'],(label,tag)
            for i,eye in enumerate(q['eyes'],1):
                a=eye_shot(key,i,fold,before)
                b=eye_shot(key,i,f,tag)
                assert np.array_equal(b[5],b[10]) and np.array_equal(b[2],b[11])
                diff=common(base['eyes'][i-1]['box'],eye['box'],a,b)
                assert diff.shape[0]==12
                counts=np.sum(diff>=8,axis=(1,2))
                if slot not in (613,615): assert counts[0]==0
                shots[is_story,slot,tag,i]=(label,rev,fold.parent.name,tag,slot,i,*map(int,counts[:10]))
    return shots

if __name__=='__main__':
    argv=list(sys.argv[1:])
    save=argv.pop()[7:] if argv[-1].startswith('--save=') else ''
    evidence=records(argv)
    data=['capture\teyes_version\tbase\ttag\tslot\teye\topen\tp08\tp17\tp32\thalf\tp68\tp80\tp89\tp95\tclosed']
    for k in sorted(evidence):
        data.append('\t'.join(map(str,evidence[k])))
    if save:
        # Reuse earlier images only if the final slot-specific shader and
        # atlas signature of this expression remained byte-identical.
        deltas={}
        for label in argv:
            assert label.startswith(('gallery','story'))
            base=G.parent/'integration'/('r'+re.sub('[^0-9]','',label))
            assert sha((base/'delta.json').read_bytes())==read(base/'manifest.json')['delta_sha256']
            deltas[label]=read(base/'delta.json')['eyes']
        target=deltas[argv[-1]]
        assert set(target)=={str(s) for s in bytag.values()}|{'614'}
        for (story,slot,tag,eye),entry in evidence.items():
            assert deltas[entry[0]][str(slot)]==target[str(slot)],tag
        wanted={}
        routes={}
        for r in proof:
            s=int(r['槽位'])
            if s not in bytag.values() or not r['剧情调用']:continue
            key=(s,r['卡'],r['原图摘要'],r['裁幅'])
            routes[int(r['剧情调用'])]=key
            wanted[key]=int(r['眼数'])
        unique={}
        for (story,slot,tag,eye),entry in evidence.items():
            if story:
                uid=int(tag.rsplit('_',1)[1])
                key=routes[uid]
                assert slot==key[0] and 1<=eye<=wanted[key]
                raw=(root/entry[0]/'lids'/f'{tag}-eye{eye:02}.png').read_bytes()
                assert unique.setdefault((key,eye),sha(raw))==sha(raw)
        assert len(unique)==sum(wanted.values())
        assert {q[1] for q in evidence if not q[0]}==set(bytag.values())
        print('canonical story',len(unique),'eyes in',len(wanted),'configurations')
        print('gallery eyes',sum(not q[0] for q in evidence))
    print('covered',len(evidence),'eyes and',len({k[:3] for k in evidence}),'photos',collections.Counter(v[0] for v in evidence.values()))
    print('zero changes',[(k[2],k[3]) for k,v in evidence.items() if max(v[7:])==0])
    body=('\n'.join(data)+'\n').encode('utf-8')
    if save:
        assert re.fullmatch('[a-z0-9-]+',save)
        print(save,frozen(G/'verification'/(save+'.tsv'),body))
