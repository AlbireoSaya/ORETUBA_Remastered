"""WINGS-FULL-01 private seat. Only the isolated overlay may be run here."""
from compose import *
from types import SimpleNamespace
sys.modules.setdefault('seat',sys.modules[__name__])
sys.path.insert(0,str(S/'工具'))
import 十四景运行 as guard
assert sha(S/'工具/十四景运行.py')=='71bd298bde930a0516de05b5403f1179a5b9874346136a4927eb9866632181b3'
guard.TEMP=T
guard.HOST=T/'sdk'
guard.PROJECT=PROJ
guard.MUTABLE=set()
launch_private=guard.LAUNCH['run_private_observed']
validate_base=guard.validate_base

def validate(mode):
    assert mode in ['sample','controls','perf','import','movie']
    verify_base()
    assert PROJ.resolve()==PROJ and not (PROJ/'override.cfg').exists()
    current=guard.source()
    inventory=read(T/'composition.json')['inputs']
    assert inventory.items()<=current.items(),'Recompose before launching'
    for k in current.keys()-inventory.keys():
        assert k.startswith('motion/') and k.endswith(('.uid','.import')) and k.rsplit('.',1)[0] in inventory,k
    guard.BASELINE={'project/'+k:v for k,v in current.items()}
    validate_base(mode)
    guard.check(guard.app_idle(),'Existing running study')
guard.validate_base=validate

def launch(cmd,cwd,env,**kw):
    actual=list(cmd)
    out=Path(env['ASUKA_OUTPUT'])
    mode=env['ASUKA_CASE']
    run_at=cwd
    if mode=='import' and env['W14_CASES']=='stage':
        destination=T/'Windows/AsukaMotion.pck'
        assert destination.parent.resolve()==destination.parent and not destination.exists()
        assert not list(destination.parent.glob('*.exe')) and actual[-1]=='--import'
        actual[-1:]=['--export-pack','Windows Desktop',str(destination)]
    if mode!='import':
        idx=actual.index('--script')+1
        assert actual[idx]==str(S/'工具/十四景采样.gd')
        if env['W14_CASES']=='titles':
            env['W14_CASES']='title,at-207'
        else:
            actual[idx]=str(P/'tests/probe.gd')
        if 'archive' in env['W14_CASES'].split(','):
            archive=T/'Windows/AsukaMotion.assets'
            assert read(T/'active-assets.json')['identity']==read(T/'composition.json')['archive']
            assert archive.stat().st_size==read(T/'active-assets.json')['archive_bytes']
            if 'packed' in env['W14_CASES'].split(','):
                pack=T/'Windows/AsukaMotion.pck'
                assert mode=='sample' and physical(pack) and not list(pack.parent.glob('*.exe'))
                assert actual[1:3]==['--path',str(PROJ)]
                run_at=T/'pack-test'
                run_at.mkdir(exist_ok=True)
                assert run_at.resolve()==run_at and not list(run_at.iterdir())
                actual[1:3]=['--path',str(run_at),'--main-pack',str(pack)]
                dump(out/'pack-read.json',dict(sha256=sha(pack),root=str(run_at),standalone=True))
        else:
            env['WINGS_EDITOR_INPUTS']=str(T/'dev-inputs.json')
    assert cwd==PROJ and actual[0]==str(T/'sdk'/guard.ENGINE) and '--audio-driver' in actual and 'Dummy' in actual
    manifest=read(T/'composition.json')
    dump(out/'combined.json',manifest)
    if any(op.startswith('draw:portraits:') for op in env['W14_CASES'].split(',')):
        people=read(PROJ/'motion/catalog/index.json')['portraits']
        import hashlib
        dump(out/'portrait-lock.json',dict(count=len(people),rows=hashlib.sha256(obj(people)).hexdigest(),
            body=(read(T/'active-assets.json').get('body') or read(T/'active-assets.json').get('prefix')) if 'archive' in env['W14_CASES'].split(',') else None,
            trace=sha(P/'tests/coverage.gd'),geometry=sha(P/'actors/geometry.gd')))
    helpers={q.relative_to(P).as_posix():sha(q) for d in ['tests','actors','gateway'] for q in (P/d).glob('*.gd')}
    if 'reference' in env['W14_CASES'].split(','):
        reference=T.parent/'actors/reference.gd'
        assert physical(reference)
        helpers['reference.gd']=sha(reference)
        put(out/'reference.gd.txt',reference.read_bytes())
    if 'delta' in env['W14_CASES'].split(','):
        put(out/'recheck.json',(T/'recheck.json').read_bytes())
    if 'glass_set' in env['W14_CASES'].split(','):
        put(out/'glasses.json',(T/'glasses.json').read_bytes())
    if 'trial' in env['W14_CASES'].split(','):
        put(out/'eye-trial.json',(T/'eye-trial.json').read_bytes())
    if set(env['W14_CASES'].split(','))&{'compare','regression'}:
        put(out/'regression.json',(T/'regression.json').read_bytes())
    if 'speed' in env['W14_CASES'].split(','):
        speed=T.parent/'actors/speed.gd'
        assert physical(speed) and sha(speed)=='150404bfed85a3c4029e09d831eac8968f7118b4c5355e1218ba3bc9e81e4d67'
        helpers['speed.gd']=sha(speed)
        put(out/'speed.gd.txt',speed.read_bytes())
    if 'prefetch' in env['W14_CASES'].split(','):
        helper=T.parent/'actors/prefetch/exercise.gd'
        assert physical(helper)
        helpers['prefetch/exercise.gd']=sha(helper)
        put(out/'exercise.gd.txt',helper.read_bytes())
    dump(out/'helpers.json',helpers)
    dump(out/'actual.json',dict(cmd=actual,case=env['W14_CASES'],guard=sha(S/'工具/十四景运行.py'),
        launcher=sha(Path(__file__)),probe=sha(Path(actual[actual.index('--script')+1])) if mode!='import' else None,composition=sha(T/'composition.json')))
    if mode=='movie':
        from movie import render
        return render(out,lambda:launch_private(actual,cwd,env,**kw))
    if 'movie' in env['W14_CASES'].split(','):
        assert mode=='sample' and env['W14_CASES']=='archive,packed,movie'
        from replay import compare
        return compare(out,lambda:launch_private(actual,run_at,env,**kw))
    return launch_private(actual,run_at,env,**kw)
guard.LAUNCH['run_private_observed']=launch

def run(mode,label,cases='smoke'):
    assert bool(re.fullmatch('[a-z0-9][-a-z0-9_]{0,48}',label))
    if mode=='stage':
        import staging
        staging.before(cases)
        run('import',label,'stage')
        staging.check(label,cases)
        return
    if mode=='movie':
        assert cases=='movie,archive'
    scenes=','.join(map(str,range(15))) if cases=='titles' else ''
    guard.run(SimpleNamespace(mode=mode,label=label,actions=[],capture=False,frames=2340,scenes=scenes,cases=cases,
        timeout=540 if mode=='movie' else 180,verified='',script=''))
    result=read(T/label/'result.json')
    assert result['source_unchanged'] or mode=='import'
    if mode!='import':
        report=read(T/label/'probe.json')
        assert not report.get('errors',[]),report.get('errors')
        if mode=='movie':
            from movie import check
            check(T/label)
        if cases=='archive,packed,movie':
            from replay import audit
            audit(T/label)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['import','sample','controls','perf','stage','movie'])
    parser.add_argument('label')
    parser.add_argument('cases',nargs='?',default='smoke')
    parser.add_argument('--compose',action='store_true')
    a=parser.parse_args()
    assert not (a.mode=='import' and a.cases=='stage')
    if a.compose:assemble()
    run(a.mode,a.label,a.cases)

