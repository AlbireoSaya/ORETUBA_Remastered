"""Bind only observations from one isolated engine run to its actual inputs."""
from overlay import *
from collections import Counter
from measure import persist
def run(name,required,final=None):
    assert re.fullmatch('[a-z0-9_-]+',name)
    d=U/name
    assert d.resolve()==d
    logs=['launch.json','result.json','actual.json','godot.log','probe.json']
    a,r,p=[read(d/q)for q in ['actual.json','result.json','probe.json']]
    actual=r['after']
    t=r['terminal']
    assert t['returncode']==0 and t['cleanup_ok'] and t['desktop_closed'] and t['desktop_owned'] and t['desktop_mode']=='private'
    assert not t['timed_out'] and not t['errors'] and not t['observer_errors']
    assert r['source_unchanged'] and not r['errors'] and not p['errors']
    assert a['assets']==ASSET_PIN and a['guard']==sha(S/'工具/十四景运行.py')
    assert 'Dummy' in a['cmd'] and '--audio-driver' in a['cmd']
    assert set(required)<=set(a['case'].split(',')),(name,required,a['case'])
    assert a['baseline']==sha(U/'baseline.json')
    old='pack' in a and 'overlay' not in a
    if old:
        assert final is None and actual==read(U/'baseline.json')['inputs'] and a['pack']==PACK_PIN
        assert '--main-pack' in a['cmd'] and a['cmd'][a['cmd'].index('--main-pack')+1]==str(BASE_PACK)
        assert p['packed'] and Path(a['cwd'])==U/'pack-test'
    else:
        assert a['overlay']['baseline'if 'baseline'in a['overlay']else 'original']==a['baseline']
        want=read(U/'baseline.json')['inputs']|a['overlay']['overlay']
        assert want.items()<=actual.items() and actual.keys()-want.keys()==SIDE
        if final is not None:assert actual==final['source'] and not a['overlay'].get('trial')
    packed='--main-pack' in a['cmd']
    if packed and not old:
        logs.append('pack-read.json')
        assert final is not None and read(d/'pack-read.json')['sha256']==final['pack']
        assert p.get('packed',False) or p['details'].get('binary',False) or p['details']['pack']['project_binary']
    if 'old_tests' in a:
        logs.append('r2-tests.json')
        assert sha(d/'r2-tests.json')==a['old_tests_file'] and read(d/'r2-tests.json')==a['old_tests']
        root=manifest_rows(C/'验证清单.sha256')
        for k,h in a['old_tests'].items():assert root['全量制作/'+k]==h
    if 'navigation' in a['case'].split(','):
        from navigation import EXPECT,REFERENCES
        nav=read(d/'navigation.json')
        assert nav['expected']==EXPECT and nav['approved_examples']==REFERENCES
        assert set(nav['scripts'])=={'tests/probe.gd','gateway/controls.gd','gateway/self_test.gd'}
        logs.append('navigation.json')
        for k,row in nav['scripts'].items():
            f=d/'navigation'/k
            assert f.resolve().is_relative_to(d/'navigation')
            assert a['old_tests'][k]==row['original']==sha(P/k) and sha(f)==row['checked']
            b=f.read_bytes()
            if k=='gateway/self_test.gd':
                approved=json.dumps(EXPECT,separators=(',',':')).encode('ascii')+b'.get(row.id, row.pose_id), row.id]'
                assert b.count(approved)==1
                b=b.replace(approved,b'row.pose_id, row.id]')
            assert b==(P/k).read_bytes()
            logs.append('navigation/'+k)
        u=p['details']['unlocks']
        c=p['details']['controls']
        assert u['ok'] and not u['failures'] and u['masks']==128
        assert c['ok'] and not c['failures'] and c['checks']==222 and len(c['roster']['clicks'])==28
        for k,n in [('portraits',1667),('cg',242)]:
            assert u['navigation'][k]['clickable']==u['navigation'][k]['ids']==n
    for k,h in a['helpers'].items():
        saved=U/'scripts'/(h+Path(k).suffix)
        if old and (d/'used'/k).is_file():
            saved=d/'used'/k
            assert sha(saved)==h
            logs.append('used/'+k)
        assert (saved.is_file() and sha(saved)==h) or ((SD/k).is_file() and sha(SD/k)==h),(name,k,h)
    text=(d/'godot.log').read_text('utf8')
    assert all(q not in text for q in ('SHADER ERROR','Parse Error:','ObjectDB instances leaked','still in use at exit'))
    extra=sorted(x.name for x in d.iterdir() if x.is_file() and x.suffix in {'.jsonl','.rgb','.f32','.mesh','.sha256'} )
    logs+=extra
    if (d/'intermediate').is_dir():
        logs+=['intermediate/index.json']
        if (d/'intermediate'/'target.json').exists() or 'intermediate' in a['case'].split(','):
            logs+=['intermediate/'+x for x in ['target.json','reuse.json','eyes.rgb','landmarks.jsonl','probe.json']]
    for f in ['status-helper.json','status_id.gd','target.json','all-lines.json','event-helper.json','candidate.gd','selection.json','safety-helper.json','safe_probe.gd']:
        if (d/f).is_file() and f not in logs:logs.append(f)
    h={k:sha(d/k) for k in logs}
    return {'run':name,'directory':d.relative_to(R).as_posix(),'window':p.get('window'),'cases':a['case'],'metrics':r['metrics'],
            'packed':packed,'hashes':h,'source':hashlib.sha256(json.dumps(actual,sort_keys=True).encode()).hexdigest()}
def events():
    source=read(U/'baseline.json')['inputs']
    all_rows=read(SRC/'motion/catalog/index.json')['cg']
    expected={k:h for k,h in source.items() if k.startswith(('motion/cg/','routes/eyes/')) or k in {'motion/asset_io.gd','motion/catalog/index.json'}}
    covered=[]
    observations=[]
    total=0
    shapes=Counter()
    images=Counter()
    for n in range(1,6):
        name='events%02d'%n
        d=U/name
        item=run(name,{'event'})
        assert expected.items()<=read(d/'result.json')['after'].items() and item['window']==[1440,1080]
        log=read(d/'probe.json')['details']['event']
        assert not log['failures'] and log['ok'] and log['manifest']==item['hashes']['event.jsonl']
        data=list(lines(d/'event.jsonl'))
        assert log['count']==len(data) and log['begin']==len(covered)+1
        count=0
        for row in data:
            original=all_rows[len(covered)]
            assert not row['failures'] and row['id']==original['id'] and row['sha256']==original['sha256'] and original['eligible']
            assert row['n']==len(covered)+1 and row['exit_rgb']==log['blank']
            key=row['mode']
            shapes[key]+=1
            frames=row['frames']
            assert set(frames)=={'art','first','half','high','low','repeat','second','shut'}
            if key=='static':assert len(set(q['rgb']for q in frames.values()))==1
            else:assert frames['high']['rgb']!=frames['low']['rgb']
            for phase,f in frames.items():
                if f.get('file'):
                    count+=1
                    images[phase]+=1
                    assert (d/f['file']).resolve().parent==d and (d/f['file']).is_file()
            covered.append(row['id'])
        assert log['shots']==count
        total+=count
        item['rows']=len(data)
        item['shots']=count
        observations.append(item)
    assert len(set(covered))==len(all_rows)==len(covered)==242
    assert shapes=={'dynamic':236,'static':6}
    return {'inputs':expected,'runs':observations,'shapes':dict(shapes),'screens':total,'by_phase':dict(images),'count':len(covered)}
if __name__=='__main__':
    if sys.argv[1]=='events':persist('event-base',events())
    else:
        for label in sys.argv[1:]:
            s=run(label,set())
            print(label,s['cases'],s['source'])

