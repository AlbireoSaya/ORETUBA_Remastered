"""WINGS15-Actor-Occlusion. Verify both 60 Hz gesture sweeps and the single deployment."""
from pathlib import Path
import hashlib,io,json,re,shutil,subprocess,sys
import numpy as np
from PIL import Image

sys.dont_write_bytecode=True
from 立绘实机 import E, T, STUDY, ROOT, PROJECT, PACKAGE, BASE, IDS, OLD, M, guard, digest, read, receipt, source, write, original_verify, META, NEW, WAV, RIG, A1
assert sys.flags.optimize==0
LOG=E/'运行'
LOG.mkdir(exist_ok=True)
PREV=STUDY/'证据/明日香柔化'
OLD_RUN=ROOT/'临时/Wingless-15-Actor-Silk/release'
MAN=E/'冻结清单.sha256'

def save(label,mode):
    data=receipt(label,mode)
    write(LOG/(label+'.json'),data)
    return data

def copy_exact(a,b):
    assert a.is_file() and not b.is_symlink()
    if not b.exists():shutil.copyfile(a,b)
    assert digest(a)==digest(b)

def art():
    entries={}
    for p in sorted((PROJECT/'art/actor').rglob('*.png')):
        cfg=p.with_suffix('.png.import').read_text('utf8')
        assert 'compress/mode=0' in cfg and 'process/premult_alpha=false' in cfg
        tex=PROJECT/re.search(r'path="res://([^"]+)"',cfg)[1]
        raw=tex.read_bytes()
        offset=raw.find(b'RIFF')
        assert offset>0 and raw[offset+8:offset+16]==b'WEBPVP8L'
        a=np.asarray(Image.open(p).convert('RGBA'))
        b=np.asarray(Image.open(io.BytesIO(raw[offset:])).convert('RGBA'))
        assert a.shape==b.shape
        delta=np.any(a!=b,axis=2)
        alpha=int(np.sum(a[:,:,3]!=b[:,:,3]))
        max_alpha=int(a[:,:,3][delta].max(initial=0))
        assert not alpha and max_alpha<=19
        face=None
        if p.name in ('asu02.png','asu02j.png'):
            face=int(delta[160:350,345:558].sum())
            assert face==0
        else:assert not delta.any()
        entries[p.name]=dict(source=digest(p),texture=digest(tex),width=a.shape[1],height=a.shape[0],
           rgb_variation=int(delta.sum()),highest_changed_alpha=max_alpha,alpha_variation=alpha,
           eye_mouth_variation=face,encoding='VP8L',premultiply=False,source_bytes=p.stat().st_size,texture_bytes=len(raw))
    assert len(entries)==6
    write(E/'纹理核对.json',entries)

def titles(label):
    prev=OLD_RUN/'titles01'
    old=read(PREV/'标题同相位.json')['scenes']
    assert read(prev/'result.json')['after']==OLD
    data=save(label,'sample')
    assert len(data['data']['records'])==30
    assert data['data']['records']==read(PREV/'运行/titles01.json')['data']['records']
    results={}
    for scene in IDS:
        d={}
        for key in ['title','at-207']:
            file=scene+'-'+key+'.png'
            assert digest(prev/file)==old[scene][key]==digest(T/label/file),file
            d[key]=digest(T/label/file)
        results[scene]=d
    write(E/'标题同相位.json',dict(t=2.07,source=digest(PREV/'标题同相位.json'),scenes=results))
    print('15x2 title scene samples are identical')

def freeze(label):
    current=source()
    assert current.keys()==OLD.keys()|NEW|META
    changes={k for k in OLD if current[k]!=OLD[k]}
    assert RIG<=changes<=guard.MUTABLE
    inv={'project/'+k:v for k,v in current.items()}|{'Windows/'+p.name:digest(p) for p in PACKAGE.iterdir()}
    assert len(inv)==len(current)+5 and inv['Windows/AsukaMotion.exe']==BASE['Windows/AsukaMotion.exe']
    pack=PACKAGE/'AsukaMotion.pck'
    original_verify(pack,current)
    data=save(label,'export')
    dep=read(T/label/'result.json')['deployment']
    assert dep['previous']==BASE['Windows/AsukaMotion.pck'] and dep['current']==digest(pack) and dep['exe_unchanged']
    content=''.join(f'{v}  {k}\n' for k,v in sorted(inv.items())).encode()
    if MAN.exists():assert MAN.read_bytes()==content
    else:MAN.write_bytes(content)
    pack_data=guard.inventory(pack)
    changed=sorted(k for k,v in inv.items() if BASE.get(k)!=v)
    assert set(changed)=={'project/'+k for k in changes|NEW|META}|{'Windows/AsukaMotion.pck'}
    summary=dict(baseline=digest(M),manifest=digest(MAN),source=len(current),items=len(inv),
                 changed=changed,deployment=dep,package_bytes=pack.stat().st_size,
                 change_bytes=pack.stat().st_size-49816620,entry_changes=read(T/label/'pack-delta.json'),
                 entries=len(pack_data),files={n:info for n,info in pack_data.items() if 'actor/' in n or
                    any('/'+k+'.png-' in n for k in ['asu02','asu02j','asu02c_face','asu02n_face','asu02a_fringe','bg41'])})
    write(E/'部署.json',summary)
    print(len(inv),digest(MAN),pack.stat().st_size,digest(pack))

CAP=E/'过渡定格'
CAP.mkdir(exist_ok=True)

def sample_path(label,key):
    path=T/label/(key+'.png')
    if path.is_file():return path
    return (E/'按键定格' if label.startswith('ctrl') else CAP)/path.name

def rgb(path):
    with Image.open(path) as pic:
        assert pic.size==(1440,1080)
        return np.asarray(pic.convert('RGB'))

def rgb_sha(path):
    return hashlib.sha256(rgb(path).tobytes()).hexdigest()

def palm_checks(marks,ims,art):
    # Measure a small patch centred on a physical mesh vertex, never a fixed
    # screen coordinate. The reference is the original opaque ASU02J skin.
    if 'palm' not in marks:return {'status':'back'}
    center=marks['palm']
    x,y=map(round,center['stage'])
    sx,sy=map(round,center['src'])
    size=4
    if not(size<=x<1440-size and size<=y<1080-size):
        return {'status':'outside','xy':[x,y]}
    reference=art[sy-size:sy+size+1,sx-size:sx+size+1]
    assert reference[:,:,3].min()==255
    mean=reference[:,:,:3].mean(axis=(0,1))
    peaks=[]
    for im in ims:
        patch=im[y-size:y+size+1,x-size:x+size+1]
        peaks.append(float(np.max(np.abs(patch-mean))))
    return {'status':'onscreen','xy':[x,y],'src':[sx,sy],'source_rgb':mean.tolist(),'max_channel_error':peaks}

def compare(label,records):
    assert digest(PREV/'运行/silk01.json')=='7dbc22338837d75c381fcd39301296e2137c655f6e7494e50130276bdb08d88d'
    earlier=read(PREV/'运行/silk01.json')['data']['records']
    assert read(OLD_RUN/'silk01/result.json')['after']==OLD
    review={'steady':{},'directions':{},'problem_frames':{},'expressions_ms':{}}
    with Image.open(PROJECT/'art/actor/face/asu02j.png') as im: art=np.asarray(im.convert('RGBA'))
    for stamp in [0,950,3700,4950,5000,7000,8250]:
        key='at-%05d'%stamp
        assert records[key]['png']==earlier[key]['png']==digest(sample_path(label,key)),key
        review['steady'][key]=records[key]['png']
    for start in (300,600):
        previous={}
        rows=[]
        for n in range(31):
            frame=start+n
            x=n/30
            mix=x*x*(3-2*x)
            if start==600:mix=1.-mix
            keys=['frame-%04d'%frame,'sharp-%04d'%frame]
            a,b=[records[k] for k in keys]
            assert a['actor_state']==b['actor_state'] and a['points']==b['points']
            assert a['foreground']==b['foreground']
            assert a['motion_blur'] and not b['motion_blur']
            state=a['actor_state']
            assert abs(state['t']-frame/60)<1e-6 and abs(state['pose_mix']-mix)<.00015
            ims=[rgb(sample_path(label,k)) for k in keys]
            diff=np.any(ims[0]!=ims[1],axis=2)
            if n in (0,30):assert not diff.any()
            assert not diff[148:389,579:848].any() and not diff[:,:250].any() and not diff[:,1200:].any()
            row={'frame':frame,'mix':state['pose_mix'],'blur_pixels':int(diff.sum())}
            row['palm']=palm_checks(a['foreground'],ims,art)
            for tag,img in zip(['normal','sharp'],ims):
                roi=img[400:1000,420:1000].astype(np.int16)
                if tag in previous:row[tag+'_roi_rgb_mae']=float(np.abs(roi-previous[tag]).mean())
                previous[tag]=roi
            rows.append(row)
            if frame in (312,618):
                stamp=round(frame*1000/60)
                stem='at-%05d'%stamp
                old=PREV/'过渡定格'/(stem+'.png')
                assert digest(old)==earlier[stem]['png']
                d=np.any(ims[0]!=rgb(old),axis=2)
                y,x=np.where(d)
                face=int(d[148:389,579:848].sum())
                background=int(d[:,:250].sum()+d[:,1200:].sum()+d[:78,250:1200].sum())
                assert len(x)>1000 and face==0 and background==0,(stem,face,background)
                assert a['points']==earlier[stem]['points']
                report=dict(frame=frame,clock_ms=stamp,mix=state['pose_mix'],points_match=True,
                    previous=digest(old),normal=a['png'],sharp=b['png'],changed=int(d.sum()),
                    bounds_xyxy=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)],
                    face=face,background_strips=background)
                for k in ['wind-off','breath-off']:
                    probe=records[k+'-%05d'%stamp]
                    assert probe['png']!=a['png'] and abs(probe['actor_state']['pose_mix']-state['pose_mix'])<1e-6
                    report[k]=probe['png']
                review['problem_frames'][stamp]=report
        review['directions'][start]=rows
        visible=[d['palm'] for d in rows if d['palm']['status']=='onscreen']
        assert len(visible)>12 and max(max(p['max_channel_error']) for p in visible)<8.0
    for stamp in [2150,3850,7650]:
        rows=[]
        for delta in [0,115,230]:
            key='at-%05d'%(stamp+delta)
            v=records[key]['actor_state']['expression_mix']
            assert earlier[key]['png']==records[key]['png'] and abs(v-delta/230)<.00015
            rows.append([stamp+delta,v])
        review['expressions_ms'][stamp]=rows
    for key in records:
        src=sample_path(label,key)
        dst=CAP/src.name
        if src!=dst:
            assert src.resolve().parent==(T/label).resolve() and dst.resolve().parent==CAP.resolve() and not dst.exists()
            src.rename(dst)
        assert digest(dst)==records[key]['png']
    write(E/'动作对照.json',review)
    print('Steady and paired motion',len(review['steady']),[v['bounds_xyxy'] for v in review['problem_frames'].values()])

def tests(sample,ctrl,perf):
    for label,mode in ((sample,'sample'),(ctrl,'controls'),(perf,'perf')):
        info=save(label,mode)
        if mode=='perf':
            det=info['data']['details']
            speeds=np.asarray(det['frame_usec'],dtype=np.float64)/1000.
            assert len(speeds)>40 and det['rig_freed'] and det['studio_freed']
            cache=det['cached']
            assert len(cache['before'])==6 and not any(cache['before']) and not any(cache['after']) and all(cache['active'])
            capture=dict(n=len(speeds),duration_s=speeds.sum()/1000,fps=1000/speeds.mean(),
                median_ms=np.median(speeds),p95_ms=np.quantile(speeds,0.95),max_ms=speeds.max(),
                rss=info['metrics']['rss'],entry_ms=det['entry_us']/1000)
            manual=det['manual_usec']
            assert len(manual)==6 and all(len(row)>=3 for row in manual)
            vals=np.asarray([v for row in manual for v in row],dtype=np.float64)/1000.
            capture['manual']=dict(frames=[len(row) for row in manual],fps=1000/vals.mean(),
                median_ms=np.median(vals),p95_ms=np.quantile(vals,0.95),max_ms=vals.max())
            from 立绘声音核验 import verify_bus
            verify_bus(T/label,det)
            write(E/'正常播放.json',capture)
            print(capture)
            continue
        for k,rec in info['data']['records'].items():
            assert digest(sample_path(label,k))==rec['png']
        records=info['data']['records']
        if mode=='sample':
            assert len(records)==183
            assert records['at-00950']['actor_state']['blink']==1
            for stamp in ['frame-0315','frame-0615']:assert abs(records[stamp]['actor_state']['pose_mix']-.5)<.0001
            for stamp in ['at-02265','at-03965','at-07765']:assert abs(records[stamp]['actor_state']['expression_mix']-.5)<.0001
            compare(label,records)
        else:
            assert records['turn_pause']['png']==records['turn_held']['png']!=records['turn_step']['png']
            assert records['paused']['png']==records['held']['png']!=records['step']['png']
            assert records['winter_frozen']['png']==records['winter_return']['png']
            assert records['group']['scene_index']==14 and records['summer']['scene_index']==0
            assert records['second_return']['scene_index']==1
            for k in ['expression_right','expression_left','arm_forward','arm_reverse']:
                rows=info['data']['details'][k]
                assert len(rows)==(16 if k.startswith('expression') else 32)
                assert max(abs(v-w) for _,_,v,w in rows)<0.00015
                assert max(abs(n/60.-t) for n,t,_,_ in rows)<0.0001
            out=E/'按键定格'
            out.mkdir(exist_ok=True)
            for key,record in records.items():
                src=sample_path(label,key)
                dst=out/src.name
                if src!=dst:
                    assert src.resolve().parent==(T/label).resolve() and dst.resolve().parent==out.resolve() and not dst.exists()
                    src.rename(dst)
                assert digest(dst)==record['png']

def video(label):
    file=T/label/'preview.mp4'
    movie=E/'明日香立绘.mp4'
    if not file.is_file():file=movie
    info=save(label,'movie')
    seq=info['data']['details']['rows']
    assert len(seq)==750 and all(abs(row[0]-n/60.)<0.0001 for n,row in enumerate(seq))
    sha=T/label/'frames.sha256'
    hashes=[s.split()[0] for s in sha.read_text('ascii').splitlines()]
    assert len(hashes)==750 and all(a!=b for a,b in zip(hashes,hashes[1:]))
    assert seq[57][4]==1 and seq[300][1]<.001 and seq[330][1]>.999 and seq[600][1]>.999 and seq[630][1]<.001
    for start,flip in [(300,False),(600,True)]:
        for i in range(31):
            x=i/30.
            val=x*x*(3-2*x)
            assert abs(seq[start+i][1]-(1-val if flip else val))<.00015
    for start in [129,231,459]:
        for i in range(1,15):  # The first elapsed step is 1/60 after the nominal boundary.
            x=min(1.,i/(60*.23))
            assert abs(seq[start+i][3]-x*x*(3-2*x))<.00015
    prev=[row.split()[0] for row in (PREV/'运行/编码前画面.sha256').read_text('ascii').splitlines()]
    assert digest(PREV/'运行/编码前画面.sha256')=='eb6335916538531d79d31726454e720d8aa18948c9680e5972c0c609e319108f'
    assert len(prev)==len(hashes)
    assert seq==read(PREV/'运行/film01.json')['data']['details']['rows']
    base=[s.split()[0] for s in (A1.parent/'编码前画面.sha256').read_text().splitlines()]
    assert len(base)==750 and (A1.parent/'排除嘴部.sha256').read_bytes()==(T/label/'nonmouth.sha256').read_bytes()
    samples=[]
    for n in list(range(300,331))+list(range(600,631)):
        assert rgb_sha(CAP/('frame-%04d.png'%n))==base[n],n
        samples.append(n)
    changed=[n for n,(a,b) in enumerate(zip(prev,base)) if a!=b]
    lips=[n for n,(a,b) in enumerate(zip(base,hashes)) if a!=b]
    speech=info['data']['details']['speech']
    assert len(speech)==750 and len(lips)>100
    assert all(speech[n][1]>0.0 for n in lips)
    assert all(abs(t-n/60)<0.0001 and abs(clock-t)<0.0001 and active for n,(t,m,clock,playing,active) in enumerate(speech))
    from 立绘声音核验 import compare_speech
    compare_speech(CAP,speech,hashes,base,file)
    copy_exact(T/label/'nonmouth.sha256',LOG/'排除嘴部.sha256')
    intended=set(i for start,length in [(300,30),(600,30)] for i in range(start+1,start+length))
    assert not set(changed)-intended,sorted(set(changed)-intended)
    write(E/'逐帧差量.json',dict(previous=digest(PREV/'运行/编码前画面.sha256'),changed=changed,unchanged=750-len(changed),windows=sorted(intended),motion_clock_identical=True,matching_stills=samples,lips_only=lips,unchanged_after_voice=750-len(lips),nonmouth_matches=750))
    assert {i[2] for i in seq}=={0,1,2}
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries',
        'stream=codec_name,codec_type,width,height,r_frame_rate,duration,nb_read_frames,pix_fmt,color_space,bit_rate',
        '-of','json',str(file)],creationflags=subprocess.CREATE_NO_WINDOW))
    assert [s['codec_type'] for s in probe['streams']]==['video','audio']
    track=probe['streams'][1]
    assert track['codec_name']=='aac' and abs(float(track['duration'])-12.5)<.01
    stream=probe['streams'][0]
    assert stream['width']==1440 and stream['height']==1080 and stream['r_frame_rate']=='60/1'
    assert int(stream['nb_read_frames'])==750 and float(stream['duration'])==12.5
    assert stream['codec_type']=='video' and stream['codec_name']=='h264'
    pts=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'packet=pts_time','-of','csv=p=0',str(file)],creationflags=subprocess.CREATE_NO_WINDOW)
    times=sorted(float(line) for line in pts.splitlines())
    assert len(times)==750 and max(abs(t-n/60) for n,t in enumerate(times))<.000001
    # Compare decoded frames to original engine stills independently of the lossless checks.
    cmd=['ffmpeg','-hide_banner','-v','error','-i',str(file),'-an','-vf',
         'select=between(n\\,300\\,330)+between(n\\,600\\,630)','-fps_mode','passthrough',
         '-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    decoded=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        for frame in samples:
            raw=proc.stdout.read(1440*1080*3)
            arr=np.frombuffer(raw,np.uint8).reshape(1080,1440,3)
            # Outside the speech patch this remains the lossless silent reference.
            target=rgb(CAP/('frame-%04d.png'%frame))
            delta=np.abs(arr.astype(np.int16)-target)
            decoded.append(dict(frame=frame,rgb_mae_vs_silent=float(delta.mean()),arm_mae=float(delta[400:1000,420:1000].mean())))
        assert proc.stdout.read(1)==b'' and proc.wait(timeout=20)==0
    write(E/'视频定格.json',decoded)
    if file!=movie:
        assert file.resolve().parent==(T/label).resolve() and not movie.exists() and movie.resolve().parent==E.resolve()
        file.rename(movie)
    copy_exact(sha,LOG/'编码前画面.sha256')
    settings=read(T/label/'encoding.json')
    settings['cmd'][0]='ffmpeg'
    settings['cmd'][-1]='preview.mp4'
    settings['cmd']=[k.replace(str(WAV),'res://actor/voice/asuka.wav') for k in settings['cmd']]
    report=dict(sha256=digest(movie),bytes=movie.stat().st_size,stream=stream,audio=track,settings=settings,
        input_frames=len(hashes),distinct_rgb=len(set(hashes)),loop_seconds=12.5,
        pts_step_s=1/60,decoded_frames=len(decoded),max_arm_mae=max(s['arm_mae'] for s in decoded))
    write(E/'视频核验.json',report)
    print(report['sha256'],report['bytes'],stream)

def native(label):
    info=save(label,'native')
    ev=info['events']
    assert [i['action'] for i in ev]==['key=0x30','mark','key=0x09','mark','key=0x27','mark','key=0x09','mark','key=0x56','mark','key=0x56','mark','key=0x1b','mark','close']
    assert len({i['window']['hwnd'] for i in ev})==1
    folder=E/'Windows'
    folder.mkdir(exist_ok=True)
    log=[]
    for j,key in enumerate(['背手','扶颌','切换表情','收手','静音','重新发声','返回夏景']):
        n=int(re.search(r'MovieWriter: Frame (\d+)',ev[j*2+1]['window']['title'])[1])-1
        raw=T/label/'stills'/f'view{n:08d}.png'
        with Image.open(raw) as im:
            assert im.size==(1080,810)
            im.verify()
        copy_exact(raw,folder/(key+'.png'))
        log.append(dict(key=ev[j*2]['action'],action=key,frame=n,sha256=digest(raw)))
    assert len(set(i['sha256'] for i in log))==7
    for j,key in [(1,'抬手中途'),(3,'收手中途')]:
        first=int(re.search(r'MovieWriter: Frame (\d+)',ev[j*2]['window']['title'])[1])
        n=first+3
        assert n<log[j]['frame']
        raw=T/label/'stills'/f'view{n:08d}.png'
        with Image.open(raw) as im:
            assert im.size==(1080,810)
            im.verify()
        copy_exact(raw,folder/(key+'.png'))
        log.append(dict(key=ev[j*2]['action'],action=key,frame=n,sha256=digest(raw)))
    assert len(set(i['sha256'] for i in log))==9
    from 立绘声音核验 import verify_native
    verify_native(T/label,ev)
    write(E/'Windows帧核对.json',log)
    print('Native frames',[v['frame'] for v in log])

if __name__=='__main__':
    assert (len(sys.argv) in (2,7) and sys.argv[1]=='preflight') or (len(sys.argv) in (2,3) and sys.argv[1]=='deployed')
    if sys.argv[1]=='preflight':
        art()
        sample,ctrl,perf,scene,film=[s.strip() for s in sys.argv[2:]] or ['pose01','ctrl01','perf01','titles01','film01']
        tests(sample,ctrl,perf)
        titles(scene)
        video(film)
        runs={sample:'sample',ctrl:'controls',perf:'perf',scene:'sample',film:'movie'}
        evidence=['视频核验.json','动作对照.json','逐帧差量.json','正常播放.json','标题同相位.json','明日香立绘.mp4','运行/编码前画面.sha256','纹理核对.json','语音输入.json','语音导入.json','口型核对.json','引擎声音.json']
        write(E/'预检.json',dict(source=source(),controls=ctrl,receipts=runs,evidence={k:digest(E/k) for k in evidence}))
    else:
        freeze(read(T/'deployment.json')['label'])
        native(sys.argv[2] if len(sys.argv)==3 else 'native01')

