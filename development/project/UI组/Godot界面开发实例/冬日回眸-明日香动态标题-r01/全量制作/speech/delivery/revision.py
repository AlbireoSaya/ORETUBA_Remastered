"""Prepare review materials without changing the only live installation.
Calling this file never signs a version or installs one.
"""
from publish import *
import evidence
def prior(check):
    return {p.relative_to(S).as_posix():sha(p) for p in check}
def pinned(folder,names):
    result={}
    for k in names:
        p=folder/k
        assert p.resolve()==p and p.is_relative_to(S) and p.is_file(),p
        result[p.relative_to(S).as_posix()]=sha(p)
    return result
def plan(stage,labels):
    assert not sys.flags.optimize and guard.app_idle()
    d=U/stage
    p=read(d/'staged.json')
    assert stage==p['tag']==PACKAGE_GROUP
    assert p['source']==project_source(COMBO) and p['pack']==sha(NEXT)
    assert p['prior']==sha(BASE_PACK)==PACK_PIN and p['backup']==verify()['sha256']
    assert 'trial' not in read(U/'overlay.json')
    new=read(U/'overlay.json')['overlay']
    assert project_source(SD/'project')==new
    base=read(U/'baseline.json')['inputs']
    assert (base|new).items()<=p['source'].items() and p['source'].keys()-(base|new).keys()==SIDE
    actual=p['source']
    oldwin={k[8:]:v for k,v in manifest_rows(E/'冻结清单.sha256').items() if k.startswith('Windows/')}
    current=oldwin|{'AsukaMotion.pck':p['pack']}
    assert len(current)==6 and current['AsukaMotion.assets']==ASSET_PIN and current['AsukaMotion.exe']==p['exe']
    runtime={'project/'+k:v for k,v in actual.items()}|{'Windows/'+k:v for k,v in current.items()}
    delta={k:{'before':base.get(k),'after':actual[k]}for k in actual if base.get(k)!=actual[k]}
    assert delta.keys()<=ALLOWED|SIDE|EXTRA
    assert verify()['files']==baseline()
    import cohort
    mapping=cohort.connect(p)
    runs={}
    for label in labels:
        origin=cohort.origin(label,p,mapping)
        runs[label]=dict(evidence.run(label,set(),origin),tested_pack=origin['pack'])
    inputs={k:v for k,v in prior([p for a in ['delivery','tests','project'] for p in (SD/a).rglob('*') if p.is_file() and '__pycache__' not in p.parts]).items()}
    assert not any(k.endswith(('.pck','.exe','.assets','.png','.wav','.ogg')) for k in inputs)
    for k in ['gateway/transit.gd','gateway/loop.gd','bridge/exercise.gd','voice/times.json']:
        inputs.update(pinned(SD,[k]))
    for name in labels:
        rr=read(U/name/'actual.json')
        for k,v in rr['helpers'].items():
            if k.startswith('inspection/') and k.endswith('.gd') and sha(SD/k)==v:
                inputs.update(pinned(SD,[k]))
    assert p['supplements']==supplement_pins()
    inputs.update(pinned(OLD,['原始清单.json','回退文件.zip']+supplements()))
    if mapping and 'second_update' in mapping:
        from eye_release import approved_plan
        assert set(approved_plan()['targets'])<=set(labels)
    saved=M/'候选历史'
    for filename,pin in [('供图保护前-r01.json','84ea0e5cb527d8e850b71aa292fc76b736760d4287a62065fc08a55c9130b3bf'),
                         ('供图保护前-r01.zip','792458f8df01285f87f193563fc9da69deb93dbd0fa048fb4a2eab309983365b')]:
        assert sha(saved/filename)==pin
        inputs.update(pinned(saved,[filename]))
    return runtime,inputs,dict(version=stage,prior=SIG,original_entry=TEXT_PIN,changes=delta,
        bytes=p['bytes'],delta=p['bytes_added'],pck=p['pack'],asset_digest=ASSET_PIN,runs=runs,source_link=mapping,
        helper_root=(U/'scripts').relative_to(R).as_posix(),staged=sha(d/'staged.json'))
def seal(tag,stage,labels,short,full,movies,extras):
    assert re.fullmatch('r03[a-z0-9-]*',tag)
    folder=M/('候选-'+tag)
    assert folder.resolve()==folder and not folder.exists()
    assert all((U/x/'preview.mp4').is_file() for x in [short,full])
    runtime,inputs,details=plan(stage,labels)
    assert details['pck']==sha(NEXT) and sha(PROPOSAL)==sha(U/'入口候选-05.md')
    assert {18,39}=={movies[k]['frames']//60 for k in ('speech','study')}
    for label,key,name in [(short,'speech','口型试演.mp4'),(full,'study','全量试演.mp4')]:
        src=U/label/'preview.mp4'
        assert src.resolve()==src and sha(src)==movies[key]['sha256']
        dest=M/name
        if not dest.exists():os.link(src,dest)
        assert dest.samefile(src) and sha(dest)==movies[key]['sha256']
        inputs.update(pinned(M,[name]))
    from screens import collect
    shots=collect(extras['screen_labels'],details['pck'],tag)
    assert set(extras['screen_labels'].values())<=set(labels)
    inputs.update(pinned(S/shots['root'],shots['images']))
    dump(folder/'画面清单.json',shots)
    for k in SIDE:
        put(folder/'脚本标识'/k,(COMBO/k).read_bytes())
    for x in ['staged.json','inventory.json']:
        put(folder/x,(U/stage/x).read_bytes())
        if details['source_link']:
            put(folder/'差量来源'/x,(U/'build01'/x).read_bytes())
            if 'second_update' in details['source_link']:
                put(folder/'差量来源/build02'/x,(U/'build02'/x).read_bytes())
    if details['source_link'] and 'second_update' in details['source_link']:
        from eye_release import approved_plan,PLAN_PATH
        plan03=approved_plan()
        put(folder/'差量来源'/PLAN_PATH.name,PLAN_PATH.read_bytes())
        for key,fp in plan03['evidence'].items():
            h=U.parent/key
            assert sha(h)==fp
            put(folder/'差量来源/范围'/(fp+h.suffix),h.read_bytes())
    if details['source_link'] and 'third_update' in details['source_link']:
        from patch04 import archive,HOSTS,TRACE
        archive(folder)
        d=U/'retire04'
        extra_files=[*HOSTS,TRACE]
        for entry in read(d/'probe.json')['details']['retire']['fields_trace']:
            name=entry['image']
            assert Path(name).name==name and name.endswith('.png')
            extra_files.append(name)
        assert len(set(extra_files))==13
        for k in extra_files:
            assert (d/k).resolve()==d/k and physical(d/k)
            put(folder/'测量/retire04'/k,(d/k).read_bytes())
    for k,h in extras['reports'].items():
        f=U/k
        assert f.resolve().parent==U/'reports' and f.suffix=='.json' and sha(f)==h
        put(folder/'复核'/f.name,f.read_bytes())
        assert sha(folder/'复核'/f.name)==h
    for label in labels:
        d=U/label
        for f in ['probe.json','result.json','actual.json','godot.log','pack-read.json','movie-check.json','frames.sha256','r2-tests.json','target.json','all-lines.json',
                'intermediate/index.json','intermediate/target.json','intermediate/reuse.json','intermediate/probe.json',
                'navigation.json','navigation/tests/probe.gd','navigation/gateway/self_test.gd','navigation/gateway/controls.gd']:
            if (d/f).exists():put(folder/'测量'/label/f,(d/f).read_bytes())
    put(folder/'当前版本.md.txt',PROPOSAL.read_bytes())
    dump(folder/'影片.json',movies)
    dump(folder/'实测.json',details)
    dump(folder/'补充检查.json',extras)
    put(folder/'运行清单.sha256',manifest(runtime))
    inputs.update(prior([q for q in folder.rglob('*')if q.is_file()]))
    doc=folder/'验证清单.sha256'
    put(doc,manifest(inputs))
    proof=phase(tag,sha(doc),sha(NEXT),sha(folder/'运行清单.sha256'))
    return {k:v for k,v in proof.items() if k not in ['inputs','windows']}
from speech_entry import PROPOSAL
if __name__=='__main__':
    release,input_files,details=plan(sys.argv[1],sys.argv[2:])
    print('Read-only plan',len(release),len(input_files),details['pck'],list(details['runs']))

