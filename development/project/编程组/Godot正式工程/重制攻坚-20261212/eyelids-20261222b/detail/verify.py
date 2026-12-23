"""Check the observed eye frames against the matching chart and slot code.

Only reads the single-seat test evidence. An older capture is reusable here
only when its chart digest and per-program signature match the final build.
"""
import csv, io, sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from points import HERE,LARGE,load,save,sha,scope,write_json

BASE=HERE.parent
INT=BASE/'integration'
QA=LARGE.parent/'qa'
TIMES=('0','8','17','32','50','68','80','89','95','100','回68','回17')
H= lambda file:sha(file.read_bytes())


def rows(f):
    return list(csv.DictReader(f.read_text('utf-8-sig').splitlines(),delimiter='\t'))


def record_tsv(f,entries):
    temp=io.StringIO()
    out=csv.DictWriter(temp,fieldnames=list(entries[0]),delimiter='\t',lineterminator='\n')
    out.writeheader()
    out.writerows(entries)
    content=temp.getvalue().encode('utf-8-sig')
    save(f,content)
    return sha(content)


def version(i):
    return f'r{i:02d}'


def signature(delta,slot,card,prog):
    d=delta['signatures']
    return d['atlas'].get(card),d[prog].get(str(slot))


@lru_cache(None)
def digest(file):
    return H(file)


def frame(folder,tag,eye,desc):
    f=folder/f'{tag}-eye{eye:02d}.png'
    with Image.open(f) as im:
        a=np.asarray(im.convert('RGBA'))
    x,y,w,h=desc['box']
    assert a.shape==(3*h,4*w,4),f
    z=a.reshape(3,h,4,w,4).transpose(0,2,1,3,4).reshape(12,h,w,4)
    assert [sha(t.tobytes()) for t in z]==desc['sha'],f
    assert np.array_equal(z[10],z[5]) and np.array_equal(z[11],z[2]),f
    return z


def evidence(i,side):
    tag=f'{side}{i:02d}'
    folder=QA/tag
    report=load(folder/'audit.json')
    complete=load(folder/'complete.json')
    run=load(folder/'run.json')
    pack=load(INT/'coverage'/f'{version(i)}-包内核对.json')
    manifest=INT/version(i)/'manifest.json'
    assert pack['base']==scope['base'] and pack['manifest']==H(manifest)
    assert load(manifest)['delta_sha256']==H(manifest.parent/'delta.json')
    assert report['pack']==run['pack']==pack['pack'] and run['delta']==pack['receipt']
    assert complete['exit']==0 and complete['run']==H(folder/'run.json')
    assert report['complete']==H(folder/'complete.json') and not report['review']
    result=folder/'lids/result.json'
    assert complete['receipt']['result.json']==H(result)
    assert load(result)['ok']
    return load(result)['samples'],dict(pack=run['pack'],audit=digest(folder/'audit.json'),
        result=digest(result),manifest=digest(manifest))


def difference(old,new):
    assert old.shape==new.shape
    assert np.array_equal(old[0],new[0])
    err=np.abs(new.astype(np.int16)-old).max(3)
    top=int(err.max())
    if not top:return '同格'
    k,y,x=np.unravel_index(err.argmax(),err.shape)
    area=int(np.any(err>0,axis=0).sum())
    phases=','.join(TIMES[i] for i in range(1,10) if err[i].any())
    return f'{TIMES[k]}@{x},{y} 差{top} 区{area} 相{phases}'


def index_build(integrated,detail):
    root=INT/version(integrated)
    merged=load(root/'delta.json')
    manifest=load(root/'manifest.json')
    assert merged['base']==scope['base']
    for k in ('edits.json','patch.json','project/motion/events/iris.bin'):
        f=(LARGE if k.endswith('.bin') else HERE)/version(detail)/k
        assert manifest['sources'][f'detail/{version(detail)}/{k}']==H(f)
    mine={s for r in load(HERE/version(detail)/'edits.json') for s in r['slots']}
    mine|={r['slot']for r in load(HERE/version(detail)/'checks.json')}
    assert mine=={int(k) for k,v in merged['owners'].items() if 'detail' in v}
    names={r['card']:r['slot'] for r in scope['gallery']+scope['story']}
    anchors=defaultdict(list)
    receipts={}
    for i in range(integrated,0,-1):
        delta=load(INT/version(i)/'delta.json')
        for side in ('gallery','story'):
            if not delta['incremental'][side]:
                continue
            samples,info=evidence(i,side)
            receipts[f'{side}{i:02d}']=info
            for tag,sm in samples.items():
                card=sm['name']
                s=names[card]
                if s not in mine: continue
                prog=Path(sm['shader']).stem
                if signature(merged,s,card,prog)!=signature(delta,s,card,prog):
                    continue
                anchors[side,card,sm['source'],sm['id']].append((i,prog,tag,sm))
    return merged,mine,anchors,receipts


def verify(integrated,detail,check_only=True):
    merged,mine,anchors,receipts=index_build(integrated,detail)
    uses=defaultdict(list)
    for r in rows(QA/'baseline.tsv'):
        slot=int(r['slot'])
        if slot not in mine: continue
        side,card,src,art=r['kind'],r['card'],r['source'],r['picture']
        assert digest(Path(r['folder'])/'result.json')==r['result']
        candidates=anchors[side,card,src,art]
        if not candidates: raise ValueError(('missing sample',side,slot,r['tag'],card))
        uid=r['uid']
        i,prog,tag,sm=max(candidates,key=lambda q:(q[0],str(q[-1].get('uid',''))==uid,
                                                      q[1]==r['shader']))
        uses[slot,side,i,tag].append((r,sm))
    groups=[]
    mode=Counter()
    unchanged=[]
    for (slot,side,i,tag),cfgs in sorted(uses.items()):
        old,sm=cfgs[0]
        card=sm['name']
        folder=Path(old['folder'])
        orig=load(folder/'result.json')['samples'][old['tag']]
        label=f'{side}{i:02d}'
        assert all(old['key']==r['key'] or r['tag']==old['tag'] for r,v in cfgs)
        assert sm['geometry']==orig['geometry'] and sm['open']==orig['open'],(slot,side,tag)
        assert sm['open']==sm['return'] and sm['p17']==sm['r17'] and sm['p68']==sm['r68']
        eyes=sm['eyes']
        assert len(eyes)==int(old['eyes'])==len(orig['eyes'])
        assert sm['owners']==orig['owners']
        numbers=[]
        for j,desc in enumerate(eyes):
            assert desc['box']==orig['eyes'][j]['box']
            a=frame(folder,old['tag'],j+1,orig['eyes'][j])
            b=frame(QA/label/'lids',tag,j+1,desc)
            s=difference(a,b)
            mode[f'{side}_eyes']+=1
            if s!='同格':mode[f'{side}_changed']+=1
            numbers.append(s)
        if all(n=='同格' for n in numbers): unchanged.append((slot,side,tag))
        mode[f'{side}_groups']+=1
        mode[f'{side}_calls']+=len(cfgs)
        entry={'槽位':slot,'入口':side,'调用':' '.join(r['uid'] for r,v in cfgs),
               '原拍摄':old['job']+'/'+old['tag'],'现拍摄':label+'/'+tag,
               '实拍材质':Path(sm['shader']).stem,'责任':' '.join(merged['owners'][str(slot)]),
               '眼数':len(eyes)}
        entry.update({f'眼{n+1}':numbers[n] if n<len(numbers) else '' for n in range(8)})
        groups.append(entry)
    slots={e['槽位'] for e in groups}
    assert slots==mine,sorted(mine-slots)
    assert mode['gallery_calls']==sum(q['slot']in mine for q in scope['gallery'])
    assert mode['story_calls']==sum(q['slot']in mine for q in scope['story'])
    summary=dict(build=version(integrated),detail=version(detail),slots=len(mine),
        counts=dict(mode),compared_with=H(QA/'baseline.tsv'),same=unchanged,
        chart=H(HERE/version(detail)/'checks.json'),receipts=receipts)
    if not check_only:
        prefix=HERE/'evidence'/version(integrated)
        summary['rows']=record_tsv(prefix/'逐眼定相.tsv',groups)
        print('summary',write_json(prefix/'实拍核验.json',summary))
    print('counts',len(mine),dict(mode),'same',unchanged)
    return groups


if __name__=='__main__':
    verify(int(sys.argv[1]),int(sys.argv[2]),'--write' not in sys.argv)
