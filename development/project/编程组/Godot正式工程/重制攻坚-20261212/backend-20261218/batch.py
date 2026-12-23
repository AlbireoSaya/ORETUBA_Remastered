"""Run original regressions, or a continuous play/save/load/log/map/advance trip on the private desktop."""
from pathlib import Path
import importlib.util, json, sys, traceback, re, shutil, statistics
from release import HERE, ROOT, WORK, digest
BASE = HERE.parent/'backend-20261216'
sys.path.insert(0,str(ROOT/'临时/翼重制攻坚-20261212/display1440-r02'))
import verify_private as engine
sys.path.insert(0,str(HERE.parent/'agent-checks'))
from desktop import private

def module(path):
    spec = importlib.util.spec_from_file_location(path.stem,path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def emit(path,data):
    with path.open('x',encoding='utf8') as out:
        json.dump(data,out,indent=2,ensure_ascii=False)

def measure(v, folder):
    log=v.events(folder)
    def row(name):return v.find(log,name)
    assert row('cadence')['at']=='s01_02a.sob/line-95' and row('further')['at']=='s01_02a.sob/line-105'
    assert row('log')['yes'] and row('flow')['confirm']
    assert row('load14')['at'].endswith('/line-14') and row('log14')['at'].endswith('/line-14')
    from PIL import Image,ImageStat
    def stable(name):
        state=json.loads((folder/(name+'.json')).read_bytes())
        stage=state['ot_approx_stage']
        noise=state['background']['args']['ot_approx_bg_effects']['task']
        assert noise.pop('elapsed_ms')>=0 and noise['kind']=='noise' and noise['duration_ms']==-1
        assert noise['amount']==(128 if row(name)['at'].endswith('-83') else 96)
        # Swap receipts describe the path taken. The displayed pages,
        # clock counters, live transitions and planes must still match.
        stage.pop('clock_ms')
        stage['transition'].pop('swaps')
        return state
    def grid(name):
        img=v.crop(folder,name).resize((40,15), Image.Resampling.BOX)
        assert min(ImageStat.Stat(img).stddev)>25
        return img
    errors={}
    for origin,others in [('beforeSaveLoad',['load83','load83b']),('normal95',['load95','log95','flow95'])]:
        for name in others:
            assert row(name)['at']==row(origin)['at'] and row(name)['text']==row(origin)['text'] and row(name)['visible']
            assert stable(origin)==stable(name), (origin,name)
            err=v.score(grid(origin),grid(name))
            errors[name]=err
            assert err<3, (origin,name,err)
    data=row('cadence')['us']
    assert len(data)==48 and min(data)>0
    return {'noise_grid_mae':errors,'io_ms':{x:row(x)['us']/1000 for x in ['save','load','save2','load2']},
            'frame_ms':{'median':statistics.median(data)/1000,'p95':sorted(data)[45]/1000,'max':max(data)/1000},
            'ms':row('further')['ms']}

def inside(rev,name,cases,folder):
    desktop=private()
    assert desktop.startswith('d77_private_')
    v=module(BASE/'verify.py')
    expected=json.loads((HERE/(rev+'.json')).read_bytes())['delta']['pck']
    assert digest(WORK/rev/'Wingless.pck')==expected
    report={'sha256':expected,'i9':v.baseline(),'desktop':desktop,'results':{}}
    for case in cases:
        runner=module(BASE/'run.py')
        label=rev+'-'+name+'-'+case
        trip=case=='trip'
        if trip:
            template=(BASE/'probe.gd').read_text('utf8')
            assert template.count('await save_rewind()')==1
            runner.HERE=folder
            (folder/'probe.gd').open('x',encoding='utf8',newline='\n').write(template.replace('await save_rewind()','await trial()')+(HERE/'full_path.gd').read_text('utf8'))
        runner.run(rev,'saveload' if trip else case,label)
        actual=WORK/label
        res=v.verify(actual,expected)
        if trip:res['trip']=measure(v,actual)
        report['results'][label]=res
        emit(folder/(case+'.json'),res)
    emit(WORK/rev/(name+'.json'),report)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    rev,name,*cases=sys.argv[1:]
    assert re.fullmatch(r'r[0-9]+',rev) and all(re.fullmatch('[a-z0-9-]+',x) for x in [name,*cases])
    folder=WORK/rev/('host-'+name)
    if cases[0]=='inside':
        try:inside(rev,name,cases[1:],folder)
        except BaseException:
            (folder/'error.txt').open('x',encoding='utf8').write(traceback.format_exc())
            raise
    else:
        folder.mkdir()
        env={}
        for key in ['APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE']:
            path=folder/key
            path.mkdir()
            env[key]=str(path)
        command=[sys.executable,'-B','-X','utf8',str(HERE/'batch.py'),rev,name,'inside',*cases]
        rec=engine.BASE['LAUNCH']['run_private_observed'](command,ROOT,env,timeout=min(engine.BASE['LAUNCH']['MAX_OBSERVED_RUN_SECONDS'],600*len(cases)+35))
        emit(folder/'desktop.json',rec)
        print(name,rec['returncode'],rec['desktop_closed'],rec['cleanup_ok'],flush=True)
        assert rec['desktop_mode']=='private' and rec['desktop_owned'] and rec['desktop_closed'] and rec['cleanup_ok']
        assert rec['returncode']==0 and not rec['observer_errors'] and not rec['timed_out']
        assert json.loads((WORK/rev/(name+'.json')).read_bytes())['desktop']==rec['desktop_name']
