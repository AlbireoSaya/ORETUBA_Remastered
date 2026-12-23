"""WINGS15-Actor-Occlusion. Same single-seat private desktop as the fifteen title scenes."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
import threading
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode=True
import 十四景运行 as guard
from 十四景运行 import STUDY, PROJECT, TOOLS, ROOT, PACKAGE, IDS, digest, source, write, check
E=STUDY/'证据/明日香分层'
T=ROOT/'临时/Wingless-15-Actor-Occlusion/release'
ART=PROJECT/'art/actor'
ACTOR=PROJECT/'actor'
M=STUDY/'证据/明日香柔化/冻结清单.sha256'
DRIVER=TOOLS/'立绘采样.gd'
check(digest(TOOLS/'十四景运行.py')=='71bd298bde930a0516de05b5403f1179a5b9874346136a4927eb9866632181b3','Private guard has changed')
check(digest(M)=='0fca05d06c8bd35cfd738605645964eb4c5927b7efea36584743458f459bf900','Wrong baseline')
BASE={k:v for v,k in [s.split('  ',1) for s in M.read_text('utf8').splitlines()]}
OLD={k[8:]:v for k,v in BASE.items() if k.startswith('project/')}
check(len(OLD)==181 and len(BASE)==186,'Incomplete source list')
guard.TEMP=T
guard.HOST=T/'sdk'
guard.BASELINE=BASE
RIG={'actor/rig/rig.gd','actor/rig/sleeves.gdshader'}
SPEECH={'actor/studio.gd','actor/shortcuts.gd','actor/face/face.gd','actor/face/portrait.gdshader','actor/face/contours.gd'}
WAV=PROJECT/'actor/voice/asuka.wav'
VOICE={'actor/voice/asuka.wav','actor/voice/asuka_curve.gd'}
NEW=VOICE|{'actor/voice_playback.gd'}
META={k+('.import' if k.endswith('.wav') else '.uid') for k in NEW}
guard.MUTABLE=RIG|SPEECH
A1=E/'分层基线/分层输入.json'
check(digest(A1)=='2956b49adc2faa754cfd63cfde82b31eb1a03f0d4e58d6e7a78b7ccebe1fb3f1','Wrong arm baseline')
original_validator=guard.validate_base
original_launch=guard.LAUNCH['run_private_observed']
original_verify=guard.verify_pack
def read(p):return json.loads(p.read_bytes())

def check_target():
    for k,v in BASE.items():
        if not k.startswith('Windows/'):continue
        p=STUDY/k
        check(p.resolve()==p and p.is_file() and not p.is_symlink(),k)
        if p.suffix=='.pck':
            check(p.stat().st_nlink==1,'PCK hard link')
        else:
            check(digest(p)==v,k)
    check(digest(E/'替换前数据包.zip')=='bbd118527c7ae9d12f0ac8f582d8b8cc6bfcf8efa3aa15d7da1a91b3356064dd','Backup changed')
    check(digest(E/'更新前文本/清单.sha256')=='27d31d28e2b168482f5e51be8051ebea8ccc0de2f741faa43e4dffcf9b575799','Backup list changed')
    for row in (E/'更新前文本/清单.sha256').read_text('utf8').splitlines():
        sha,rel=row.split('  ',1)
        check(digest(E/'更新前文本'/rel)==sha,rel)
    for k in guard.MUTABLE:
        check(digest(E/'更新前文本/project'/(k+'.txt'))==OLD[k] and (PROJECT/k).stat().st_nlink==1,k)

def validate(mode):
    now=source()
    extra=now.keys()-OLD.keys()
    check(OLD.keys()<=now.keys() and NEW<=extra<=NEW|META,'Unexpected or missing item '+str(extra))
    check(all((PROJECT/k).stat().st_nlink==1 for k in extra),'Linked speech input')
    check(all(now[k]==read(A1)['source'][k] for k in RIG),'Revised rig after arm baseline')
    check(all(now[k]==read(E/'语音输入.json')['files'][k] for k in VOICE),'Unexpected voice input')
    guard.BASELINE=BASE|{'project/'+k:now[k] for k in extra}
    if mode!='import':
        check(extra==NEW|META,'Missing imported resources')
        check(all(now[k]==read(E/'语音导入.json')['metadata'][k] for k in META),'Import sidecar changed')
        check(all(now[k]!=OLD[k] for k in RIG|{'actor/studio.gd','actor/face/face.gd','actor/face/portrait.gdshader'}),'Missing integrated revision')
    check_target()
    original_validator(mode)
    check(set(p.name for p in PACKAGE.iterdir())=={k[8:] for k in BASE if k.startswith('Windows/')},'Unexpected package item')
    check(guard.app_idle(),'An existing AsukaMotion session is still active')
    if mode!='native':
        check(digest(PACKAGE/'AsukaMotion.pck')==BASE['Windows/AsukaMotion.pck'],'Unexpected existing package')
    else:
        dep=read(T/read(T/'deployment.json')['label']/'result.json')
        check(dep['after']==now and dep['deployment']['current']==digest(PACKAGE/'AsukaMotion.pck'),'Unexpected deployed package')
guard.validate_base=validate

def check_pack(path,before):
    original_verify(path,before)
    check_target()
    previous=guard.inventory(PACKAGE/'AsukaMotion.pck')
    current=guard.inventory(path)
    expected={'actor/voice/asuka.wav.import',read(E/'语音导入.json')['path']}
    for src in NEW-{'actor/voice/asuka.wav'}:expected.update({src+'c',src+'.remap'})
    check(current.keys()==previous.keys()|expected,'Unexpected PCK entries '+str(current.keys()^previous.keys()^expected))
    check(current[read(E/'语音导入.json')['path']]['sha256']==read(E/'语音导入.json')['sha256'],'Unexpected voice resource')
    delta={k for k,v in current.items() if v!=previous.get(k)}
    check({'actor/rig/rig.gdc','actor/rig/sleeves.gdshader'}<=delta,'Missing revised rig')
    expected.update({k+'c' if k.endswith('.gd') else k for k in guard.MUTABLE})
    check(not delta-expected-{'project.binary','.godot/uid_cache.bin','.godot/global_script_class_cache.cfg'},sorted(delta))
    check(source()==before,'Source changed during final inspection')
    check(digest(PACKAGE/'AsukaMotion.pck')==BASE['Windows/AsukaMotion.pck'],'Baseline PCK changed')
    write(T/path.stem.removeprefix('.pending-')/'pack-delta.json',{k:[previous.get(k),current[k]] for k in sorted(delta)})
guard.verify_pack=check_pack

def encode(out,count,done,silent_check=False):
    """Read the private game's bounded three-frame ring. Frames are RGB, no extra lossy stage."""
    ff=shutil.which('ffmpeg')
    check(ff and 0<count<=1200, 'Missing encoder or invalid length')
    size=1440*1080*3
    folder=out/'frames'
    cmd=[ff,'-hide_banner','-v','warning','-n','-f','rawvideo','-pixel_format','rgb24','-video_size','1440x1080',
        '-framerate','60','-i','pipe:0','-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p',
        '-frames:v',str(count),'-an','-c:v','libopenh264','-b:v','21000k','-threads','4','-g','120',
        '-colorspace','bt709','-color_range','tv','-color_primaries','bt709','-color_trc','bt709',
        '-movflags','+faststart',str(out/'preview.mp4')]
    if not silent_check:
        pos=cmd.index('-vf')
        cmd[pos:pos]=['-i',str(WAV),'-map','0:v:0','-map','1:a:0']
        pos=cmd.index('-an')
        cmd[pos:pos+1]=['-c:a','aac','-ar','44100','-b:a','160k']
        pos=cmd.index('-frames:v')
        cmd[pos:pos+2]=['-t','12.5']
    write(out/'encoding.json',dict(cmd=[] if silent_check else cmd,ffmpeg_sha256=digest(Path(ff)),buffers=3,silent_check=silent_check))
    with (out/'encoder.log').open('wb') as log, (out/'frames.sha256').open('w',encoding='ascii') as hashes, (out/'nonmouth.sha256').open('w',encoding='ascii') as outside:
        proc=None if silent_check else subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for frame in range(count):
                path=folder/(str(frame%3)+'.bin')
                limit=time.monotonic()+(65 if frame==0 else 15)
                while True:
                    try:
                        if path.stat().st_size==size+4:
                            with path.open('rb') as raw:
                                raw.seek(size)
                                if int.from_bytes(raw.read(4),'little')==frame+1:
                                    raw.seek(0)
                                    data=raw.read(size)
                                    check(len(data)==size,'Missing pixels')
                                    break
                    except (FileNotFoundError,PermissionError):pass
                    check(not done.is_set() and time.monotonic()<limit,'No completed frame '+str(frame))
                    time.sleep(.002)
                # Signal completion only after the reader releases the slot.
                for attempt in range(600):
                    try:
                        (folder/'ack').write_text(str(frame+1),encoding='ascii')
                        break
                    except PermissionError:time.sleep(.002)
                else:raise RuntimeError('Could not acknowledge frame')
                hashes.write(hashlib.sha256(data).hexdigest()+'  %04d\n'%frame)
                if proc:proc.stdin.write(data)
                # The central mouth patch is the only authorised visual change after the arm revision.
                pixels=np.frombuffer(data,np.uint8).reshape(1080,1440,3).copy()
                pixels[315:395,645:797]=0
                outside.write(hashlib.sha256(pixels).hexdigest()+'  %04d\n'%frame)
        finally:
            if proc:
                try:proc.stdin.close()
                finally:
                    try:proc.wait(timeout=45)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                        raise
        if proc:check(proc.returncode==0,'FFmpeg failed')

def launch(cmd,cwd,env,**kw):
    actual=list(cmd)
    out=Path(env['ASUKA_OUTPUT'])
    mode=env['ASUKA_CASE']
    if mode=='numeric' and actual[-1]==str(T.parent/'pose/verify.gd'):
        actual+=['--',str(out/'measurements.json')]
    elif mode in ('import','export','numeric','syntax'):
        pass
    elif mode=='native':
        check(cmd[0]==str(PACKAGE/'AsukaMotion.exe') and cwd==PACKAGE and '--script' not in cmd,'Native executable')
        frames=out/'stills'
        frames.mkdir()
        actual+=['--write-movie',str(frames/'view.png'),'--fixed-fps','12','--max-fps','12']
    elif env['W14_CASES']=='titles':
        env['W14_CASES']='title,at-207'
    else:
        pos=actual.index('--script')+1
        check(actual[pos]==str(TOOLS/'十四景采样.gd'),'Unexpected sample driver')
        actual[pos]=str(DRIVER)
        if mode=='movie':actual+=['--actor-demo']
    probe=Path(actual[actual.index('--script')+1]) if '--script' in actual else None
    write(out/'actor-launch.json',dict(cmd=actual,guard=digest(TOOLS/'十四景运行.py'),
        runner=digest(Path(__file__)),probe=digest(probe) if probe else None))
    if mode!='movie':return original_launch(actual,cwd,env,**kw)
    done=threading.Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        job=pool.submit(encode,out,int(env['ASUKA_FRAMES']),done,env['W14_CASES']=='silent')
        try:result=original_launch(actual,cwd,env,**kw)
        finally:done.set()
        job.result()
        return result
guard.LAUNCH['run_private_observed']=launch

def receipt(label,mode=None,strict=True):
    d=T/label
    start=read(d/'launch.json')
    actual=read(d/'actor-launch.json')
    last=read(d/'result.json')
    if mode is None:mode=start['mode']
    assert start['mode']==mode and not last['errors'] and last['samples']>0
    if strict:assert start['before']==last['after']==source() and last['source_unchanged']
    term=last['terminal']
    assert term['desktop_mode']=='private' and term['desktop_name'].startswith('d77_private_')
    assert all(term[k] for k in ('desktop_owned','desktop_closed','desktop_handle_closed','cleanup_ok'))
    assert not any(term[k] for k in ('errors','timed_out','launch_error','observer_errors','returncode'))
    log=(d/'godot.log').read_text('utf8')
    assert 'SCRIPT ERROR' not in log and 'ERROR:' not in log
    if strict:assert 'Missing stage component' not in log
    if mode in ('native','export'):
        assert last['package']=={p.name:digest(p) for p in PACKAGE.iterdir()}
        if mode=='native':
            assert actual['cmd'][0]==str(PACKAGE/'AsukaMotion.exe') and '--script' not in actual['cmd']
    data=read(d/'probe.json') if (d/'probe.json').is_file() else {}
    if data:
        assert not data["errors"]
        assert data['details']['profile'].lower().startswith((d/'roaming').as_posix().lower())
        data['details']['profile']='<run>/roaming/Wingless/AsukaMotion-r01'
    return dict(mode=mode,cmd=[s.replace(str(d),'<run>').replace(str(ROOT),'<workspace>') for s in actual['cmd']],
        guard=actual['guard'],runner=actual['runner'],driver=actual['probe'],terminal=term,
        profile_isolated=True,return_code=term["returncode"],metrics=last['metrics'],samples=last['samples'],
        events=last['events'],data=data,package=last.get('package',{}))

def invoke(mode,label,cases='',count=750,verified='',script='',timeout=180,actions=()):
    check(sys.flags.optimize==0 and mode in ('import','export','numeric','syntax','sample','perf','controls','native','movie'),'Mode')
    if mode=='export':
        runs=read(E/'预检.json')
        check(verified==runs['controls'] and source()==runs['source'],'Specify the accepted controls run')
        check(not (T/'deployment.json').exists(),'Deployment already completed')
        check(guard.app_idle(),'AsukaMotion is in use')
        check(digest(PACKAGE/'AsukaMotion.pck')==BASE['Windows/AsukaMotion.pck'],'Unexpected previous build')
        for run,kind in runs['receipts'].items():
            check(receipt(run,kind)==read(E/'运行'/(run+'.json')),run)
        for name,sha in runs['evidence'].items():
            check(digest(E/name)==sha,name)
    args=SimpleNamespace(mode=mode,label=label,actions=actions,frames=count,script=script,
        scenes=','.join(map(str,range(15))),cases=cases,verified=verified,timeout=timeout,capture=False)
    guard.run(args)
    if mode=='export':
        receipt(label,'export')
        write(T/'deployment.json',dict(label=label,sha256=digest(PACKAGE/'AsukaMotion.pck')))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode')
    p.add_argument('label')
    p.add_argument('actions',nargs='*')
    p.add_argument('--cases',default='')
    p.add_argument('--count',type=int,default=750)
    p.add_argument('--verified',default='')
    p.add_argument('--script',default='')
    p.add_argument('--timeout',type=int,default=180)
    invoke(**vars(p.parse_args()))
