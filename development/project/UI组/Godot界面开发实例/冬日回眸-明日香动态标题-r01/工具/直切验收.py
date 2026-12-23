"""CUT-v1. Compare actual endpoint renders with live frames, then verify the unique Windows package."""
from 直切实机 import *
import numpy as np
from PIL import Image
import hashlib,subprocess,shutil
import 立绘声音核验 as audio
LOG=E/'运行'
STILLS=E/'直切定格'
MAN=E/'冻结清单.sha256'
FILM=E/'明日香立绘.mp4'
CASES={'cut01':'sample','ctrl01':'controls','film01':'movie','perf01':'perf'}
PINS={'actor/studio.gd':'5d22be342fad26a25dd09fc8d168261d1cd0114a3d85151069a3cc127da4d065',
      'actor/rig/rig.gd':'a31b56d252d4321f22cefe4143bb7c918e7edbf757405981396e55fb59bab6f9',
      'actor/rig/sheet.gd':'b55f36767a97aff6f758d835a9bda3c65f079ae1656504685301b1bf6e2b8fd1',
      'actor/rig/sleeves.gdshader':'22811d8f06e14b75ddac59c4546f26ad2015ebcfb7a002d51fecf0357b936b42'}
assert sys.flags.optimize==0

def save(run,kind):
    ref=read(T/run/'cut-input.json')
    assert ref==dict(runner=digest(RUN),driver=digest(DRIVER),base=digest(M))
    data=receipt(run,kind)
    assert data['runner']==digest(TOOLS/'立绘实机.py')
    if kind not in ('export','native'):assert data['driver']==digest(DRIVER)
    write(LOG/(run+'.json'),data)
    for k,info in data['data'].get('records',{}).items():
        if 'png' in info:
            name=k+'.png'
            src=T/run/name
            dst=STILLS/name
            if src.is_file():
                assert not dst.exists() and digest(src)==info['png'] and src.resolve().parent==(T/run)
                src.rename(dst)
            assert digest(dst)==info['png']
    return data

def rgb(path):
    with Image.open(path) as im:
        return np.asarray(im.convert('RGB'))

def hashes(path):
    lines=path.read_text('ascii').splitlines()
    assert len(lines)==750 and all(line.endswith('  %04d'%n) for n,line in enumerate(lines))
    return [s.split()[0] for s in lines]

def execute(args):
    return subprocess.check_output(args,creationflags=subprocess.CREATE_NO_WINDOW)

def film(probes):
    old=PRIOR/'运行/编码前画面.sha256'
    previous_run=PRIOR/'运行/film01.json'
    for p in [old,previous_run,PRIOR/'明日香立绘.mp4',PRIOR/'语音导入.json']:
        assert digest(p)==AUX[p.relative_to(STUDY).as_posix()]
    folder=T/'film01'
    prev=hashes(old)
    now=hashes(folder/'frames.sha256')
    delta=[i for i in range(750) if now[i]!=prev[i]]
    assert delta==list(range(301,330))+list(range(601,630))
    former=read(previous_run)['data']['details']
    current=probes['film01']['data']['details']
    assert len(current['rows'])==750 and current['speech']==former['speech']
    for n,(a,b) in enumerate(zip(current['rows'],former['rows'])):
        assert a[:1]+a[2:]==b[:1]+b[2:] and a[1]==float(309<=n<609)
    pairs=probes['cut01']['data']['details']['pairs']
    assert [r['frame'] for r in pairs]==list(range(300,331))+list(range(600,631))
    for r in pairs:
        f=r['frame']
        assert r['reference']==r['automatic']==now[f],f
        assert r['expected']==r['pose_mix']==int(309<=f<609)
        assert abs(r['mouth']-current['speech'][f][1])<1e-7
        assert r['pending']==(f%300<9)
        if f in (308,309,608,609):assert len(r['opposite'])==64 and r['opposite']!=r['reference']
    write(E/'逐帧差量.json',dict(previous=digest(old),current=digest(folder/'frames.sha256'),
        changed=delta,unchanged=750-len(delta),speech_equal=True,clock_expression_blink_breath_equal=True,
        original_take_sha256=digest(WAV),automatic_equals_forced_equals_movie=pairs))
    shutil.copyfile(folder/'frames.sha256',LOG/'编码前画面.sha256')
    path=folder/'preview.mp4'
    if not path.is_file():path=FILM
    probe=json.loads(execute(['ffprobe','-v','error','-count_frames','-show_entries',
        'stream=codec_name,codec_type,width,height,r_frame_rate,duration,nb_read_frames,pix_fmt,color_space,channels,sample_rate',
        '-of','json',str(path)]))
    v,a=probe['streams']
    assert (v['codec_name'],v['width'],v['height'],v['r_frame_rate'],v['nb_read_frames'])==('h264',1440,1080,'60/1','750')
    assert (a['codec_name'],a['sample_rate'],a['channels'])==('aac','44100',1)
    assert float(v['duration'])==float(a['duration'])==12.5
    pts=sorted(map(float,execute(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time',
                                  '-of','csv=p=0',str(path)]).splitlines()))
    assert len(pts)==750 and all(abs(t-n/60)<1e-6 for n,t in enumerate(pts))
    def packet_hash(p):
        return hashlib.sha256(execute(['ffmpeg','-v','error','-i',str(p),'-map','0:a:0','-c:a','copy','-f','adts','pipe:1'])).hexdigest()
    aac=packet_hash(path)
    assert aac==packet_hash(PRIOR/'明日香立绘.mp4')
    fit=audio.fit(audio.decode(path),audio.source(),-20,20)
    assert fit['correlation']>.99 and fit['offset_ms']==0
    frames=sorted(int(p.stem[-4:]) for p in STILLS.glob('frame-*.png'))
    assert len(frames)==16
    select='+'.join('eq(n\\,%d)'%n for n in frames)
    cmd=['ffmpeg','-v','error','-i',str(path),'-an','-vf','select='+select,'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    decoded=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        for n in frames:
            original=rgb(STILLS/('frame-%04d.png'%n))
            assert hashlib.sha256(original.tobytes()).hexdigest()==now[n]
            data=np.frombuffer(proc.stdout.read(1080*1440*3),np.uint8).reshape(original.shape)
            d=np.abs(data.astype(np.int16)-original)
            decoded.append(dict(frame=n,mean_abs=float(d.mean()),arm_abs=float(d[400:1000,420:1000].mean())))
        assert proc.stdout.read(1)==b'' and proc.wait(timeout=10)==0
    assert max(r['arm_abs'] for r in decoded)<6
    if path!=FILM:
        assert not FILM.exists() and path.resolve().parent==folder and FILM.resolve().parent==E
        path.rename(FILM)
    write(E/'视频核验.json',dict(video=v,audio=a,sha256=digest(FILM),bytes=FILM.stat().st_size,distinct_raw=len(set(now)),
        pts_step_s=1/60,identical_adts_to_previous=aac,audio_fit=fit,decoded=decoded))
    print('A-v2',len(delta),'changes. All',len(pairs),'frames match actual pure render. Preview',digest(FILM),flush=True)

def preflight():
    validate('sample')
    assert source()==OLD|PINS and changes()==set(PINS)
    probes={r:save(r,m) for r,m in CASES.items()}
    keys=probes['ctrl01']['data']['details']['keys']
    by={r['key']:r for r in keys}
    for name,init in [('raise',0),('lower',1),('step',1)]:
        assert by[name+'8']['shown']==init and by[name+'9']['shown']==1-init
    assert len(keys)==81 and all(k['shown'] in (0,1) for k in keys)
    assert all(by['taps2_'+str(k)]['shown']==0 for k in range(1,19))
    assert all(by['taps3_'+str(k)]['shown']==int(k>=15) for k in range(1,19))
    assert by['raise8']['playing'] and by['raise8']['blink']>.99 and by['raise8']['mouth']>.01
    assert by['raise8']['blend']<by['raise9']['blend']<1 and by['raise14']['blend']==1
    real=probes['perf01']['data']['details']
    ms=np.asarray(real['frame_usec'])/1000
    turns=[]
    for n,series in enumerate(real['turns']):
        i=next(i for i,row in enumerate(series) if row[1]==1-n%2)
        assert series[i-1][0]<.15 and series[i][0]>=.15-1e-9
        turns.append(dict(first_new=i+1,last_old_s=series[i-1][0],first_new_s=series[i][0]))
    assert len(turns)==4 and len(ms)==120
    assert all(real[k] for k in ('studio_freed','rig_freed','voice_freed'))
    write(E/'正常播放.json',dict(frames=len(ms),fps=1000/float(ms.mean()),p95_ms=float(np.quantile(ms,.95)),
        peak_ms=float(ms.max()),turns=turns,controls=len(keys)))
    film(probes)
    files=['视频核验.json','逐帧差量.json','正常播放.json','明日香立绘.mp4','运行/编码前画面.sha256']
    write(E/'预检.json',dict(controls='ctrl01',source=source(),receipts=CASES,cut_runner=digest(RUN),cut_probe=digest(DRIVER),
        evidence={k:digest(E/k) for k in files}))

def freeze():
    label=read(T/'deployment.json')['label']
    info=save(label,'export')
    dep=read(T/label/'result.json')['deployment']
    assert source()==OLD|PINS and dep['previous']==BASE['Windows/AsukaMotion.pck'] and dep['current']==digest(PACK)
    inv={'project/'+k:v for k,v in source().items()}|{'Windows/'+k:v for k,v in info['package'].items()}
    diff=sorted(k for k,v in inv.items() if BASE.get(k)!=v)
    assert set(diff)=={'Windows/AsukaMotion.pck'}|{'project/'+k for k in PINS}
    assert len(inv)==192 and inv.keys()==BASE.keys()
    lines=''.join(f'{v}  {k}\n' for k,v in sorted(inv.items())).encode()
    if MAN.exists():assert MAN.read_bytes()==lines
    else:MAN.write_bytes(lines)
    delta=read(T/label/'pack-delta.json')
    write(E/'部署.json',dict(baseline=digest(M),manifest=digest(MAN),inputs=len(inv),changes=diff,entry_delta=delta,
        deployment=dep,bytes=PACK.stat().st_size,difference=PACK.stat().st_size-50949072))
    print(digest(MAN),digest(PACK),PACK.stat().st_size,list(delta))

def native(label='native01'):
    info=save(label,'native')
    ev=info['events']
    assert [e['action'] for e in ev]==['key=0x30','mark','key=0x09','mark','key=0x09','mark','key=0x1b','mark','close']
    assert len({x['window']['hwnd'] for x in ev})==1
    def mark(j):
        return int(re.search(r'MovieWriter: Frame (\d+)',ev[j]['window']['title'])[1])
    directory=T/label/'stills'
    files=sorted(directory.glob('view*.png'))
    assert len(files)>mark(7) and len(files)<256
    rows=[]
    prev=None
    for i,file in enumerate(files):
        assert file.name==f'view{i:08d}.png'
        pic=rgb(file).astype(np.int16)
        assert pic.shape==(810,1080,3)
        arm=pic[300:750,315:750]
        mouth=pic[245:293,502:580]
        red=(mouth[:,:,0]>140)&(mouth[:,:,0]-mouth[:,:,1]>62)&(mouth[:,:,1]<160)
        rows.append(dict(frame=i,png=digest(file),red=int(red.sum()),arm_abs=None if prev is None else float(np.abs(prev-arm).mean())))
        prev=arm
    # Scene boundaries have a much greater impact on the arm region than either cut.
    changes=[r['frame'] for r in rows[1:] if r['arm_abs']>50]
    assert len(changes)==2
    entry,exit=changes
    assert abs(entry-mark(0))<=2 and abs(exit-mark(6))<=2
    cuts=[r['frame'] for r in rows[entry+1:exit] if r['arm_abs']>12]
    assert len(cuts)==2 and all(0<=f-mark(j)<=3 for f,j in zip(cuts,[2,4]))
    speech=read(LOG/'film01.json')['data']['details']['speech']
    active=rows[entry:exit]
    assert 25<=len(active)<90
    for k,r in enumerate(active):r['expected_mouth']=speech[k*5][1]
    corr=float(np.corrcoef([r['red'] for r in active],[r['expected_mouth'] for r in active])[0,1])
    assert corr>.90
    wav=directory/'view.wav'
    mono=audio.decode(wav,2)
    fit=audio.fit(mono[:round(exit*audio.RATE/12)],audio.source(),round(entry*100/12)-25,round(entry*100/12)+25)
    tail=mono[round((exit/12+.22)*audio.RATE):]
    assert len(tail)>.2*audio.RATE and np.max(np.abs(tail))<.0001
    assert fit['correlation']>.9 and abs(fit['offset_ms']-entry*1000/12)<20
    fit.update(sha256=digest(wav),start_frame=entry,leave_frame=exit,post_exit_peak=float(max(abs(tail))),
               duration_s=len(mono)/audio.RATE,energy_10ms=np.round(audio.rms(mono),6).tolist())
    write(E/'实包声音.json',fit)
    folder=E/'Windows'
    folder.mkdir(exist_ok=True)
    selection={'抬手前':cuts[0]-1,'抬手后':cuts[0],'收手前':cuts[1]-1,'收手后':cuts[1],
        '开口':max(active,key=lambda r:r['red'])['frame'],'返回夏景':mark(7)-1}
    if selection['开口'] in cuts or selection['开口']+1 in cuts:
        selection['开口']=max(active[:cuts[0]-entry-2],key=lambda r:r['red'])['frame']
    for key,f in selection.items():
        dst=folder/(key+'.png')
        if not dst.exists():shutil.copyfile(files[f],dst)
        assert digest(dst)==rows[f]['png']
    write(E/'实包画面.json',dict(fps=12,entry=entry,leave=exit,cuts=cuts,selection=selection,
        pixels='mouth RGB x[502,580) y[245,293) red>140 red-green>62 green<160',
        arm='mean absolute change x[315,750) y[300,750)',red_vs_expected=corr,frames=rows))
    print('Native',selection,'mouth',corr,'audio',fit['correlation'],'post-exit',fit['post_exit_peak'])

if __name__=='__main__':
    LOG.mkdir(exist_ok=True)
    STILLS.mkdir(exist_ok=True)
    {'preflight':preflight,'freeze':freeze,'native':native}[sys.argv[1]]()

