"""Re-open the camera sheets and compare the literal RGBA grids against their original receipts."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import *
from collections import Counter
from io import StringIO

@lru_cache(None)
def version(v):
    d=P/'integration'/('r'+v)
    bits=(d/'delta.json').read_bytes()
    m=read(d/'manifest.json')
    assert m['delta_sha256']==sha(bits) and m['base']==base['base']
    a=json.loads(bits)
    for path,h in m['sources'].items():
        if path.startswith('eyes/'):
            assert sha((P/path).read_bytes())==h
    return a,m,sha((d/'manifest.json').read_bytes())

def emit(path,data):
    if path.is_file():
        assert data==path.read_bytes()
    else:
        with path.open('xb') as f:f.write(data)

def verify(v):
    label='all'+v
    official=read(T/'qa'/(label+'.json'))
    table=T/'qa'/(label+'.tsv')
    assert not official['missing'] and sha(table.read_bytes())==official['table']
    final,manifest,digest=version(v)
    assert official['versions']['rev'+v]['manifest']==digest
    assert official['pck']==official['versions']['rev'+v]['pack']
    rows=[r for r in csv.DictReader(table.open(encoding='utf-8-sig'),delimiter='\t') if r['负责人']=='g2']
    expected={c['config']:c for c in cfg if c['owner']=='g2' and c['mode']=='motion'}
    assert {r['配置'] for r in rows}==set(expected)
    data=[]
    configs=set()
    rx=[]
    for r in rows:
        batch=r['版本']
        old,source,h=version(batch[3:])
        assert h==official['versions'][batch]['manifest']
        key=r['运行卡']
        slot=r['槽位']
        entry=expected[r['配置']]
        shader=r['程序']
        assert key==entry['card'] and active[key]==int(slot)==entry['slot']
        assert old['signatures'][slot]==final['signatures'][slot],(v,slot,batch)
        folder=Path(r['lids目录'])
        tag=r['实拍标签']
        take=receipt(folder)[tag]
        assert take['name']==key and take['source']==entry['sha']
        assert take['shader'].endswith('/'+shader+'.gdshader') and shader in entry['programs']
        assert int(r['眼数'])==len(take['eyes'])==entry['eyes']==len(eyes(cards[key]))
        assert take['open']==take['return']!=take['closed']
        assert take['p68']==take['r68'] and take['p17']==take['r17']
        assert len(take['phases_expected'])-1==int(r['格数'])==12
        for i,eye in enumerate(take['eyes'],1):
            configs.add((key,i))
            x,y,w,h=eye['box']
            pic=folder/(tag+f'-eye{i:02}.png')
            with Image.open(pic) as image:
                assert image.size==(4*w,3*h)
                rgba=np.asarray(image.convert('RGBA')).reshape(3,h,4,w,4).transpose(0,2,1,3,4).reshape(12,h,w,4)
            checks=[sha(f.tobytes()) for f in rgba]
            assert eye['changed'] and checks==eye['sha'] and checks[2]==checks[11] and checks[5]==checks[10] and checks[0]!=checks[9]
            moves=[np.any(frame!=rgba[0],axis=2).sum() for frame in rgba[1:10]]
            rx.append(moves)
            data.append([r['配置'],slot,i,r['入口'],r['适用位置'],shader,key,batch,r['批次'],r['继承依据'],x,y,w,h,sha(pic.read_bytes()),len(set(checks)),min(moves),pic])
    assert configs=={(k,i+1) for k,n in active.items() if n in base['owners']['g2'] for i in range(len(eyes(cards[k])))}
    buf=StringIO()
    writer=csv.writer(buf,delimiter='\t',lineterminator='\n')
    writer.writerow('配置 槽位 眼 入口 适用位置 程序 运行卡 版本 批次 继承依据 左 上 宽 高 SHA256 实拍图像数 最少变化像素 实拍路径'.split())
    writer.writerows(data)
    out=buf.getvalue().encode('utf-8-sig')
    emit(OUT/('samples-'+v+'.tsv'),out)
    summary=dict(integration=v,pack=official['pck'],manifest=digest,version=final['revisions']['eyes'],origin=official['table'],index=sha(out),entries=Counter(r['入口'] for r in rows),sheets_by_source=Counter(a[9] for a in data),programs=Counter(r['程序'] for r in rows),slots=len(set(r['槽位'] for r in rows)),cards=len(set(r['运行卡'] for r in rows)),eyes=len(configs),sheets=len(data),grids=len(data)*12,least_change=np.min(rx,axis=0).tolist(),different_count=Counter(int(a[15]) for a in data))
    emit(OUT/('samples-'+v+'.json'),json.dumps(summary,indent=1,ensure_ascii=False).encode())
    print(summary)
if __name__=='__main__':verify(sys.argv[1])