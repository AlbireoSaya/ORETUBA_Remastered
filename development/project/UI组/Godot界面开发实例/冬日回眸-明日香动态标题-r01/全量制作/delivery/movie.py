"""Write one 60fps full-screen take. Three frame slots are reused by producer and consumer."""
from compose import *
import time,concurrent.futures,threading
import numpy as np
from collections import Counter
FRAMES=2340
RATE=44100
SIZE=1440*1080*3
FF=shutil.which('ffmpeg')
FP=shutil.which('ffprobe')
HIDE=subprocess.CREATE_NO_WINDOW
TRACKS=[PROJ/'actor/voice/asuka.wav',PROJ/'motion/voices/ai.ogg',PROJ/'motion/voices/hiy.ogg']
def encode(out,done):
    assert FF and FP
    folder=out/'frames'
    cmd=[FF,'-hide_banner','-v','warning','-n','-f','rawvideo','-pixel_format','rgb24','-video_size','1440x1080',
        '-framerate','60','-i','pipe:0','-i',str(TRACKS[0]),'-i',str(TRACKS[1]),'-i',str(TRACKS[2]),'-filter_complex',
        '[1:a]aresample=44100,aformat=channel_layouts=mono,apad=whole_len=551250,atrim=end_sample=551250,asetpts=PTS-STARTPTS[a];'
        '[2:a]aresample=44100,aformat=channel_layouts=mono,apad=whole_len=330750,atrim=end_sample=330750,asetpts=PTS-STARTPTS[b];'
        '[3:a]aresample=44100,aformat=channel_layouts=mono,apad=whole_len=308700,atrim=end_sample=308700,asetpts=PTS-STARTPTS[c];'
        '[a][b][c]concat=n=3:v=0:a=1,apad=whole_len=1719900,atrim=end_sample=1719900[vox]',
        '-map','0:v:0','-map','[vox]','-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p',
        '-t','39','-c:v','libopenh264','-b:v','21000k','-threads','4','-g','120','-colorspace','bt709','-color_range','tv',
        '-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-ar','44100','-b:a','160k',
        '-movflags','+faststart',str(out/'preview.mp4')]
    dump(out/'encoding.json',dict(command=cmd,ffmpeg=sha(Path(FF)),buffers=3,sources=[sha(f) for f in TRACKS]))
    with (out/'encoder.log').open('xb') as log,(out/'frames.sha256').open('x',encoding='ascii',newline='\n') as hashes:
        encoder=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log,stdout=subprocess.DEVNULL,creationflags=HIDE)
        try:
            for n in range(FRAMES):
                path=folder/(str(n%3)+'.bin')
                until=time.monotonic()+(65 if not n else 22)
                while True:
                    try:
                        if path.stat().st_size==SIZE+4:
                            with path.open('rb') as handle:
                                handle.seek(SIZE)
                                if int.from_bytes(handle.read(4),'little')==n+1:
                                    handle.seek(0)
                                    pixels=handle.read(SIZE)
                                    assert len(pixels)==SIZE
                                    break
                    except (FileNotFoundError,PermissionError):pass
                    assert not done.is_set() and time.monotonic()<until,('missing frame',n)
                    time.sleep(.002)
                ready=folder/'ack-next'
                ready.write_text(str(n+1),'ascii')
                for _ in range(400):
                    try:
                        os.replace(ready,folder/'ack')
                        break
                    except PermissionError:time.sleep(.002)
                else:raise RuntimeError('Ack timeout')
                hashes.write(hashlib.sha256(pixels).hexdigest()+'  %04d\n'%n)
                encoder.stdin.write(pixels)
        finally:
            try:encoder.stdin.close()
            finally:
                try:encoder.wait(timeout=50)
                except subprocess.TimeoutExpired:
                    encoder.kill()
                    encoder.wait()
                    raise
        assert encoder.returncode==0
def render(out,launch):
    done=threading.Event()
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        task=pool.submit(encode,out,done)
        try:result=launch()
        finally:done.set()
        task.result()
    return result
def audio(f):
    return np.frombuffer(subprocess.check_output([FF,'-v','error','-i',str(f),'-map','0:a:0','-ac','1','-ar','44100',
        '-f','f32le','pipe:1'],creationflags=HIDE),'<f4')
def check(out):
    f=out/'preview.mp4'
    meta=json.loads(subprocess.check_output([FP,'-v','error','-show_streams','-of','json',str(f)],creationflags=HIDE))
    v,a=meta['streams']
    assert (v['width'],v['height'],v['avg_frame_rate'],v['nb_frames'],v['codec_name'])==(1440,1080,'60/1','2340','h264')
    assert a['codec_name']=='aac' and a['sample_rate']=='44100' and a['channels']==1 and float(v['duration'])==39.0
    assert abs(float(a['duration'])-39.0)<.025
    actual=audio(f)
    corr=[]
    for track,start,capacity in zip(TRACKS,[0,551250,882000],[551250,330750,308700]):
        wave=audio(track)
        assert len(wave)<=capacity
        fit=float(np.corrcoef(wave,actual[start:start+len(wave)])[0,1])
        assert fit>.99,fit
        corr.append(dict(samples=len(wave),offset=start,fit=fit,source=sha(track)))
    silent=float(np.max(np.abs(actual[RATE*27:])))
    assert silent<0.00001
    trace=read(out/'probe.json')['details']['movie']['data']
    hashes=[x.split()[0] for x in (out/'frames.sha256').read_text('ascii').splitlines()]
    assert len(hashes)==len(trace)==FRAMES
    cuts=[n for n in range(1,FRAMES) if trace[n][1]!=trace[n-1][1]]
    assert cuts==[129,264,399,534,669,750,898,1050,1200,1620,1860,2100],cuts
    for n,row in enumerate(trace):
        assert row[0]==n and (row[3] == any(k-8<=n<k for k in cuts if k not in [750,1200,1620,1860,2100]))
    blink=[n for n in range(1200,1620) if trace[n][5]>.8]
    assert blink and any(trace[n][6]>0 for n in range(1200,1620))
    for n0,n1,who in [(0,750,'asu'),(750,1200,'ai'),(1200,1620,'hiy')]:
        curve=read(PROJ/f'motion/voices/{who}.json')
        for n in range(n0,n1):
            elapsed=(n-n0)/60.
            assert abs(elapsed-trace[n][2])<1e-5
            if elapsed<=float(read(PROJ/'motion/voices/index.json')[who]['duration'])-0.02:
                expected=float(np.interp(elapsed*100,np.arange(len(curve)),curve))
                assert abs(expected-trace[n][6])<0.01,(n,expected,trace[n][6])
    dump(out/'movie-check.json',dict(metadata=meta,source_correlations=corr,after27_peak=silent,glasses_closed=blink,sha256=sha(f),
        bytes=f.stat().st_size,cuts=cuts,frames=FRAMES,ids=Counter(q[1] for q in trace),active_mouth=sum(t[6]>1e-5 for t in trace),
        raw_sha256=sha(out/'frames.sha256'),distinct=len(set(hashes))))
if __name__=='__main__':
    assert re.fullmatch(r'[a-z0-9_-]+',sys.argv[1])
    check(T/sys.argv[1])

