"""Direct J1 launch using the installed release, no cloned engine or game."""
from host import *
from concurrent.futures import ThreadPoolExecutor, as_completed
import subprocess,shutil,datetime
from take_evidence import PROFILE,seed
GIB=1<<30
MASTER="record.wfr"
SAMPLES={'A':('s01_08b.sob',['line-13','line-15','line-19']),'B':('s01_04c.sob',['line-10','line-12','line-22'])}
def sample(key,letters='ABC'):
    scene,steps=SAMPLES[key]
    steps=steps[:len(letters)]
    name='OT:'+scene
    return {'job_id':'smoke-'+key,'entry':{'kind':'chapter','chapter_id':name},
            'stop':{'kind':'line','source':'OT','scene':scene,'step':steps[-1]},
            'expected_scenes':[['OT',scene]],'required_completed_lines':{name:len(steps)},
            'required_last_lines':{name:steps[-1]},'required_line_steps':{name:steps},'min_dialogue':len(steps),
            'max_raster_seconds':65,'max_bytes':1024*1024**2,'max_wall_seconds':240}
def argv(out):
    return [str(GAME/'Wingless.exe'),'--log-file',(out/'engine.log').as_posix(),'--rendering-driver','opengl3',
            '--resolution','1440x1080','--position','0,0','--borderless','--disable-vsync','--audio-driver','Dummy','--fixed-fps','60',
            '--write-movie',(out/MASTER).as_posix()]
def record(job,out,seeds=(),quality='lossless',proof=False,direct=True,programs=None,lanes=1):
    env=environment(out)
    assert (job['entry']['kind']=='slot') == bool(seeds)
    if seeds:seed(out/PROFILE,seeds)
    cache=programs.prepare(out) if programs else {}
    env.pop('WINGLESS_FORMAL_TEST_PROFILE',None)
    env.update(WINGLESS_RECORD=out.as_posix(),WINGLESS_CAPTURE_MANAGED='1',WINGLESS_CAPTURE_VERSION='20261222')
    assert 1<=int(lanes)<=8
    env['WINGLESS_CAPTURE_LANES']=str(lanes)
    save_json(out/'job.json',job)
    movie=out/MASTER
    receiver=None
    if MASTER.endswith('.wfr'):
        from stream import Stream
        receiver=Stream(out,quality,direct=direct,proof=proof)
        env.pop('WINGLESS_CAPTURE_CHANNELS',None)
        if direct:env['WINGLESS_CAPTURE_CHANNELS']=str(receiver.protocol)
        env['WINGLESS_MOVIE_STREAM']=receiver.id
    peak={'working_set':0,'start':time.time(),'pid':None,'renderer_cache':cache}
    def monitor(status):
        elapsed=status['elapsed_seconds']
        if 'pipe' in status:
            if not receiver or status['pipe']!=receiver.id or status['pid']!=receiver.status['pid']:
                raise ValueError('private pipe required')
        elif not status['desktop_name'].startswith('d77_private_'):
            raise ValueError('private desktop required')
        if peak['pid'] is None:
            peak.update(pid=status['pid'],first=time.time())
        peak['last']=time.time()
        if elapsed-peak.get('checked',-1) < .75:return
        peak['checked']=elapsed
        try:peak['working_set']=max(peak['working_set'],psutil.Process(status['pid']).memory_info().rss)
        except psutil.NoSuchProcess:return
        outputs=[movie,out/'frames.mkv',out/'mix.s32']
        reason=''
        if receiver and 'error' in receiver.status:reason='receiver'
        elif sum(p.stat().st_size for p in outputs if p.exists())>job['max_bytes']:reason='size limit'
        elif shutil.disk_usage(out).free<max(2*GIB,int(job.get('min_free_bytes',0))):reason='disk reserve'
        elif psutil.virtual_memory().available<1200*1024**2:reason='RAM reserve'
        elif elapsed>60 and not (out/'timeline.jsonl').exists():reason='no observer'
        elif elapsed>job['max_wall_seconds']-10:reason='wall timeout'
        if reason:
            peak.setdefault('stopped',reason)
            (out/'STOP').touch(exist_ok=True)
    try:
        ok=private(argv(out),out,env,timeout=job['max_wall_seconds'],observe=monitor,stream=receiver)
    finally:
        if receiver:
            report=receiver.finish()
            print(out.name,'stream',report,flush=True)
    if receiver:
        ok=ok and report.get('complete') and report['pid']==peak['pid']
    ok=bool(ok and 'stopped' not in peak)
    peak.update(success=ok,end=time.time())
    save_json(out/'run.json',peak)
    problems=errors(out)
    end=json.loads((out/'terminal.json').read_bytes()) if (out/'terminal.json').is_file() else {}
    print(out.name, ok, str(problems)[:420],{k:end.get(k) for k in ('reason','code','start','end','captured_lines','accelerated','decode')},flush=True)
    return ok and not problems and end.get('code')==0

def smoke(name,keys):
    assert re.fullmatch('[A-Za-z0-9_-]+',name)
    root=QA/'movies'/name
    root.mkdir(parents=True,exist_ok=False)
    with seat(),ThreadPoolExecutor(len(keys)) as pool:
        tasks=[pool.submit(record,sample(k),root/k) for k in keys]
        result=[f.result() for f in tasks]
    assert all(result)
if __name__=='__main__':smoke(*sys.argv[1:])
