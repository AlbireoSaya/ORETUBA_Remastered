"""Read original QA sheets through their versioned indices and compare both
entries for each of the r49 seams requests. Makes no new images."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from evidence import *
def table(v):
    p=T/'qa'/('all'+v+'.tsv')
    assert sha(p.read_bytes())==read(p.with_suffix('.json'))['table']
    return {(int(q['槽位']),q['入口']):q for q in csv.DictReader(p.open(encoding='utf-8-sig'),delimiter='\t') if q['负责人']=='g2'}
def issue_list():
    p=T/'seams/提请核对-r49.tsv'
    a={(int(q['槽位']),int(q['眼序'])):'接缝 r49' for q in csv.DictReader(p.open(encoding='utf-8-sig'),delimiter='\t') if q['负责人']=='g2'}
    assert len(a)==20
    a[670,1]='预审 r45'
    return a
def check(v):
    initial=table('49')
    revised=table(v)
    buf=StringIO()
    writer=csv.writer(buf,delimiter='\t',lineterminator='\n')
    writer.writerow('复查项 槽位 标题 眼序 入口 配置 程序 旧批次 新批次 旧实拍 新实拍 睁眼差像素 8% 17% 32% 50% 68% 80% 89% 95% 闭眼 回68% 回17% 旧文件SHA256 新文件SHA256'.split())
    count=Counter()
    corner={}
    for (n,i),reason in issue_list().items():
        for entry in ['gallery','story']:
            a,b=initial[n,entry],revised[n,entry]
            assert all(a[c]==b[c] for c in ('程序','实拍标签','运行卡','配置'))
            f=lambda d:Shot(Path(d['lids目录']),d['实拍标签'],i)
            s,r=f(a),f(b)
            assert s.box==r.box
            pix=[int(np.any(x!=y,axis=-1).sum()) for x,y in zip(s.frames,r.frames)]
            assert len(pix)==12 and pix[0]==0 and max(pix)>0 and pix[2]==pix[11] and pix[5]==pix[10]
            assert r.frames[2].tobytes()==r.frames[11].tobytes() and r.frames[5].tobytes()==r.frames[10].tobytes()
            path=lambda d:str(Path(d['lids目录'])/(d['实拍标签']+f'-eye{i:02}.png'))
            digest=lambda d:sha(Path(path(d)).read_bytes())
            writer.writerow([reason,n,b['标题'],i,entry,b['配置'],b['程序'],a['批次'],b['批次'],path(a),path(b),*pix,digest(a),digest(b)])
            count[reason]+=1
            if n==670:
                x,y=(153,155) if entry=='gallery' else (146,140)
                corner[entry]={'point':[x,y],'old':s.frames[:,y,x].tolist(),'new':r.frames[:,y,x].tolist()}
    data=buf.getvalue().encode('utf-8-sig')
    emit(OUT/('seams-'+v+'.tsv'),data)
    report={'version':v,'source_counts':count,'sha256':sha(data),'670':corner}
    emit(OUT/('seams-'+v+'.json'),json.dumps(report,ensure_ascii=False,indent=1).encode())
    print(count,sha(data),{k:q['new'][9] for k,q in corner.items()})
def space():
    files=[r for p in sorted(OUT.glob('ntfs-*.json')) for r in read(p)]
    assert len({x['path'] for x in files})==len(files)
    for i in files:
        p=G/i['path']
        assert p.stat().st_nlink==1 and p.stat().st_size==i['length']
        assert sha(p.read_bytes())==i['sha256']==i['sha256_after']
    print('Space',len(files),sum(((x['old']+4095)//4096)*4096 for x in files),sum(x['new'] for x in files))
def binding(v):
    delta,manifest,marker=version(v)
    stage=T/'integration'/('r'+v)/'project'
    for f,h in manifest['files'].items():
        assert sha((stage/f).read_bytes())==h
    root=stage/'motion/events'
    bound=read(root/'lids.json')|read(root/'index.json')['items']
    raw=(root/'folds.bin').read_bytes()
    folder=G/delta['revisions']['eyes']
    guides=read(folder/'guides.json')
    paired=read(P/'integration/paired'/delta['revisions']['paired']/'guides.json')
    assert set(guides).isdisjoint(set(paired)) and set(guides)|set(paired)==set(active)
    found=set()
    spans=[]
    weak=[]
    roles=Counter()
    common=0
    for k,z in (guides|paired).items():
        a=bound[k]['lf_guide']
        o,w=a['offset'],a['bytes']
        b=np.array(z,dtype='<f4')
        count=len(eyes(bound[k]))
        assert count==len(eyes(cards[k])) and len(b)==1040*count and np.all(np.isfinite(b))
        assert 0<=o and o+w<=len(raw) and w==4*len(b)
        assert raw[o:o+w]==b.tobytes() and sha(raw[o:o+w])==a['digest']
        spans.append((o,o+w))
        if k in guides:
            common+=w
            found.add(active[k])
            for who,numbers in base['owners'].items():
                if active[k] in numbers:roles[who]+=count
            for i,x in enumerate(b.reshape(-1,4,65,4),1):
                if x[3,:,3].max()<.001:weak.append((active[k],i))
    spans.sort()
    assert spans[0][0]==0 and spans[-1][1]==len(raw)
    assert all(a[1]==b[0] for a,b in zip(spans,spans[1:]))
    out=dict(version=v,manifest=marker,sources=delta['revisions'],total=len(raw),digest=sha(raw),folds_bytes=common,slots=len(found),cards=len(guides),roles=roles,weak=sorted(weak))
    emit(OUT/('bindings-'+v+'.json'),json.dumps(out,ensure_ascii=False,indent=1).encode())
    print(out)
def asu61(v):
    # The second eye of ASU61 was already accepted as a separate item
    # before the first eye's older copper halo was identified.
    old=table('57');new=table(v)
    a=read(G/'r28/edits.json');b=read(G/'r29/edits.json')
    extra=[x for x in b if x not in a]
    assert len(extra)==1 and extra[0]['slots']==[779] and extra[0]['files']==['basic.gdshader']
    assert 'iris_slot==779 && i==0' in extra[0]['after']
    assert a==[x for x in b if x not in extra]
    records=[]
    for entry in ['gallery','story']:
        q,r=old[779,entry],new[779,entry]
        get=lambda d,i:Shot(Path(d['lids目录']),d['实拍标签'],i)
        a,b=get(q,2),get(r,2)
        assert np.array_equal(a.frames,b.frames)
        second=sha(a.frames.tobytes())
        p,s=get(q,1),get(r,1)
        assert np.array_equal(p.frames[0],s.frames[0])
        delta=np.max(abs(p.frames.astype(int)-s.frames.astype(int)),axis=-1)
        ys,xs=np.where(delta.max(axis=0)>2)
        assert len(xs)>0
        x,y=709-s.bx,420-s.by
        assert s.frames[9,y,x,1]>p.frames[9,y,x,1]
        old_res=abs(float(p.frames[9,y,x,1])-float(p.frames[9,[y-3,y+3],x,1].mean()))
        new_res=abs(float(s.frames[9,y,x,1])-float(s.frames[9,[y-3,y+3],x,1].mean()))
        assert new_res<old_res
        records.append(dict(entry=entry,old=q['批次'],new=r['批次'],box=s.box,affected=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())],point=[x,y],contrast=[old_res,new_res],before=p.frames[:,y,x].tolist(),after=s.frames[:,y,x].tolist(),unchanged_eye02_rgb=second))
    emit(OUT/('asu61-'+v+'.json'),json.dumps(records,ensure_ascii=False,indent=1).encode())
    print([(r['entry'],r['point'],r['before'][9],r['after'][9])for r in records])
if __name__=='__main__':
    v=sys.argv[1]
    binding(v);check(v);space()
    if int(v)>57:asu61(v)