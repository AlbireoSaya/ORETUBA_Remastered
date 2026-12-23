"""J1 batch entry. The only game installation is shared read-only by every lane."""
from paths import *
import argparse, copy, time, re, datetime, traceback, psutil, sys, threading, signal, runpy
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from movie import record, sample, GIB, host
from take_evidence import predecessor, verify, load, regular, PROFILE, issued
from cut import master, stopped
from stream import FF, PROBE
from common_jobs import Targets,requirements,confirm_order

LEGACY='d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814'
EXE='d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562'
OUT=LAB/'并发录制'
def release():
    """Reject an unknown pack or an installed instrumentation override."""
    assert GAME.resolve(True)==GAME and not (GAME/'private_probe.gd').exists()
    assert host['pin']==LEGACY
    identity={}
    for name in ('Wingless.exe',PCK,'WinglessRaster.dll','override.cfg'):
        file=regular(GAME/name,GAME)
        identity[name]=digest(file)
    assert identity['Wingless.exe']==EXE
    issued(identity)
    assert FF.is_file() and PROBE.is_file()
    return identity

def valid_job(source,pin):
    job=copy.deepcopy(source)
    assert isinstance(job.get('job_id'),str) and 1<=len(job['job_id'].strip())<=220
    assert job.get('release_pck_sha256',pin) in (pin,PIN,LEGACY),'Unknown source release'
    entry=job['entry']
    assert entry['kind'] in ('chapter','menu','title','slot')
    if entry['kind']=='slot':
        assert isinstance(entry.get('expected_reference'),list) and len(entry['expected_reference'])==3
        assert sum(bool(entry.get(k)) for k in ('seed_files','from_job','from_take'))==1
    else:
        assert not any(entry.get(k) for k in ('seed_files','from_job','from_take'))
    if entry['kind']=='chapter':assert isinstance(entry['chapter_id'],str) and entry['chapter_id'].strip()
    stop=job['stop']
    assert stop['kind'] in ('title','menu','before_scene','line')
    if stop['kind'] in ('line','before_scene'):assert stop.get('source') and stop.get('scene')
    if stop['kind']=='line':assert stop.get('step')
    seconds=job['max_raster_seconds']=int(job['max_raster_seconds'])
    assert 20<=seconds<=10800
    job['max_wall_seconds']=int(job.get('max_wall_seconds',12*seconds+300))
    assert 30<=job['max_wall_seconds']<=129900
    job['max_bytes']=int(job['max_bytes'])
    assert job['max_bytes']>=1_000_000
    job['min_free_bytes']=max(2*GIB,int(job.get('min_free_bytes',3*GIB)))
    assert 1<=int(job.get('ogv_keyframe_interval',64))<=64
    plan=job.get('required_line_steps')
    if plan is not None:
        assert isinstance(plan,dict) and plan
        for key,steps in plan.items():
            assert key.split(':',1) in job['expected_scenes'] and isinstance(steps,list) and steps and len(set(steps))==len(steps)
            assert job['required_completed_lines'][key]==len(steps) and job['required_last_lines'][key]==steps[-1]
    return job

def read_plan(path):
    path=path.absolute()
    assert path.suffix.casefold()=='.json' and path.resolve(True)==path and path.stat().st_size<=32*1024**2
    data=json.loads(path.read_text('utf-8-sig'))
    if isinstance(data,dict) and 'jobs' in data:
        jobs=data['jobs']
        if isinstance(jobs,dict):jobs=list(jobs.values())
    elif isinstance(data,list):jobs=data
    else:jobs=[data]
    results=[]
    for job in jobs:
        if isinstance(job,str):
            file=path.parent/job
            assert file.suffix.casefold()=='.json' and file.resolve(True)==file and file.is_relative_to(path.parent)
            assert '..' not in file.parts and file.stat().st_size<=32*1024**2
            job=load(file)
        assert isinstance(job,dict)
        results.append(job)
    return results

def prepare(jobs,identity):
    tasks={}
    for raw in jobs:
        job=valid_job(raw,identity[PCK])
        key=job['job_id']
        assert key not in tasks,('Duplicate job',key)
        tasks[key]=job
    assert tasks
    for key,job in tasks.items():
        path={key}
        parent=job['entry'].get('from_job')
        while parent:
            assert parent in tasks and parent not in path and tasks[parent].get('checkpoint_at'),('Missing or circular checkpoint',parent)
            path.add(parent)
            parent=tasks[parent]['entry'].get('from_job')
    return tasks

def seeds_for(job,folders,identity):
    entry=job['entry']
    if entry['kind']!='slot':return []
    if 'from_job' in entry:
        prev=folders[entry['from_job']]
    elif 'from_take' in entry:
        prev=Path(entry['from_take'])
    else:
        prev=Path(entry['seed_files'][0]['path']).parents[4]
    return predecessor(prev,entry,identity)

def retire_scratch(out,identity):
    assert out.resolve(True)==out and out.is_relative_to(OUT) and OUT.resolve()==OUT and not out.is_relative_to(GAME)
    assert digest(out/'master.mkv')==identity
    scratch={name:digest(regular(out/name,out)) for name in ('mix.s32','frames.mkv')}
    size=sum((out/k).stat().st_size for k in scratch)
    save_json(out/'stream-source.json',{'files':scratch,'bytes':size,'verified_master':identity})
    for name,pin in scratch.items():
        p=regular(out/name,out)
        assert digest(p)==pin
        p.unlink()
    return size

def perform(job,out,folders,identity,args,render_closed=None):
    start=time.time()
    key=job['job_id']
    try:
        if (out.parent/'STOP').exists():return {'status':'stopped'}
        if (out.parent/'FINISH_ACTIVE').exists():return {'status':'deferred'}
        seeds=seeds_for(job,folders,identity)
        quality=args.quality
        if quality=='auto':
            quality='rgb' if job['max_raster_seconds']>90 else 'lossless'
        ok=record(job,out,seeds,quality,proof=args.deep,direct=not args.relay,programs=args.programs,lanes=args.lanes)
        # record() closes both the private process and the movie channel.
        # Release the graphics lane only after that point. A dependent take
        # must still wait for its complete, verified receipt below.
        if render_closed is not None:render_closed.set()
        if stopped(out):
            status=load(out/'run.json').get('stopped','')
            if status:raise ValueError('Guard stopped recording: '+status)
            raise InterruptedError('Stop requested')
        assert ok,'Recording did not close successfully'
        info=verify(out,job,identity)
        if args.graph is not None:
            confirm_order(out,job,info)
            if job.get('preroll_witness'):
                save_json(out/'assignment.json',job)
        assert digest(GAME/PCK)==identity[PCK]
        bytes_in=sum((out/p).stat().st_size for p in ['frames.mkv','mix.s32'])
        assert bytes_in<job['max_bytes'] and shutil.disk_usage(out).free>=job['min_free_bytes']+bytes_in
        media=master(out,deep=args.deep,share=args.mp4,segments=info['segments'])
        assert media['frames']==info['terminal']['end']-info['terminal']['start']
        if any(x['channel']=='voice' for x in info['terminal']['tracks']):
            assert media['pcm']['signal_blocks']>0,'Silent master with speech records'
        info.update(status='recorded_review_pending',closed=True,master='master.mkv',
                    capture_sha256=media['sha256'],media=media,source_package=job.get('release_pck_sha256'),
                    notes='Frame numbers in segments are relative to the master. Timeline uses the original movie clock.',
                    recorder='wingless-j1-rgb/4',quality=quality)
        info['renderer_cache']=args.programs.learn(out)
        if not args.keep_stream:info['released_intermediates']=retire_scratch(out,media['sha256'])
        save_json(out/'receipt.json',info)
        result={'status':'recorded','folder':out.name,'lines':info['lines'],'frames':media['frames'],'pid':info['pid'],
                'capture':info['elapsed'],'total':time.time()-start,'video_interval':info['video_interval'],
                'working_set':info['working_set'],'master':media['sha256'],'checkpoint':info['terminal']['checkpoint_written']}
        if args.segments:
            from segments import emit
            chapters=emit(out,info,out/'chapters')
            result['segments']=len(chapters['segments'])
            result['total']=time.time()-start
        print('Verified',out.name,key,media['frames'],'frames',flush=True)
        return result
    except InterruptedError:
        note={'status':'stopped','folder':out.name,'total':time.time()-start,'kept_master':(out/'master.mkv').is_file()}
        if out.is_dir():save_json(out/'stopped.json',note)
        print('Stopped',out.name,key,flush=True)
        return note
    except Exception as exc:
        fault={'status':'failed','folder':out.name,'error':(type(exc).__name__+' '+str(exc))[:430],
               'location':[f'{Path(e.filename).name}@{e.lineno}' for e in traceback.extract_tb(exc.__traceback__)[-5:]]}
        print('Failed',key,fault,flush=True)
        if out.exists():save_json(out/'failure.json',fault)
        return fault

def schedule(tasks,identity,args):
    stamp=args.name or datetime.datetime.now().strftime('J1-%Y%m%d-%H%M%S')
    assert re.fullmatch('[A-Za-z0-9_-]{1,64}',stamp) and not os.path.isreserved(stamp)
    root=OUT/stamp
    assert OUT.resolve()==OUT and root.resolve()==root and not root.exists()
    root.mkdir(parents=True,exist_ok=False)
    print('Batch',root,flush=True)
    def cancel(_sig,_frame):
        if not (root/'STOP').exists():
            (root/'STOP').touch(exist_ok=True)
            print('Stopping running lanes and pending jobs...',flush=True)
    def enter():
        # Same exclusive project seat, with cancellable admission. Reserve the
        # batch folder first so the GUI and CLI STOP controls already work.
        gate=runpy.run_path(str(host['gate_path']))['heavy_slot']
        start=time.monotonic()
        while time.monotonic()-start<900:
            if (root/'STOP').exists() or (root/'FINISH_ACTIVE').exists():
                state='stopped' if (root/'STOP').exists() else 'deferred'
                retained=args.graph.reuse if args.graph else {}
                report={'ok':False,'jobs':{k:retained.get(k,{'status':state}) for k in tasks},
                        'lanes':args.lanes,'peak_tasks':0,'overlapping_video':0,'total_s':time.monotonic()-start}
                save_json(root/'batch.json',report)
                return report
            with gate() as yes:
                if yes:
                    assert release()==identity
                    return _schedule(tasks,identity,args,root)
            time.sleep(.6)
        raise TimeoutError('Shared Windows seat busy')
    if threading.current_thread() is not threading.main_thread():
        return enter()
    prior=signal.signal(signal.SIGINT,cancel)
    try:return enter()
    finally:signal.signal(signal.SIGINT,prior)

def _schedule(tasks,identity,args,root):
    from gpu_cache import Programs
    from gpu_budget import Headroom
    args.programs=Programs(identity,disabled=args.cold)
    folders={k:root/f'{i+1:03}' for i,k in enumerate(tasks)}
    graph=args.graph
    reused=graph.reuse if graph else {}
    save_json(root/'plan.json',{'package':identity,'lanes':args.lanes,'folders':{k:v.name for k,v in folders.items()},
        'jobs':tasks,'reused':reused,'targets':args.target})
    start=time.time()
    pending=[k for k in tasks if k not in reused]
    running={}
    closed={}
    done=dict(reused)
    peak=0
    peak_render=peak_overlap=0
    # At most two extra folders can be in post-production. Do not keep
    # admitting captures behind an arbitrarily long encoding backlog.
    extra=0 if args.lanes==1 or args.no_pipeline else min(2,(os.cpu_count() or 1)//4)
    with Headroom(args.lanes) as graphics, ThreadPoolExecutor(args.lanes+extra) as pool:
        while running or pending:
            graphics.refresh()
            if (root/'STOP').exists() or (root/'FINISH_ACTIVE').exists():
                stop='stopped' if (root/'STOP').exists() else 'deferred'
                for k in pending:done[k]={'status':stop}
                pending.clear()
            for k in list(pending):
                if len(running)>=args.lanes+extra:break
                active=sum(not closed[key].is_set() for key in running.values())
                if active>=args.lanes:break
                if (root/'STOP').exists() or (root/'FINISH_ACTIVE').exists():break
                job=tasks[k]
                deps=requirements(job) if graph else [v for v in [job['entry'].get('from_job')] if v]
                if any(parent not in done for parent in deps):continue
                failure=next((parent for parent in deps if done[parent]['status']!='recorded'),None)
                if failure:
                    done[k]={'status':'blocked','predecessor':failure}
                    pending.remove(k)
                    continue
                # Admission accounts for data and the temporary lossless remux.
                # Re-evaluate after every finished job. A cap is not a prediction.
                if not graphics.allow(active):break
                mem=psutil.virtual_memory().available
                free=shutil.disk_usage(root).free
                needed=job['min_free_bytes']+sum(min(tasks[v]['max_bytes'],3*GIB) for v in running.values())+min(2*job['max_bytes'],6*GIB)
                if mem<4*GIB+len(running)*GIB or free<needed:
                    if running:break
                    done[k]={'status':'insufficient_resources','available':mem,'free':free,'requested_reserve':needed}
                    pending.remove(k)
                    continue
                if graph:
                    try:job=graph.bind(k)
                    except Exception as exc:
                        done[k]={'status':'failed','error':'Plan: '+type(exc).__name__+' '+str(exc)[:200]}
                        print('Plan rejected',k,done[k],flush=True)
                        pending.remove(k)
                        continue
                if (root/'STOP').exists() or (root/'FINISH_ACTIVE').exists():break
                closed[k]=threading.Event()
                running[pool.submit(perform,job,folders[k],folders,identity,args,closed[k])]=k
                pending.remove(k)
                peak=max(peak,len(running))
                peak_render=max(peak_render,active+1)
                peak_overlap=max(peak_overlap,len(running)-active-1)
            if running:
                ready,_=wait(running,timeout=1,return_when=FIRST_COMPLETED)
                for f in ready:
                    key=running.pop(f)
                    del closed[key]
                    done[key]=f.result()
                    if graph and done[key]['status']=='recorded':
                        try:graph.accept(key,folders[key])
                        except Exception as exc:
                            done[key]={'status':'failed','error':'Receipt: '+type(exc).__name__+' '+str(exc)[:200]}
                    with (root/'results.jsonl').open('a',encoding='utf8') as out:
                        out.write(json.dumps({'job_id':key,**done[key]},ensure_ascii=False)+'\n')
    points=sorted((v,1 if i==0 else -1) for row in done.values() for i,v in enumerate(row.get('video_interval',[])))
    overlap=active=0
    for _,d in points:
        active+=d
        overlap=max(overlap,active)
    report={'lanes':args.lanes,'peak_tasks':peak,'overlapping_video':overlap,'total_s':time.time()-start,
            'peak_render_admission':peak_render,'post_slots':extra,'concurrent_post_at_admission':peak_overlap,
            'jobs':done,'ok':len(done)==len(tasks) and all(v['status']=='recorded' for v in done.values())}
    if peak_render>args.lanes or overlap>args.lanes:
        report.update(ok=False,error='Recording lane count violation')
    report['renderer_cache']=args.programs.report()
    report['graphics']=graphics.report()
    save_json(root/'batch.json',report)
    print(root,'simultaneous recordings',overlap,'wall',round(report['total_s'],2),'ok',report['ok'],flush=True)
    return report

def main():
    parser=argparse.ArgumentParser(description='J1 • 1440×1080 / 60 Hz / 48 kHz, parallel isolated takes')
    parser.add_argument('--job','--index',type=Path,action='append',default=[])
    parser.add_argument('--demo',action='store_true',help='two short approved all-ages scenes')
    parser.add_argument('--target',action='append',default=[],help='J1 common task ID. Also include required parents. Repeat for additional targets.')
    parser.add_argument('--resume-from',action='append',default=[],help='reuse verified recordings from an earlier named batch. Requires --target.')
    parser.add_argument('--name')
    parser.add_argument('--lanes',type=int,choices=range(1,9),default=2)
    parser.add_argument('--quality',choices=('auto','lossless','rgb'),default='auto',
                        help='auto keeps short samples lossless, longer jobs use RGB CRF 10 with exact PCM')
    parser.add_argument('--mp4',action='store_true',help='also make a BT.709 viewing copy per master')
    parser.add_argument('--segments',action='store_true',help='also export each indexed chapter as a separate viewing MP4')
    parser.add_argument('--deep',action='store_true',help='compare every decoded RGB frame')
    parser.add_argument('--relay',action='store_true',help='use the compatible single-pipe frame receiver')
    parser.add_argument('--no-pipeline',action='store_true',help='count post-processing tasks against the recording limit')
    parser.add_argument('--cold',action='store_true',help='do not use or update the recording shader cache')
    parser.add_argument('--keep-stream',action='store_true')
    parser.add_argument('--check',action='store_true',help='validate assignments without launching')
    parser.add_argument('--describe',action='store_true',help='preview the queue as JSON and exit')
    parser.add_argument('--expect-plan',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if not args.job and not args.demo and not args.target:parser.error('supply --job plan.json, --target common-003 or --demo')
    if args.target and (args.job or args.demo):parser.error('--target uses the original J1 planner, supply it separately')
    if args.resume_from and not args.target:parser.error('--resume-from requires --target')
    jobs=([sample('A'),sample('B')] if args.demo else [])+[job for p in args.job for job in read_plan(p)]
    identity=release()
    args.graph=Targets(args.target,identity,args.resume_from) if args.target else None
    if args.graph:
        jobs=args.graph.planned()
        print('J1 predecessors',len(jobs)-len(set(args.target)),'reused',len(args.graph.reuse),flush=True)
    tasks=prepare(jobs,identity)
    print(len(tasks),'assignments for',identity[PCK],flush=True)
    reused=args.graph.reuse if args.graph else {}
    if args.describe or args.expect_plan:
        fingerprint=sha(json.dumps([identity,tasks,reused],sort_keys=True,ensure_ascii=False).encode())
        if args.expect_plan and fingerprint!=args.expect_plan:raise ValueError('The recording plan or game changed. Refresh the preview.')
    if args.describe:
        rows=[]
        for index,(k,job) in enumerate(tasks.items(),1):
            deps=requirements(job) if args.graph else tuple(v for v in [job['entry'].get('from_job')] if v)
            rows.append({'id':k,'title':str(job.get('title',k))[:180],'folder':f'{index:03}',
                         'deps':deps,'reused':k in reused,'lines':sum(job.get('required_completed_lines',{}).values()),
                         'prior':reused.get(k,{}).get('reused',''),'prior_frames':reused.get(k,{}).get('frames',0),
                         'prior_lines':reused.get(k,{}).get('lines',0),
                         'seconds':job['max_raster_seconds'],'limit':job['max_bytes']})
        print('PLAN '+json.dumps({'pck':identity[PCK],'rows':rows,'fingerprint':fingerprint},ensure_ascii=False),flush=True)
        return
    if args.check:return
    report=schedule(tasks,identity,args)
    if not report['ok']:raise SystemExit(1)
if __name__=='__main__':main()
