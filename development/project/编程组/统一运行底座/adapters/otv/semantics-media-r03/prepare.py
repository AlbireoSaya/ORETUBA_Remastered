"""Versioned isolated r03 profiles: common U/game, no old private game.

The lawful source consumer uses the frozen r02 control pair in fresh input,
isolating the independent S2907 in-flight edits. Only new SE module/table are
overlaid. The component request is explicitly diagnostic, not a scene entry.
"""
from pathlib import Path
import hashlib,importlib.util,json,shutil,zipfile
HERE=Path(__file__).resolve().parent
A=HERE.parent
if not (A/'profile-r01.json').is_file():
    A=Path(r'E:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组\统一运行底座\adapters\otv')
CACHE=Path(r'D:\E盘暂存\codex借用\临时\unified-semantics-20261114\executor2805\segment-loop-r03\exact-loop-media')
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
def exact(run):
    result=load(HERE/'validate_exact_media_r03.py','otv_r03_media_validator').validate(CACHE)
    (run/'exact-loop-preflight.json').write_text(json.dumps(result,indent=2),'utf-8')
    return result
def prepare_component(fresh_runtime_dir,request):
    run=Path(fresh_runtime_dir);run.mkdir(parents=True,exist_ok=True);exact(run)
    request['reportPath']=(run/'se-loop-component-result.tjs').as_posix()
    return {'request':request,'resourceRoots':{'input':str(run),'testSource':str(HERE),'originalData':str(A/'data'),'seLoopMedia':str(CACHE)},'width':1280,'height':720,'timeoutMs':60000}
def prepare(fresh_runtime_dir,request):
    run=Path(fresh_runtime_dir);run.mkdir(parents=True,exist_ok=True)
    base_path=A/'prepare.py'
    if hashlib.sha256(base_path.read_bytes()).hexdigest()!='a55027964b9f03c499286f805acbffe710e72ab71db30c8f1d1a624c22379349':raise ValueError('r02 preparation byte drift')
    result=load(base_path,'otv_r02_frozen_prepare').prepare(run,request);exact(run)
    for source,dest in [('otv_se_lifecycle_r03.tjs','otv_se_lifecycle.tjs'),('otv_se_loop_profiles_r03.tjs','otv_se_loop_profiles_r03.tjs')]:
        target=run/dest
        if target.exists():raise FileExistsError(target)
        shutil.copy2(HERE/source,target)
    archive=A.parents[1]/'catalog/releases/U1-foundation-r01/small-source.zip'
    if hashlib.sha256((archive.parent/'manifest.json').read_bytes()).hexdigest()!='370d319da5b64273c9fdb6a6bdf1e59596f51fc25f9f24f2990878bc95f2de51':raise ValueError('U1 manifest drift')
    if hashlib.sha256(archive.read_bytes()).hexdigest()!='6a1c4c49772748dc570029e847ccec9e06da1ad32e326e056cf18fea3296cb08':raise ValueError('U1 frozen archive drift')
    baseline=json.loads((archive.parent/'manifest.json').read_text('utf-8'))
    control_names=['otv_entry_state_adapter.tjs','otv_story_choice_consumer.tjs']
    frozen=[]
    with zipfile.ZipFile(archive) as z:
        for name in control_names:
            row=next(x for x in baseline['small_source']['files'] if Path(x['path'])==A/'runtime'/name)
            blob=z.read(row['archive_member'])
            if hashlib.sha256(blob).hexdigest()!=row['sha256']:raise ValueError('frozen r02 control input mismatch')
            with (run/name).open('xb') as out:out.write(blob)
            frozen.append({'name':name,'sha256':row['sha256'],'origin':'unchanged U1 input used in r02'})
    (run/'control-isolation.json').write_text(json.dumps({'schema':'s2905-r03-control-isolation/1','S2907_consumed':False,'files':frozen},indent=2),'utf-8')
    result['resourceRoots']['seLoopMedia']=str(CACHE)
    result['request']['roots']['seLoopMedia']=CACHE.as_posix()
    return result
