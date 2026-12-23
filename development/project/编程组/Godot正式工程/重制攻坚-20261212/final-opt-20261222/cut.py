"""Make a standalone, sample-accurate RGB/PCM master from a complete J1 lane."""
from stream import FF, PROBE, sp
from paths import *
import math, struct, time, re, array
from threading import BoundedSemaphore, local
from contextlib import contextmanager

FRAME_BYTES=2*4*800
NO_CONSOLE=sp.CREATE_NO_WINDOW
SLOTS=BoundedSemaphore(2)
_cancel=local()

@contextmanager
def watch_stop(out):
    current=getattr(_cancel,'paths',())
    floor=getattr(_cancel,'floor',0)
    job=out/'job.json'
    reserve=int(json.loads(job.read_bytes()).get('min_free_bytes',0)) if job.is_file() else 0
    _cancel.floor=max(2<<30,reserve)
    _cancel.paths=(out/'STOP',out.parent/'STOP')
    try:yield
    finally:
        _cancel.paths=current
        _cancel.floor=floor

def check_reserve(target,margin=0):
    # Some lanes can be exporting a viewing copy while their neighbours
    # still render. Re-read the actual free space, including other programs.
    if str(target).endswith(('.part.mp4','.building.mkv')):
        floor=getattr(_cancel,'floor',0)
        if floor and shutil.disk_usage(Path(target).parent).free<floor+margin:
            raise OSError('录制盘空间不足，已停止写入并保留现有文件。')

def stopped(out):
    return (out/'STOP').exists() or (out.parent/'STOP').exists()

def run(args, timeout=360):
    command=list(map(str,args))
    signals=getattr(_cancel,'paths',())
    opts=dict(stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.PIPE,creationflags=NO_CONSOLE)
    if not signals:p=sp.run(command,timeout=timeout,**opts)
    else:
        if any(k.exists() for k in signals):raise InterruptedError('Stop requested')
        check_reserve(command[-1])
        end=time.monotonic()+timeout
        with sp.Popen(command,**opts) as process:
            try:
                while True:
                    if any(k.exists() for k in signals):raise InterruptedError('Stop requested')
                    check_reserve(command[-1])
                    budget=end-time.monotonic()
                    if budget<=0:raise sp.TimeoutExpired(command,timeout)
                    try:
                        output,err=process.communicate(timeout=min(1,budget))
                        p=sp.CompletedProcess(command,process.returncode,output,err)
                        break
                    except sp.TimeoutExpired:pass
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate(timeout=15)
    if p.returncode:
        raise RuntimeError(f'{Path(args[0]).name} ({p.returncode}): '+p.stderr.decode('utf8','replace')[-600:])
    return p.stdout

def tool(*args,timeout=360):
    return run([FF,'-v','error','-xerror','-nostdin','-n','-filter_threads','1',*args],timeout)

def inspect(path,timeout=360):
    raw=run([PROBE,'-v','error','-count_packets','-show_streams','-show_format','-of','json',path],timeout)
    return json.loads(raw)

def stream_hash(*args,timeout=360):
    raw=tool(*args,'-f','hash','-hash','sha256','-',timeout=timeout)
    value=raw.decode('ascii').strip()
    if not re.fullmatch('SHA256=[a-fA-F0-9]{64}',value):
        raise ValueError('Missing stream digest')
    return value[7:].lower()

def video_trim(start,end):
    return f'trim=start_frame={start}:end_frame={end},setpts=N/(60*TB)'

def pcm_facts(path,start,end):
    h=hashlib.sha256()
    total=(end-start)*FRAME_BYTES
    peak=0
    active=0
    with path.open('rb') as f:
        f.seek(start*FRAME_BYTES)
        remaining=total
        while remaining:
            raw=f.read(min(remaining,FRAME_BYTES*256))
            if not raw:raise EOFError('Short stereo mix')
            h.update(raw)
            remaining-=len(raw)
            # Keep the production path independent of third-party audio modules.
            if any(raw):
                active+=1
                view=memoryview(raw).cast('i')
                # A level indicator only, while h above covers every sample.
                peak=max(peak,max(map(abs,view[::127])))
    return {'samples':(end-start)*800,'bytes':total,'sha256':h.hexdigest(),
            'signal_blocks':active,'sampled_peak':peak/2147483648.0}

def check_file(path,n,timeout,share=False):
    info=inspect(path,timeout)
    streams=info['streams']
    assert len(streams)==2
    v,a=streams
    assert v['codec_name']=='h264' and (v['width'],v['height'])==(1440,1080)
    assert v['r_frame_rate']=='60/1' and int(v['nb_read_packets'])==n
    assert v['pix_fmt']==('yuv420p' if share else 'gbrp')
    assert a['codec_name']==('aac' if share else 'pcm_s32le') and int(a['sample_rate'])==48000 and a['channels']==2
    assert abs(float(info['format']['duration'])-n/60)<(.04 if share else .003)
    assert all(abs(float(s.get('start_time','0'))) < .002 for s in streams)
    return {'frames':n,'duration':float(info['format']['duration']),
            'video':{k:v.get(k) for k in ['codec_name','width','height','pix_fmt','r_frame_rate','color_space']},
            'audio':{k:a.get(k) for k in ['codec_name','sample_rate','sample_fmt','channels']},
            'bytes':path.stat().st_size,'sha256':digest(path)}

def raw_video_hash(path,timeout,trim=''):
    vf=['-vf',trim] if trim else []
    return stream_hash('-threads','2','-i',path,'-map','0:v:0',*vf,'-threads','1','-c:v','rawvideo','-pix_fmt','rgb24','-fps_mode','passthrough',timeout=timeout)

@contextmanager
def rgb_reader(command,log,capacity):
    # One disposable pipe per verifier. Keep the local ends non-inheritable.
    # Popen duplicates the writer only to the intended decoder's stdout.
    # An ordinary subprocess pipe remains available on allocation failure.
    import ctypes as C, ctypes.wintypes as W, msvcrt
    from stream import win,k,close
    opts=dict(stdin=sp.DEVNULL,stderr=log,creationflags=NO_CONSOLE)
    incoming=W.HANDLE()
    outgoing=W.HANDLE()
    make=win(k.CreatePipe,W.BOOL,C.POINTER(W.HANDLE),C.POINTER(W.HANDLE),W.LPVOID,W.DWORD)
    if not capacity or not make(C.byref(incoming),C.byref(outgoing),None,capacity):
        with sp.Popen(command,stdout=sp.PIPE,bufsize=1024*1024,**opts) as proc:
            yield proc,proc.stdout
        return
    def convert(handle,mode,flags):
        fd=msvcrt.open_osfhandle(handle.value,os.O_BINARY|os.O_NOINHERIT|flags)
        handle.value=None
        try:return os.fdopen(fd,mode,buffering=0)
        except BaseException:
            os.close(fd)
            raise
    try:
        with convert(incoming,'rb',os.O_RDONLY) as reader,convert(outgoing,'wb',os.O_WRONLY) as writer:
            with sp.Popen(command,stdout=writer,**opts) as proc:
                writer.close()
                try:yield proc,reader
                finally:
                    if proc.poll() is None:proc.kill()
    finally:
        if incoming.value:close(incoming)
        if outgoing.value:close(outgoing)

def rgb_range(path,timeout,frames,start,end,capacity=1<<20):
    """Hash the complete RGB stream and its editorial cut in one decode.
    Memory is independent of the recording duration. The clip boundary is
    measured in decoded samples, never in rounded Matroska timestamps.
    """
    import threading, tempfile
    assert 0<=start<end<=frames
    size=1440*1080*3
    command=[str(FF),'-v','error','-xerror','-nostdin','-filter_threads','1','-threads','2','-i',str(path),
             '-map','0:v:0','-threads','1','-c:v','rawvideo','-pix_fmt','rgb24','-fps_mode','passthrough','-f','rawvideo','pipe:1']
    signals=getattr(_cancel,'paths',())
    if any(k.exists() for k in signals):raise InterruptedError('Stop requested')
    limit=time.monotonic()+timeout
    with tempfile.TemporaryFile(dir=path.parent) as log,rgb_reader(command,log,capacity) as (proc,pixels):
        closed=threading.Event()
        fault=[]
        def watchdog():
            while not closed.wait(.3):
                if any(k.exists() for k in signals):
                    fault.append(InterruptedError('Stop requested'))
                elif time.monotonic()>limit:
                    fault.append(sp.TimeoutExpired(command,timeout))
                if fault:
                    if proc.poll() is None:proc.kill()
                    return
        guard=threading.Thread(target=watchdog,daemon=True)
        guard.start()
        whole=hashlib.sha256()
        selected=hashlib.sha256() if start else None
        buf=memoryview(bytearray(1024*1024))
        seen=0
        try:
            for cut in (start,end,frames):
                while seen<cut*size:
                    count=pixels.readinto(buf[:min(len(buf),cut*size-seen)])
                    if not count:
                        if fault:raise fault[0]
                        log.seek(0)
                        raise EOFError('Short RGB stream '+log.read(360).decode('utf8','replace'))
                    block=buf[:count]
                    if selected is not None and start*size<=seen<end*size:selected.update(block)
                    whole.update(block)
                    seen+=count
                if cut==end and not start:result=whole.hexdigest()
            if pixels.read(1):raise ValueError('Excess RGB frames')
            rc=proc.wait()
            if fault:raise fault[0]
            if rc:raise RuntimeError('RGB decode failed with code '+str(rc))
            return whole.hexdigest(),selected.hexdigest() if start else result
        finally:
            closed.set()
            if proc.poll() is None:proc.kill()
            guard.join(2)

def chapter_metadata(out,segments,n):
    labels={r['id']:r.get('title',r['id'])for r in json.loads((out/'job.json').read_bytes()).get('output_segments',[])}
    rows=[]
    text=[';FFMETADATA1']
    last=0
    for item in segments:
        start,end=item['start_frame'],item['end_frame_exclusive']
        assert type(start)==int and type(end)==int and last<=start<end<=n
        title=' '.join(str(labels.get(item['id'],item['id'])).split())
        assert title and len(title)<512 and '\0' not in title
        label=re.sub(r'([\\=;#])',r'\\\1',title)
        text+=['[CHAPTER]','TIMEBASE=1/60','START='+str(start),'END='+str(end),'title='+label]
        rows.append([start,end,title])
        last=end
    data=out/'chapters.txt'
    safe_write(data,('\n'.join(text)+'\n').encode())
    return data,rows

def check_chapters(file,plan,timeout):
    decoded=json.loads(run([PROBE,'-v','error','-show_chapters','-of','json',file],timeout))['chapters']
    assert len(decoded)==len(plan)
    for row,(start,end,title) in zip(decoded,plan):
        assert row.get('tags',{}).get('title')==title,'Chapter name missing or changed'
        assert abs(float(row['start_time'])-start/60)<.001 and abs(float(row['end_time'])-end/60)<.001

def master(out, deep=False, share=False,segments=()):
    with SLOTS,watch_stop(out):return _master(out,deep,share,segments)

def _master(out,deep,share,segments):
    assert out.is_relative_to(LAB) and not out.is_relative_to(GAME) and out.resolve(strict=True)==out
    stamp=time.perf_counter()
    stat=json.loads((out/'stream.json').read_bytes())
    term=json.loads((out/'terminal.json').read_bytes())
    assert stat['complete'] and term['code']==0 and term['all_ages'] and term['fps']==60
    frames=stat['frames']
    offset=int(stat.get('first_index',0))
    start=term['start_frame']-offset
    end=term['end_frame_exclusive']-offset
    assert 0<=start<end<=frames and offset+frames>term['closed_frame']-1>=term['end_frame_exclusive']
    assert offset+frames==stat.get('end_index',frames)
    n=end-start
    # Matroska's 1 ms time base may round frame n to slightly less than
    # n/60. Place the packet gate halfway between two adjacent frame PTS.
    duration=f'{(n-.5)/60:.10f}'
    video=out/'frames.mkv'
    audio=out/'mix.s32'
    assert audio.stat().st_size==frames*FRAME_BYTES
    timeout=max(300,math.ceil(frames/60)*6)
    info=inspect(video,timeout)
    v=info['streams'][0]
    assert len(info['streams'])==1 and v['pix_fmt']=='gbrp' and v['has_b_frames']==0 and int(v['nb_read_packets'])==frames
    assert v['r_frame_rate']=='60/1' and abs(float(v['start_time']))<.0001
    facts=pcm_facts(audio,start,end)
    target=out/'master.mkv'
    temp=out/'master.building.mkv'
    assert not target.exists() and not temp.exists()
    check_reserve(temp,video.stat().st_size+audio.stat().st_size)
    # The first captured frame is usually the first wanted frame. Frame-accurate
    # stream copy is safe for this zero-B-frame, first-keyframe-only cut.
    if start==0:
        vi=['-t',duration,'-i',video]
        vo=['-c:v','copy']
    else:
        vi=['-threads','2','-i',video]
        vo=['-vf',video_trim(start,end),'-c:v','libx264rgb','-preset','ultrafast','-crf','0','-bf','0','-threads','2','-pix_fmt','rgb24','-fps_mode','passthrough']
    ai=['-f','s32le','-ar','48000','-ac','2','-i',audio]
    ao=['-af',f'atrim=start_sample={start*800}:end_sample={end*800},asetpts=N/SR/TB','-c:a','pcm_s32le']
    chapters=[]
    inputs=[]
    extra=[]
    if segments:
        text,chapters=chapter_metadata(out,segments,n)
        inputs=['-f','ffmetadata','-i',text]
        extra=['-map_chapters','2']
    # Mapping -1 here strips the chapter titles too. The generated metadata
    # input contains only our escaped chapter table, no global tags.
    tool(*vi,*ai,*inputs,'-map','0:v:0','-map','1:a:0',*vo,*ao,'-map_metadata','2' if chapters else '-1',*extra,temp,timeout=timeout)
    checked=check_file(temp,n,timeout)
    if chapters:
        check_chapters(temp,chapters,timeout)
        checked['chapters']=chapters
    assert stream_hash('-i',temp,'-map','0:a:0','-c:a','copy',timeout=timeout)==facts['sha256'],'Altered stereo samples'
    if start==0:
        assert stream_hash(*vi,'-map','0:v:0','-c:v','copy',timeout=timeout)==stream_hash('-i',temp,'-map','0:v:0','-c:v','copy',timeout=timeout),'Packet discrepancy'
    source_hash=None
    if deep or start:
        source_hash,region=rgb_range(video,timeout,frames,start,end)
        checked['rgb24_sha256']=rgb_range(temp,timeout,n,0,n)[0]
        assert region==checked['rgb24_sha256'],'RGB discrepancy'
    if stat.get('header',[0,0])[1]==4:
        assert digest(audio)==stat['source_pcm'],'Source stereo samples differed before trim'
        checked['native_pcm_exact']=True
        if stat['quality']=='lossless':
            assert (source_hash or raw_video_hash(video,timeout))==stat['source_rgb'],'Source RGB differs from video'
            checked['native_rgb_exact']=True
    checked.update(first_index=offset,trim=[start,end],pcm=facts,stream_copy=start==0,
                   capture_encoding={'quality':stat.get('quality','lossless'),'crf':stat.get('crf',0),
                                     'preset':stat.get('preset','ultrafast')})
    temp.rename(target)
    if share:
        mp4=out/'view.part.mp4'
        finished=out/'view.mp4'
        assert not mp4.exists() and not finished.exists()
        vf='scale=iw:ih:in_range=full:out_range=limited:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p'
        tool('-threads','2','-i',target,'-map_chapters','-1','-vf',vf,'-c:v','libx264','-threads','3','-preset','veryfast','-crf','14',
             '-pix_fmt','yuv420p','-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709','-color_range','tv',
             '-fps_mode','passthrough','-c:a','aac','-b:a','256k','-movflags','+faststart',mp4,timeout=timeout)
        checked['mp4']=check_file(mp4,n,timeout,True)
        mp4.rename(finished)
    checked['cut_seconds']=time.perf_counter()-stamp
    save_json(out/'master.json',checked)
    return checked

if __name__=='__main__':
    folder=QA/'movies'/sys.argv[1]/sys.argv[2]
    print(master(folder,'--deep' in sys.argv,'--mp4' in sys.argv))
