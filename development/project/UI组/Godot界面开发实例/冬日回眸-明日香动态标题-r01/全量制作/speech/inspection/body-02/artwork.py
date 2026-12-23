"""Reconstruct the corrected close-up groups from signed rows and original pixel content."""
import io
import itertools
import json
from collections import defaultdict
from build import ALLOWED,ARMS,DST,ID,INPUT,PIN,ROOT,build
from measure import S,read,roster,sha
from sight_plan import key
from audit_families import silhouette
from PIL import Image
import numpy as np

CANDIDATE='a8e81cce34ebbdec619d80788c7b584669a84132e3841e3eeab0bb169fe9be02'
OLD='67a4aa90f2f82266365d1715f5400e32731a29fe50ab40da5f9a99dcf4576a61'


def collect():
    rows,profiles,saved=roster()
    base=ROOT/'body/final-receipt.json'
    assert sha(base)==OLD and read(base)['slot']==PIN
    assert sha(DST/'slot.gd')==CANDIDATE
    old,new=build()
    assert (DST/'slot.gd').read_text('utf8')==new
    assert (DST/'slot.gd.diff').read_text('utf8').count('\n-')==0
    fields=['actor_id','outfit','camera','pose_id']
    def groups(correct):
        by=defaultdict(list)
        for k,row in rows.items():
            entry=list(key(row))
            if correct and k in ARMS:entry[-1]=ARMS[k][0]
            by[tuple(entry)].append(k)
        return {tuple(sorted(pair)) for ids in by.values() for pair in itertools.combinations(ids,2)}
    physical,menu=groups(False),groups(True)
    cuts,_=silhouette(rows)
    assert len(physical)==5424 and len(cuts)==91 and len(physical-menu)==16
    assert (physical-menu)<=cuts and len(menu-physical)==14
    approved={tuple(sorted([ID+k,ID+n])) for k,items in ALLOWED.items() for n in items}
    mapping=S/'project/motion/asset_map.json'
    assert sha(mapping)==saved['project/motion/asset_map.json']
    pack=read(mapping)
    images={}
    def get(k):
        if k not in images:
            r=rows[k]
            digest=r['sha256']
            assert r['file']==f'res://motion/assets/{digest}.blob'
            assert (digest in new)==any(k in pair for pair in approved)
            meta=pack['items'][r['file']]
            assert meta[2:4]==r['size']==[2560,1440] and not meta[4] and k in meta[5]
            source.seek(meta[0])
            blob=source.read(meta[1])
            assert sha(blob)==digest
            with Image.open(io.BytesIO(blob)) as im:
                assert im.mode=='RGBA' and im.size==(2560,1440)
                images[k]=np.asarray(im)
        return images[k]
    def view_box(k):
        f=profiles[k]['facial']
        boxes=[eye.get(q,[])for eye in f.get('eyes',[]) for q in ('rect','brow')]+[f.get('mouth',{}).get('rect',[])]
        raw=np.array([q for q in boxes if len(q)==4],float)
        pad=np.clip((profiles[k]['body']['neck'][1]-profiles[k]['body']['head'][1])*.14,6,40)
        return np.r_[raw[:,:2].min(0)-pad,(raw[:,:2]+raw[:,2:]).max(0)+pad]
    def screen(body,field):
        return (np.asarray(body[field])-body['pivot'])*body['scale']+np.array([720,1081])
    def name(k):
        return k.removeprefix(ID)
    samples={}
    with (S/'Windows/AsukaMotion.assets').open('rb') as source:
        assert source.read(8)==b'AWINGS01' and source.read(32).hex()==pack['identity']
        for pair in sorted(menu-physical):
            fixed,peer=sorted(pair,key=lambda k:k not in ARMS)
            b=profiles[fixed]['body']
            p=profiles[peer]['body']
            assert set(p)==set(b) and profiles[fixed]['actor']==profiles[peer]['actor']
            assert rows[fixed]['camera']==rows[peer]['camera']=='特写'
            assert ARMS[fixed][0]==rows[peer]['pose_id']
            assert not (rows[fixed]['pose_id']==rows[peer]['pose_id'])
            diffs=sorted(q for q in b if p[q]!=b[q])
            delta={q:round(float(np.linalg.norm(screen(b,q)-screen(p,q))),8)for q in ('neck','head')}
            assert (pair in approved)==(not diffs)==(max(delta.values())==0)
            if diffs:assert set(diffs)=={'cloth','hair','head','neck','scale','shoulders','waist'}
            a=get(fixed)
            c=get(peer)
            assert np.array_equal(a[-180:],c[-180:])
            result=dict(issued=[fixed,peer],sha256=[rows[k]['sha256']for k in (fixed,peer)],
                        different=diffs,offset_px=delta,lower_180_rgba=sha(a[-180:].tobytes()),expression=not diffs)
            if not diffs:
                x,y=view_box(fixed),view_box(peer)
                rect=np.r_[np.minimum(x[:2],y[:2]),np.maximum(x[2:],y[2:])]
                changed=np.max(np.abs(a.astype('i2')-c),axis=2)
                yy,xx=np.nonzero(changed>=48)
                def weak_margin(r):
                    cx,cy=(r[:2]+r[2:])*.5
                    rx,ry=(r[2:]-r[:2])*.5
                    dist=np.maximum(abs(xx+.5-cx)/rx,abs(yy+.5-cy)/ry)
                    return [int((dist>=1).sum()),int((dist>.91).sum())]
                counts=weak_margin(rect)
                revised=weak_margin(rect-[48,0,0,0])
                assert revised==[0,0]
                assert changed[804:].max()==0
                result.update(strong=len(yy),edge_before=counts,edge_after=revised,register=rect.tolist(),
                              body_sha256=sha(json.dumps(b,sort_keys=True).encode()))
            samples[name(fixed)+'-'+name(peer)]=result
            del images[peer]
    assert len(samples)==14 and len(approved)==5
    return dict(base=PIN,candidate=CANDIDATE,rows=len(rows),fields=fields,old_pairs=len(physical),
                classified_cuts=len(cuts),detached=len(physical-menu),menu_pairs=len(menu),
                new_pairs=len(menu-physical),approved=len(approved),eligibility=len(physical-cuts)+len(approved),
                samples=samples,old_cuts=sorted(map(list,cuts)))


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions are required')
    print(json.dumps(collect(),sort_keys=True,ensure_ascii=False))
