"""Reconcile fixed poses by ID, source texture, card, crop and actual shader."""
import argparse
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import inventory as inv
import assemble as a

PREV=b.reuse('frames','6c97320eaaacfb93ecfc10b72b24a869d849c233b3c3694629f7beefa4abb9d5')
# The historical collector reads immutable receipts and signatures using its own
# baseline namespace. Its per-frame validator sees the same unchanged registration.
PREV.b=b.previous
STEPS=PREV.STEPS
QA=b.T/'qa'
QROOT=b.HERE/'coverage'
key_of,equiv=PREV.key_of,PREV.equivalent
digest=PREV.digest
PROGRAM=lambda f: Path(f['shader']).stem


def verify_identity(kind,key,frame):
    PREV.verify_frame(kind,key,frame)
    row=PREV.RECORDS[kind][key]
    expected=[i for i,p in enumerate(b.cards[row['card']]['people']) for _ in p.get('eyes',[])]
    assert expected==frame['owners']
    assert len(frame['eyes'])==len(expected)
    for eye in frame['eyes']:
        cells=eye['sha']
        assert len(cells)==12 and cells[10]==cells[5] and cells[11]==cells[2]
    assert frame['open']!=frame['closed']


def compatible(one,two):
    for key in ['id','name','source','mode','owners','pose_time','geometry','phases_expected']:
        assert one[key]==two[key], (one['name'],key,one[key],two[key])


def consistent(records):
    assert records
    reference=records[0][4]
    for _,_,_,_,other in records[1:]:
        compatible(reference,other)
        assert all(other[step]==reference[step] for step in STEPS),('divergent repeated configuration',records[0][:4])
    return records


@lru_cache(None)
def new_session(label,kind,pack,delta):
    path=QA/label
    audit=b.load(path/'audit.json')
    assert audit['label']==label and audit['pack']==pack and not audit['review']
    run=b.load(path/'run.json')
    assert run['label']==label and run['delta']==delta and run['kind']==kind
    assert digest(QA/'spec'/(label+'.json'))==run['witness']
    assert digest(path/'probe.gd')==run['probe']
    shots=PREV.samples(path,audit['complete'],pack)
    assert len(shots)==len(audit['records'])
    entries=[]
    for key, record in audit['records'].items():
        frame=shots[record['tag']]
        assert frame.get('uid',frame['id'])==key
        verify_identity(kind,key,frame)
        entries.append((key,record['tag'],frame))
    return entries, dict(pack=pack,complete=audit['complete'],audit=digest(path/'audit.json'))


@lru_cache(None)
def historical(kind):
    index=PREV.checked(PREV.OLD/(kind+'07.json'),PREV.PRIOR[kind])
    inherited=PREV.prior_shots(kind)
    _, last, jobs=PREV.candidates('r05',kind)
    assert b.prior['timing']['base_pck']==b.load(PREV.OUT/'release/blink04/delta.json')['pck']
    result={}
    for k,(job,key,frame) in inherited.items():
        item=index['records'][key]
        assert item['job']==job
        tag=item['tag']
        verify_identity(kind,key,frame)
        result[k]=[('eyelids07',job,key,tag,frame)]
    for k,arr in last.items():
        result[k]=consistent(arr)
        for _,_,key,_,frame in arr:
            verify_identity(kind,key,frame)
    assert len(result)==(189 if kind=='gallery' else 92)
    return result


def base_shots(kind,wanted):
    result=historical(kind).copy()
    jobs={}
    for path in sorted(QA.glob(kind+'00*/audit.json')):
        if not (wanted-result.keys()):
            break
        label=path.parent.name
        shots,proof=new_session(label,kind,b.PIN,None)
        for key,tag,frame in shots:
            k=equiv(kind,key)
            if k not in wanted or k in result:
                continue
            result[k]=[('blink05',label,key,tag,frame)]
            jobs[label]=proof
    missing=wanted-result.keys()
    if missing:
        raise ValueError('Missing same-configuration baseline: '+str(sorted(missing)[:4]))
    return {k:result[k] for k in wanted}, jobs


@lru_cache(None)
def chain(version):
    lineage=[]
    while version!='blink05':
        meta, info=a.read(version,False)
        pin=digest(b.HERE/version/'manifest.json')
        label='sweep'+version[1:]
        path=b.T/'release'/label/'delta.json'
        receipt=b.load(path)
        assert receipt['label']==label and receipt['manifest']==pin and receipt['base']==b.PIN
        assert receipt['integration_delta']==meta['delta_sha256'] and receipt['items']==887
        assert receipt['overlay'].keys()==meta['files'].keys() and receipt['added']==0
        assert receipt['modes']=={'gallery':b.meta['gallery'],'story':b.meta['story']}
        lineage.append((version,info,digest(path),receipt['pck']))
        previous=info['previous']
        if previous=='blink05':
            assert info['previous_manifest']==b.OLD_MANIFEST
        else:
            assert a.release(previous)<version and digest(b.HERE/previous/'manifest.json')==info['previous_manifest']
        version=previous
    return lineage


def candidate_shots(kind,version):
    records={}
    jobs={}
    stages=chain(version)
    for rev,delta,receipt,pack in reversed(stages):
        covered={equiv(kind,key_of(kind,r)) for r in delta['incremental'][kind]}
        if not covered:
            continue
        updates=defaultdict(list)
        prefix=kind+rev[1:]
        for path in sorted(QA.glob(prefix+'*/audit.json')):
            label=path.parent.name
            assert re.fullmatch(prefix+'[a-z0-9]*',label)
            shots,proof=new_session(label,kind,pack,receipt)
            for key,tag,frame in shots:
                k=equiv(kind,key)
                assert k in covered,(label,key,'unexpected configuration')
                updates[k].append((rev,label,key,tag,frame))
            jobs[label]=proof
        assert covered==updates.keys(), (prefix,'missing or additional configurations',covered^updates.keys())
        for k,arr in updates.items():
            records[k]=consistent(arr)
    needed={equiv(kind,key_of(kind,row)) for row in stages[0][1][kind]}
    assert needed<=records.keys()
    return records,jobs


def select(records,key,pg=None):
    choices=sorted(records,key=lambda r:(pg is not None and PROGRAM(r[4])!=pg,r[2]!=key,r[1],r[2]))
    return choices[0]


def compare(kind,key,before,after):
    ver,job,actual,tag,current=select(after,key)
    origin,ref,uid,oldtag,old=select(before,key,PROGRAM(current))
    compatible(old,current)
    assert old['open']==current['open']==current['return']==old['return'], (job,tag,'open/reopen drift')
    changes=[step for step in STEPS if old[step]!=current[step]]
    changed_eyes=[]
    same_boxes=True
    for i,(first,last) in enumerate(zip(old['eyes'],current['eyes'],strict=True),1):
        if first['box']!=last['box']:
            same_boxes=False
            continue
        assert first['sha'][0]==last['sha'][0],(job,tag,i,'open eye drift')
        if first['sha']!=last['sha']:
            changed_eyes.append(i)
    if same_boxes:
        assert not changed_eyes or changes
    return dict(version=ver,job=job,tag=tag,actual=actual,reused=actual!=key,program=PROGRAM(current),
                ref_version=origin,ref_job=ref,ref_key=uid,ref_tag=oldtag,ref_program=PROGRAM(old),
                changed=changes,changed_eyes=changed_eyes,same_boxes=same_boxes,
                same_shader=PROGRAM(old)==PROGRAM(current),open_sha=old['open'])


def count(kind,version,full):
    delta=chain(version)[0][1]
    rows=(b.grows if kind=='gallery' else sorted(b.srows,key=lambda x:x['use_id'])) if full else delta[kind]
    required={equiv(kind,key_of(kind,row)) for row in rows}
    before,origins=base_shots(kind,required)
    current,jobs=candidate_shots(kind,version)
    scoped={key_of(kind,row) for row in delta[kind]}
    table={}
    unique={}
    references=set()
    for row in rows:
        key=key_of(kind,row)
        k=equiv(kind,key)
        if key in scoped:
            assert k in current
        if k in current:
            verdict=compare(kind,key,before[k],current[k])
            if key not in scoped: # A reverted edit must return to its baseline.
                assert not verdict['changed'], (kind,key,verdict)
            unique[k]=bool(verdict['changed'])
            references.update((v[1],v[2]) for v in current[k])
        else:
            ver,job,uid,tag,frame=select(before[k],key)
            verdict=dict(ref_version=ver,ref_job=job,ref_key=uid,ref_tag=tag,ref_program=PROGRAM(frame))
        table[key]=dict(scope=key in scoped,slot=row['slot'],eyes=row['eyes'],**verdict)
    stats=dict(total=len(table),configurations=len(required),code_or_atlas=len(scoped),
               fixed_samples=len(references),sampled_configurations=len(unique),
               sampled_entries=sum('job' in t for t in table.values()),
               same_config_reuse=sum(t.get('reused',False) for t in table.values()),
               changed_configurations=sum(unique.values()),changed_entries=sum(bool(t.get('changed')) for t in table.values()),
               equal_in_scope=sum(t['scope'] and not t.get('changed') for t in table.values()),
               preserved_by_signatures=sum('job' not in t for t in table.values()))
    return table,stats,jobs|origins


def status(item):
    if item.get('changed'):
        return '定相实拍有变化'
    if 'job' in item:
        return '定相实拍相同'
    return '保留原处理'


def run(version,emit,full=False):
    meta,delta=a.read(version)
    label='sweep'+version[1:]
    root=b.T/'release'/label
    pack=chain(version)[0][3]
    assert digest(root/'Wingless.pck')==pack
    report=dict(version=version,pack=pack,manifest=digest(b.HERE/version/'manifest.json'),
                previous=b.PIN,release_delta=digest(root/'delta.json'),jobs={})
    rows=[['类别','槽位','鉴赏标题','原标签','剧情调用','卡','原图摘要','裁幅','眼数','本轮局部修改范围',
           '相对blink05','变化时刻','变化眼序','眼框一致','基线证据版本','基线批次','基线标签','基线材质',
           '本轮证据版本','本轮批次','本轮标签','本轮实采调用','本轮同配置复用','本轮材质','睁眼与完全回睁摘要']]
    for kind in ('gallery','story'):
        records,stats,jobs=count(kind,version,full)
        report[kind]=stats
        report['jobs'].update(jobs)
        for key,it in records.items():
            s=it['slot']
            link=b.gallery[key] if kind=='gallery' else b.story[key]
            title=b.mapping[s]
            rows.append(['鉴赏' if kind=='gallery' else '剧情',s,title['title'],title['row']['label'],
                         '' if kind=='gallery' else key,link['id'],
                         link['image']['sha256'] if kind=='gallery' else link['sha'],inv.text(link['rect']),
                         it['eyes'],int(it['scope']),status(it),inv.text(it.get('changed',[])),
                         inv.text(it.get('changed_eyes',[])),int(it['same_boxes']) if 'job' in it else '',
                         it['ref_version'],it['ref_job'],it['ref_tag'],it['ref_program'],
                         it.get('version',''),it.get('job',''),it.get('tag',''),it.get('actual','') if kind=='story' else '',
                         int(it['reused']) if 'job' in it else '',it.get('program',''),it.get('open_sha','')])
    tag=version+('-全量定相' if full else '-定相变化')
    content=b.tsv(rows)
    report['table_sha256']=b.sha(content)
    b.save(QROOT/(tag+'.tsv'),content,emit)
    b.save(QROOT/(tag+'.json'),b.pack(report),emit)
    print(tag,b.sha(b.pack(report)))
    for kind in ('gallery','story'):
        print(kind,report[kind])
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',type=a.release)
    parser.add_argument('--emit',action='store_true')
    parser.add_argument('--full',action='store_true')
    run(**vars(parser.parse_args()))
