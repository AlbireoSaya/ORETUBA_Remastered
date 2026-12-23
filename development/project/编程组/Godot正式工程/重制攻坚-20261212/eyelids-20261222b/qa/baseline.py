"""Bind each blink05 gallery and story item to its last matching fixed-phase Windows sample."""
from pathlib import Path
import sys,csv,io,json,hashlib,collections,functools,re
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from spec import read,sha,checked,E,D,N,ROOT,T,W,ALL,P0
from win_e import exact
OLD=ROOT/'临时/Wingless-Eyelids-20261221/qa'
MID=ROOT/'临时/Wingless-Eyelids-20261222/qa'
COVER=D/'eyelids-20261222/integration/coverage'
FOLDERS={'07':OLD,'blink':MID,'sweep':W}
ORDER=['open','p08','p17','p32','half','p68','p80','p89','p95','closed','r68','r17','return']
def publish(p,raw):
    exact(p.parent,W)
    if p.exists():assert exact(p,W).read_bytes()==raw,p
    else:
        with p.open('xb') as f:f.write(raw)
    return sha(p)
def table(p,rows):
    buf=io.StringIO(newline='')
    wr=csv.DictWriter(buf,fieldnames=list(rows[0]),delimiter='\t',lineterminator='\n')
    wr.writeheader();wr.writerows(rows)
    return publish(p,buf.getvalue().encode('utf-8-sig'))
def ident(entry):
    assert set(entry)=={'id','mode','rect','request','sha','size'}
    return json.dumps({k:v for k,v in entry.items() if k!='request'},sort_keys=True)
@functools.lru_cache(None)
def collect(family,job):
    assert re.fullmatch('[a-z][a-z0-9_-]{0,37}',job)
    root=FOLDERS[family]/job
    receipt=read(root/'complete.json')
    run=read(root/'run.json',receipt['run'])
    assert receipt['exit']==0 and sha(root/'probe.gd')==run['probe']
    folder=root/run['case']
    assert run['label']==job and run['case']=='lids'
    for file,pin in receipt['receipt'].items():
        assert Path(file).name==file and sha(folder/file)==pin
    result=read(folder/'result.json')
    seat=read(folder/'seat.json')
    assert result['all_ages'] and result['profile']=='cleared' and result['ok'] and not result['errors'] and all(result['checks'].values())
    assert result['pin']==run['pack'] and seat['terminal']['desktop_mode']=='private'
    assert not seat['faults'] and seat['terminal']['cleanup_ok'] and not seat['terminal']['timed_out']
    proof={'receipt':sha(root/'complete.json'),'pack':run['pack'],'result':receipt['receipt']['result.json']}
    return result['samples'],proof
def assemble(extra,complete=True):
    census=read(N/'integration/baseline.json',ALL)
    assert census['base']==P0
    links=read(E/'integration/r07/project/motion/events/links.json','f1fa52d3c575421c297f0bcd142a46e5f5154763f38b493a62c5fa428a8493b6')
    lookup={r['slot']:r['row']['id'] for r in read(E/'integration/map.json','d56b620a297fdb25980a957f66ebe9ca20d092efcc745c9e1123550e1975d7c2')}
    registry=read(COVER/'r04-定相核对.json','f462dcc0d532cb039cfedc2665e8f7425ba1717bd859dea9136bfb8724f6fede')
    prev=checked(COVER/'r04-定相核对.tsv',registry['table_sha256'])
    g,s={},{}
    receipts={}
    def binding(family,job,tag,key,proof=None):
        values,pins=collect(family,job)
        if proof:assert proof['pack']==pins['pack'] and (proof.get('receipt') or proof.get('complete'))==pins['receipt'],job
        if family=='sweep':assert pins['pack']==P0
        receipts[family+'/'+job]=pins
        sample=values[tag]
        assert str(sample.get('uid',sample['id']))==key,(job,tag,key)
        assert sample['mode']=='motion' and sample['open']==sample['return'] and sample['motion_changes']
        assert [v[0] for v in sample['phases_expected']]==ORDER
        return (family,job,tag,key)
    for name,pin in [('gallery','ac1e7d86b1e82e8a00313b62ad04819520a188e80ba0acc7f25f51f9fd568c5a'),
                     ('story','65830b048fbd662658cf660be10bd7abd34c2e5c78f233e18aad3f55a7a65079')]:
        data=read(OLD/(name+'07.json'),pin)
        for key,meta in data['records'].items():
            x=binding('07',meta['job'],meta['tag'],key,data['jobs'][meta['job']])
            (g if name=='gallery' else s)[key]=x
    with prev.open(encoding='utf-8-sig',newline='') as stream:
        for r in csv.DictReader(stream,delimiter='\t'):
            job=r['实拍目录'];tag=r['实拍标签'];uid=r['剧情编号'];pic=r['取样图ID']
            point=binding('blink',job,tag,r['实际剧情样本'] or pic,registry['jobs'][job])
            if uid:s[uid]=point
            else:g[pic]=point
    by_entry={}
    for k,x in s.items():by_entry[ident(links['story'][k])]=x
    for job in extra:
        assert re.fullmatch(r'story00[a-z][0-9]?',job)
        spec=read(W/'spec'/(job+'.json'))
        assert sha(W/'spec'/(job+'.json'))==read(W/job/'run.json')['witness']
        assert not read(W/job/'audit.json')['review']
        for k,v in spec['story'].items():
            assert links['story'][k]==v['entry']
            sign=ident(v['entry'])
            assert sign not in by_entry,k
            x=binding('sweep',job,v['tag'],k)
            by_entry[sign]=x
            for source in [k]+v['aliases']:
                assert source not in s and ident(links['story'][source])==sign,source
                s[source]=x
    rows=[];missing=[]
    for kind in ['gallery','story']:
        for r in census[kind]:
            slot=r['slot'];pic=lookup[slot];uid=str(r.get('use_id',''))
            if uid:
                sig=ident(links['story'][uid])
                point=s.get(uid,by_entry.get(sig))
                if not point:missing.append(r);continue
                assert ident(links['story'][point[3]])==sig
            else:
                assert r['picture_id']==pic
                point=g[pic]
            family,job,tag,key=point
            sample=collect(family,job)[0][tag]
            assert sample['id']==pic and sample['name']==r['card'] and len(sample['eyes'])==r['eyes'],(slot,key,tag)
            assert sample['source']==(r['sha'] if uid else links['gallery'][pic]['image']['sha256'])
            shader=Path(sample['shader']).stem
            assert shader in r['programs'],(kind,slot,shader,r['programs'])
            assert re.fullmatch('[A-Za-z0-9_-]+',tag)
            folder=FOLDERS[family]/job/'lids'
            for i,eye in enumerate(sample['eyes'],1):
                assert eye['changed'] and len(eye['sha'])==12 and exact(folder/(tag+f'-eye{i:02}.png')).is_file()
            rows.append(dict(kind=kind,slot=slot,uid=uid,key=key,family=family,job=job,tag=tag,eyes=r['eyes'],shader=shader,
                card=r['card'],source=sample['source'],picture=pic,folder=str(folder),**receipts[family+'/'+job]))
    assert sum(x['kind']=='gallery' for x in rows)==189
    assert len(rows)+len(missing)==556
    if complete:
        assert not missing and len(by_entry)==197
    label='baseline' if complete else 'baseline_prior'
    pin=table(W/(label+'.tsv'),rows)
    summary=dict(pack=P0,table=pin,jobs=receipts,counts=dict(collections.Counter((r['kind']+'-'+r['family']) for r in rows)),
        story_configurations=len(by_entry),missing_story=missing)
    digest=publish(W/(label+'.json'),(json.dumps(summary,ensure_ascii=False,indent=1)+'\n').encode())
    print(label,pin,digest,summary['counts'],len(by_entry),len(missing))
if __name__=='__main__':assemble(sys.argv[1:],bool(sys.argv[1:]))
