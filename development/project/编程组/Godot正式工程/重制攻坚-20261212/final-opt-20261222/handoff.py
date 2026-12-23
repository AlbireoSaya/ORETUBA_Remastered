"""J1 film-to-story handoff, including the dark fade on the 1440x1080 reader.
Never alter an in/out point here. A late visibility poll is accepted only
with the actual adjacent pixels and stereo ticks from the same MovieWriter.
"""
from paths import *
from cut import tool, FF, PROBE, run, watch_stop,sp
import re
import numpy as np

def windows(path,shift,ref,source):
    prefix=['-f','s32le','-ar','48000','-ac','2'] if path.suffix=='.s32' else []
    def mono(name,opts,at=0):
        filt=f'atrim=start_sample={at}:end_sample={at+96000},asetpts=N/SR/TB,' if opts or name.suffix=='.mkv' else ''
        buf=tool(*opts,'-threads','1','-i',name,'-map','0:a:0','-af',filt+'highpass=f=140','-t','2','-ar','8000','-ac','1','-f','f32le','-')
        return np.frombuffer(buf,'<f4').astype('f8')
    assert source.startswith('res://media/')
    relative=source.removeprefix('res://')
    assert re.fullmatch('media/[0-9a-f]{2}/[0-9a-f]{64}[.](ogg|wav)',relative)
    voice=SRC/'formal_data'/relative
    assert voice.resolve(True)==voice and voice.parent.name==voice.stem[:2] and digest(voice)==voice.stem
    sample=mono(voice,[])
    mix=mono(path,prefix,shift*800)
    measured=[]
    for at in (480,2720,5280):
        probe=sample[at:at+3040]
        if probe.size<2100 or np.sqrt(np.mean(probe**2))<.005:continue
        expected=round(ref/60*8000)+at
        first=max(0,expected-880)
        source=mix[first:expected+probe.size+880]
        assert len(source)>=len(probe)
        sums=np.cumsum(np.r_[0.,source*source])
        energy=np.maximum(1.e-16,sums[probe.size:]-sums[:-probe.size])
        curve=np.correlate(source,probe,'valid')/(np.linalg.norm(probe)*np.sqrt(energy))
        best=int(np.argmax(curve))
        measured.append({'at_ms':at//8,'lag_ms':(first+best-expected)/8,'rho':round(float(curve[best]),5)})
    assert any(m['rho']>=.78 and abs(m['lag_ms'])<=110 for m in measured),('First dialogue voice did not match',measured)
    return {'source':voice.stem,'windows':measured}

def trace(job,spec,terminal,events,item,cut,end):
    name=item['id']
    assert item['kind']=='movie' and item['end_frame_exclusive']==cut+1 and item['start_frame']<cut
    assert re.fullmatch('[0-9a-f]{64}[.]mp4',name) and job.get('required_movie',name)==name
    film=GAME/'formal_data/media'/name[:2]/name
    assert film.resolve(True)==film and digest(film)==film.stem and Path(item['resource'])==film
    begin,=[e for e in events if e['event']=='movie_begin' and e['frame']==item['start_frame'] and e['movie_id']==name]
    assert begin['resource']==item['resource'] and begin['stream_seconds']==item['stream_seconds']
    sequence=[e for e in events[events.index(begin):] if e['frame']<=cut+1 and e['event'] in
              ('movie_begin','movie_return','boundary','scene_boundary','dialogue','movie_gone')]
    assert [e['event'] for e in sequence]==['movie_begin','movie_return','scene_boundary','dialogue','movie_gone']
    _,ret,boundary,line,gone=sequence
    ref=line['reference']
    assert ret['status']=='ended' and ret['frame']==line['frame']==boundary['frame']==boundary['start_frame']==cut
    assert gone['frame']==cut+1 and gone['movie_id']==name and gone['reference']==ref and boundary['kept'] is True
    assert gone['last_position']==item['last_position'] and abs(gone['last_position']-begin['stream_seconds'])<=2/60
    assert ref['source']+':'+ref['scene']==spec['scene_key']
    assert all(boundary['reference'][k]==ref[k] for k in ('source','scene','visit_id','epoch'))
    assert line['voice_active'] and line['voice_path']
    track,=[v for v in terminal['tracks'] if v['channel']=='voice' and cut<=v['start']<=cut+1
            and v['scene']==ref['scene'] and v['step']==ref['step'] and v['path']==line['voice_path']]
    complete,=[e for e in events if e['event']=='line_complete' and e['reference']==ref and e['kept']]
    assert track['end']-1==complete['last_voice_frame'] and track['end']<=complete['frame']<end
    assert cut<=complete['fully_visible_frame']<=complete['frame']
    info=json.loads(run([PROBE,'-v','error','-select_streams','v:0','-show_entries','stream=nb_frames,width,height,duration','-of','json',film]))
    movie,=info['streams']
    assert movie['width']*9==movie['height']*16 and int(movie['nb_frames'])==ret['frames_submitted']
    assert abs(float(movie['duration'])-(cut-item['start_frame'])/60)<=2/60
    return film,track,complete,{'film':name,'submitted':ret['frames_submitted'],'episode_start':item['start_frame'],'story_start':cut,
                                'gone_poll':gone['frame'],'first_line':ref,'first_line_complete':complete['frame']}

def gray(*args):
    buf=tool(*args,'-an','-threads:v','1','-pix_fmt','gray','-c:v','rawvideo','-fps_mode','passthrough','-f','rawvideo','-')
    return np.frombuffer(buf,'u1')

def full_frame(video,index):
    assert index>=0
    seconds=max(0,index//60-1)
    i=index-60*seconds
    data=gray('-ss',str(seconds),'-threads','2','-i',video,'-vf',f'trim=start_frame={i}:end_frame={i+1},format=gray','-frames:v','1')
    return data.reshape(1080,1440).astype('f4')

def proof_frames(folder,pair,cut):
    result=[]
    assert len(pair)==2
    for i,(stamp,name) in enumerate(zip(pair,['cut-before.raw','cut-at.raw'])):
        p=folder/name
        channels=stamp['channels']
        assert stamp['file']==name and stamp['frame']==cut-1+i and channels in (3,4)
        assert p.resolve(True)==p and p.stat().st_nlink==1 and p.stat().st_size==1440*1080*channels+6400
        packet=p.read_bytes()
        assert sha(packet)==stamp['sha']
        decoded=sp.run([str(FF),'-v','error','-xerror','-filter_threads','1','-f','rawvideo','-pix_fmt',
                'rgb24' if channels==3 else 'rgba','-s','1440x1080','-i','pipe:0','-frames:v','1','-vf','format=gray',
                '-threads:v','1','-f','rawvideo','pipe:1'],input=packet[:-6400],capture_output=True,
                timeout=30,check=True,creationflags=sp.CREATE_NO_WINDOW)
        surface=np.frombuffer(decoded.stdout,'u1').reshape(1080,1440).astype('f4')
        tick=packet[-6400:]
        result.append((surface,tick))
    return result

def pcm(path,i):
    if path.suffix=='.mkv':
        return tool('-i',path,'-map','0:a:0','-af',f'atrim=start_sample={800*i}:end_sample={800*i+800}','-f','s32le','-')
    with path.open('rb') as source:
        source.seek(i*6400)
        return source.read(6400)

def measure(folder,stream,terminal,film,track,complete,report):
    cut=report['story_start']
    ready=(folder/'master.mkv').exists()
    path=folder/('master.mkv' if ready else 'frames.mkv')
    sound=path if ready else folder/'mix.s32'
    offset=cut-(terminal['start'] if ready else stream['first_index'])
    assert offset>=0
    out=full_frame(path,offset)
    stamped=False
    if cut==stream['first_index']:
        (last,prior),(first,current)=proof_frames(folder,stream.get('handoff',[]),cut)
        assert current==pcm(sound,offset)
        report['exit_evidence']=stream['handoff']
        report['first_mae']=round(float(abs(first-out).mean()),5)
        assert report['first_mae']<=2
        stamped=True
    else:
        assert offset>0
        first=out
        last=full_frame(path,offset-1)
        prior=pcm(sound,offset-1)
    assert len(prior)==6400
    peak=float(np.max(abs(np.frombuffer(prior,'<i4').astype('f8')))/(2**31))
    assert peak<.004
    reference=gray('-sseof','-0.22','-threads','1','-i',film,'-vf','scale=1440:810:flags=area,format=gray')
    target=reference.reshape(-1,810,1440)[-1].astype('f4')
    def diff(frame):return round(float(abs(frame[135:945]-target).mean()),5)
    last_gap=diff(last)
    first_gap=diff(first)
    assert last_gap<=2,('Last OP frame is not the source tail',last_gap)
    report.update(prior_peak=round(peak,8),last_mae=last_gap,first_story_mae=first_gap)
    if first_gap<12:
        # An opening on black can reveal the reader a frame before the
        # background fade becomes measurable. Restrict this case to the
        # known first line and require both unencoded adjacent samples.
        assert stamped and report['first_line']['source']=='OT' and report['first_line']['scene']=='s01_01a.sob'
        assert report['first_line']['step']=='line-13' and report['film']=='caaec10bbfa7877aa8a0bbccd651f5ee1a1d916f7bf8d6bb1fa5df39169d0e76.mp4'
        assert report['first_mae']<1.0 and diff(out)<12
        windows_=[(1335,40,60,43),(96,768,140,40),(84,1030,1245,31)]
        changes=[]
        for x,y,w,h in windows_:
            area=np.s_[y:y+h,x:x+w]
            values=[round(float(abs(f[area]-last[area]).mean()),4) for f in (first,out)]
            assert min(values)>=12 and float(last[area].mean())<=2,('Missing reader at story cut',values)
            changes.append(values)
        visible=complete['fully_visible_frame']-cut
        assert 0<visible<=60
        ready_gap=diff(full_frame(path,offset+visible))
        assert ready_gap>=12
        report.update(criterion='direct-reader-and-fade',reader_regions=changes,fully_visible=visible,dialogue_mae=ready_gap)
    else:
        report['criterion']='direct-scene-change'
    report['speech']=windows(sound,offset,track['start']-cut,track['path'])
    return report

def confirm(folder,stream,job,spec,terminal,events,item,cut,end):
    with watch_stop(folder):
        args=trace(job,spec,terminal,events,item,cut,end)
        return measure(folder,stream,terminal,*args)
