"""Consolidate fixed observations. Keep historical component tests separate from the shipped PCK."""
from paths import *
from take_evidence import load,rows
from itertools import groupby
from statistics import median
from collections import Counter
from entry_compare import events,normalized,stats,report_batch
from record import release,OUT,prepare,Targets
from common_jobs import load_common

def witnesses():
    inputs={}
    def read(path):
        f=LAB/path
        assert f.resolve(True)==f and f.is_relative_to(LAB)
        inputs[path]=digest(f)
        return load(f)
    def checked(path):
        r=read('核验/'+path)
        assert r['ok'] and not r.get('errors') and not r.get('issues'),path
        return r
    def win(label,test,ship=False):
        path=f'windows/{label}/{test}/'
        q=checked(path+'result.json')
        m=read('核验/'+path+'monitor.json')
        assert q['all_ages'] and not m['errors'] and m['pck']==q['pin']
        if ship:assert m['pck']==pin and not m.get('base')
        return q
    def run(label):
        return checked('runs/'+label+'/result.json')
    distribution=release()
    pin=distribution[PCK]
    a=read('核验/audit/a03/report.json')
    assert a['pack']==pin and a['source_all_sha_verified'] and a['base']==PIN
    assert a['manifest']==digest(QA/'audit/a03/files.json')
    assert a['source_bytes']-a['release_bytes']==a['saved_bytes']
    q=read('核验/audit/qcmp01/qualification.json')
    assert q['pack']==pin and (q['stage_paths']['logical'],q['optional_paths']['logical'])==(199,76)
    assert run('pass93')['delta']==run('qnew19')['delta']==q['current']
    assert read('核验/assembly.json')['pack']==pin
    return inputs,read,checked,win,run,distribution,a,q

def technical(context):
    inputs,read,checked,win,run,identity,a,q=context
    pin=identity[PCK]
    s=run('s04')
    idx=run('idx02')['picture_index']
    assert idx['matches']==s['requests']==59719 and s['picture_scenes']==idx['total']==766
    assert s['execution']['steps']==152770 and s['execution']['documents']==3339
    approval=read('核验/paint-approval-donor.json')
    images=run(approval['validation'])
    assert images['image_proof']==approval['evidence'] and approval['release']==PIN
    img=images['images']
    assert img['after']['n']==img['before']['n']==a['assembly']['mappings']['art']==4866
    assert not img['mismatches'] and img['pixels']==6068260013
    assert img['patches']==a['groups']['patch']+a['groups']['band_patch']
    voices=read('核验/voices.json')
    rows=[r for r in voices.values() if 'sha'in r]
    v={'considered':len(voices),'selected':len(rows),'samples':sum(r['frames']for r in rows),
       'overshoots':sum(r['clip']for r in rows),'overshoot_clips':sum(bool(r['clip'])for r in rows),
       'gain_max_db':max(abs(r['gain'])for r in rows),'peak':max(r['peak']for r in rows),
       'min_snr_db':min(r['snr']for r in rows),'min_corr':min(r['corr']for r in rows),
       'saved':sum(r['original']-r['encoded']for r in rows)}
    assert all(r['decoded']==r['frames'] and r['rate']==22050 for r in rows)
    assert v['min_corr']>=.9995 and v['min_snr_db']>=30 and v['gain_max_db']<.1 and v['peak']<=1.015
    pcm=run('pcm06')['audio']
    assert not pcm['failed'] and pcm['encoded']==len(rows)==944 and pcm['count']==len(voices)==1386
    assert pcm['max_gap_samples']<.5
    wave=run('fold01')['converted']
    assert wave['matches']==len(set(wave['verified']))==wave['refused']==a['groups']['engine_pcm']==443
    assert run('pcm09')['wave']['streams']==516
    v.update(playback_words=wave['words'],max_duration_gap=pcm['max_gap_samples'])
    v['pcm_sources']=wave['matches']
    films=read('核验/windows/cinema01_full.json')
    assert not films['errors'] and len(films['complete'])==13 and all(v['complete']for v in films['complete'])
    rigs=run('wrig04')['poses']
    assert rigs['distinct']==rigs['assets']==184
    counts=run('actors03')['portraits']
    assert counts['keys']==24715
    menus=[]
    for label in ('panels04','panels07'):
        f=win(label,'manual',label=='panels07')
        menus.append([f['enter_us']/1000,median(f['pages'])/1000,len(f['pages'])])
    story=[]
    for label in ['front01','front02']:
        f=win(label,'bench')['visits']['ot']
        frame_keys=[[[v['slot'],v['key']] for v in z['layers']] for z in f['changes']]
        order=[row for row,_ in groupby(frame_keys)]
        assert f['count']==87 and f['loaded'] and f['hit'] and len(order)==19
        story.append({'chapter':f['chapter'],'count':f['count'],'order_sha256':sha(json.dumps(order).encode()),
          'enter_ms':(f['opened']['us']-f['entry'])/1000,'total_ms':(f['end']-f['entry'])/1000,
          'max_changed_frame_ms':max(x[2] for x in f['draws']if x[-1])/1000,
          'restore_ms':(f['restore_return']-f['restore_start'])/1000})
    assert story[0]['order_sha256']==story[1]['order_sha256']
    launches=[]
    for label in ('bootx','boote','bootwarmx','bootwarme'):
        row=win(label,'enter',label.endswith('e'))
        assert row['baseline']==label.endswith('x')
        assert row['cards'][0]['audio_keys']['bgm'] and row['cards'][0]['audio_keys']['voice']
        launches.append([label, *[row[k]/1000 for k in ('drawn','first_media','first')]])
    tests=[win(x,'entries',x=='rung06') for x in ('rung01','rung06')]
    for i,j in zip(*(r['entries'] for r in tests),strict=True):
        assert normalized(i)==normalized(j) and all(events(i,k)==events(j,k)for k in ('procedures','completions'))
    counters=[sum(s)for s in zip(*tests[1]['arrivals'].values())]
    assert counters[0]==counters[1]+counters[-1]
    arrivals={'count':len(tests[1]['entries']),'request':[stats(r['entries'])['request']for r in tests],
              'faster':sum(i['us']>j['us'] for i,j in zip(*(r['entries'] for r in tests))),
              'jobs':counters[0],'picked':counters[1],'dropped':counters[-1],
              'cancel_cases':len(win('rung07','entries',True)['entries'])}
    trials=run('carry03')['arrivals']
    assert trials['trials']==80
    checks=win('parts04','devices')
    assert len(checks['notices'])==17
    return dict(images=img,voices=v,manuscript=s['execution'],picture_index=idx,cinema={'count':len(films['complete']),
        'frames':sum(row['frames']for row in films['complete'])},rigs=rigs,portraits=counts,storage_ui=menus,
        foreground=story,launches=launches,arrivals=arrivals,cancel_stress=trials,devices=len(checks['checks']))

def captures(context):
    inputs,read,checked,win,run,identity,a,q=context
    catalog=load(ATTACK/'capture-20261213/routes/catalog.json')['nodes']
    def original_lines(scene):
        node=catalog['OT:'+scene]
        program=SRC/node['program']
        assert node['age']=='normal' and digest(program)==node['sha256']
        return [(scene,s['id'])for s in load(program)['steps']if s['kind']=='line']
    def batch(label):
        home='并发录制/'+label+'/'
        report=read(home+'batch.json')
        plan=read(home+'plan.json')
        assert plan['package']==identity and report['ok'] and set(plan['jobs'])==set(report['jobs'])
        seen=set()
        out={}
        for key,item in report['jobs'].items():
            if 'reused' in item:continue
            path=home+item['folder']+'/'
            r=read(path+'receipt.json')
            assert r['package']==identity and r['closed'] and r['status']=='recorded_review_pending'
            assert r['terminal']['all_ages'] and r['terminal']['code']==0 and r['desktop'] not in seen
            seen.add(r['desktop'])
            media=read(path+'master.json')
            assert media==r['media'] and r['capture_sha256']==item['master']==media['sha256']
            assert (LAB/path/'master.mkv').stat().st_size==media['bytes']
            assert media['video']['width']==1440 and media['video']['height']==1080
            assert media['video']['r_frame_rate']=='60/1' and int(media['audio']['sample_rate'])==48000
            assert media['audio']['channels']==2 and media['audio']['codec_name']=='pcm_s32le'
            assert media['pcm']['samples']==media['frames']*800 and media['frames']==item['frames']
            assert media['frames']==r['terminal']['end']-r['terminal']['start']
            assert not (LAB/path/'failure.json').exists()
            timeline=LAB/path/'timeline.jsonl'
            assert digest(timeline)==r['timeline_sha256']
            dialogue=[el for el in rows(timeline) if el['event']=='line_complete']
            seq=[(el['reference']['scene'],el['reference']['step']) for el in dialogue if el['kept']]
            assert len(seq)==r['lines']
            if key=='common-002':
                assert seq==original_lines('s01_01a.sob') and len(seq)==52
                note,=r['observed_film_handoffs']
                assert note['first_line']['step']=='line-13' and note['fully_visible']==31
            if key=='common-003' or label=='slot02':
                assert not dialogue[0]['kept'] and dialogue[0]['reference']['step']=='line-115'
                assert seq==original_lines('s01_02a.sob')[:1 if label=='slot02' else 364]
            out[key]={'sha':item['master'],'frames':media['frames'],'lines':len(seq),'kind':r['quality'],
                      'bytes':media['bytes'],'checkpoint':item['checkpoint'],'first':seq[:1],'last':seq[-1:],
                      'seconds':item['capture'],'time':item['total']}
            if r.get('observed_film_handoffs'):out[key]['handoff']=r['observed_film_handoffs']
            if r.get('film_cadence'):out[key]['film']=r['film_cadence']
            if label in ('finaleight','proofpose','slot02'):
                assert media['native_pcm_exact'] and media['native_rgb_exact']
            if label=='finalchain':
                rec=read(path+'chapters/chapters.json')
                assert rec['master']==item['master']
                align=read('核验/'+('finalop' if key=='opening' else 'final02')+'.alignment.json')
                assert align['master']==item['master']
                assert [x['relative_frames'] for x in rec['segments']]==[x['span']for x in align['segments']]
                for entry in align['segments']:
                    assert entry['audio']['max_gap']<=3 and entry['audio']['median_correlation']>.99
                    assert entry['video']['best_frame_lag']==0
                out[key]['alignment']=align['segments']
        return {'span':report['total_s'],'overlap':report['overlapping_video'],'jobs':out,
                'reused':list(plan['reused']),'frames':sum(y['frames']for y in out.values())}
    all_jobs=load_common()
    plan=prepare(Targets(list(all_jobs),identity).planned(),identity)
    assert len(plan)==len(all_jobs)==644
    panel=read('核验/panel/shortcut03/launch.json')
    assert panel['shortcut']==digest(LAB/'并发录制.cmd') and panel['visible'] and panel['closed']
    checked('panel/panel13/result.json')
    checked('panel/panel14/result.json')
    out={k:batch(k)for k in ('finalchain','finaleight','proofpose','slot02','finalnext')}
    assert out['finalchain']['overlap']==2 and out['finalchain']['frames']==49249
    assert out['finaleight']['overlap']==8 and len(out['finaleight']['jobs'])==8
    assert out['proofpose']['overlap']==4 and len(out['proofpose']['jobs'])==4
    assert out['slot02']['frames']>0 and out['finalnext']['reused']==['common-002']
    assert out['finalnext']['jobs']['common-003']['lines']==364
    again=read('核验/repeat/finaleight.json')
    assert again['package']==identity and again['pass'] and len(again['tests'])==8
    assert sorted(Counter(x['chapter'] for x in again['tests']).values())==[4,4]
    equal=read('核验/repeat/posefinal.json')
    assert equal['passed'] and equal['after']=='proofpose' and len(equal['tests'])==4
    assert read('核验/follow02-check.json')['negative']==6
    out['plan']=dict(Counter(v['entry']['kind']for v in plan.values()))
    return out

def end_to_end(context):
    inputs,read,checked,win,run,identity,a,q=context
    pin=identity[PCK]
    direct=checked('windows/bootfinal/result.json')
    assert direct['package']==identity and direct['visible'] and not direct['issues']
    restore=checked('entries/settled04.json')
    assert restore['catalog']==689 and restore['allowed']==651 and restore['differences']=={}
    for tag,rows_ in [('base',restore['base']),('new',restore['new'])]:
        for key,meta in rows_.items():
            assert meta['pck']==(PIN if tag=='base' else pin)
            file=QA/'windows'/key/'entries/result.json'
            assert digest(file)==meta['sha256']
    assert restore['callbacks_matched']=={'procedures':1082,'completions':431}
    _,old,before=report_batch('waitref',True)
    _,new,after=report_batch('gq',False)
    assert before==restore['base'] and after==restore['new'] and list(old)==list(new)
    measurements={}
    for prop in ('us','after'):
        deltas={k:new[k][prop]-v[prop] for k,v in old.items()}
        measurements[prop]={'faster':sum(v<0 for v in deltas.values()),
            'slower_us':{k:v for k,v in deltas.items()if v>0},'same':sum(v==0 for v in deltas.values())}
    measurements['peak_rss']=[[m['peak']for m in r.values()]for r in (before,after)]
    assert read('核验/audit/a04/report.json')['manifest']==a['manifest']
    view=[win('refalbum02','all'),win('full05','all',True)]
    for v in view:
        assert not v['unchanged'] and len(v['observed'])==v['ages']==940 and v['groups']==688
    assert [r[:2]+r[4:]for r in view[0]['observed']]==[r[:2]+r[4:]for r in view[1]['observed']]
    gallery={}
    for live,n in ((False,734),(True,206)):
        group=[]
        for taken in view:
            readings=[row for row in taken['observed']if row[1]==live]
            assert len(readings)==n
            def metrics(ix):
                ordered=sorted(r[ix] for r in readings)
                return {'p50':median(ordered)/1000,'p95':ordered[int(.95*(n-1))]/1000}
            group.append({'count':n,'bind_ms':metrics(2),'draw_ms':metrics(3)})
        gallery['animated' if live else 'still']=group
    comparisons={}
    for label,test in [('play29','full'),('play30','journey'),('play31','restores'),('trans13','ot'),('lids06','lids')]:
        v=win(label,test,True)
        assert all(v['checks'].values()) and v['checks']
        comparisons[test]=len(v['checks'])
        if test=='ot':
            assert v['pages']['pixels'] and not v['pages']['failed']
            comparisons['pixels']=v['pages']['pixels']
        for name,stamp in v.get('frozen',{}).items():
            path=f'windows/{label}/{test}/{name}.json'
            assert digest(QA/path)==stamp
            bound=checked(path)
            comparisons[test+'/'+name]=len(bound['checks'])
    actors=read('核验/windows/play29/full/actors-qa.json')
    assert actors['all_ages'] and actors['test']['ok'] and not actors['test']['errors']
    check=actors['test']['turns']
    assert not check['strict']['mismatches'] and check['strict']['sites']==check['strict']['returned']==850
    assert check['strict']['wrong_sizes']==3400
    comparisons['actor_sites']=check['strict']['sites']
    comparisons['actor_sizes']=len(check['sizes']['observed'])
    for label,base in [('dock04',True),('dock05',False)]:
        results=[win(label+'out','transfer',not base),win(label+'in','transfer',base)]
        assert [v['baseline'] for v in results]==[base,not base]
        for old,new in zip(results[0]['cards'][:2],results[1]['cards'][:2],strict=True):
            for k in ('position','kind','body','cursor','background','layers','order','audio_keys','bridge_mode'):
                assert old[k]==new[k],(label,k)
        comparisons[label]=[x['position']for x in results[1]['cards'][:2]]
    return dict(boot=direct,report=restore,gallery=gallery,observed=comparisons,measurements=measurements)

def finish(context,tests,filename):
    inputs,read,checked,win,run,identity,a,q=context
    shot=captures(context)
    system=end_to_end(context)
    panel=checked('panel/panel15/result.json')
    assert panel['mode']=='capture'
    tag=Path(panel['batch']).name
    demo=read('并发录制/'+tag+'/batch.json')
    assert demo['ok'] and demo['overlapping_video']==2 and len(demo['jobs'])==2
    assert read('并发录制/'+tag+'/plan.json')['package']==identity
    for slot,suffix in enumerate(('A','B'),1):
        entry=demo['jobs']['smoke-'+suffix]
        assert entry['folder']==f'{slot:03d}' and entry['lines']==3
        directory=f"并发录制/{tag}/{entry['folder']}/"
        clip=read(directory+'master.json')
        assert clip['native_pcm_exact'] and clip['native_rgb_exact'] and entry['master']==clip['sha256']
        view=directory+'view.mp4'
        assert (LAB/view).resolve(True)==LAB/view and (LAB/view).stat().st_size>0
        inputs[view]=digest(LAB/view)
    inputs['核验/panel/panel15/finished.png']=digest(QA/'panel/panel15/finished.png')
    earlier=read('核验/试录日志/归档完成.json')
    assert earlier['folders']==31
    caches=read('核验/audit/shader-tests/done.json')
    cache_rows=read('核验/audit/shader-tests/past-programs.json')
    assert inputs['核验/audit/shader-tests/past-programs.json']==caches['manifest']
    assert len(cache_rows)==caches['count'] and caches['bytes']==sum(v[2]for v in cache_rows)
    extra=read('核验/试录日志/四路回收完成.json')
    assert extra['retained']=='proofpose'
    extra_samples=read('核验/试录日志/四路重复测试流.json')
    assert len(extra_samples)==4 and extra['bytes']==sum(x['bytes'] for x in extra_samples.values())
    for name,row in extra_samples.items():
        view=read('并发录制/proofpose/'+name+'/master.json')
        assert view['sha256']==row['current'] and view['pcm']['sha256']==row['pcm']
    assert filename.isalnum()
    path=QA/'audit'/filename/'evidence.json'
    save_json(path,dict(package=identity,audit=a,resources=q,runtime=system,recording=shot,technical=tests,
                   demo=tag,removed_tests=earlier,repeated_samples=extra,retired_cache=caches,inputs=inputs))
    print('Verified',len(inputs),path,digest(path))

if __name__=='__main__':
    frame=witnesses()
    tests=technical(frame)
    if len(sys.argv)==2:
        if sys.argv[1]=='captures':
            print({k:v.get('frames')for k,v in captures(frame).items()})
        else:finish(frame,tests,sys.argv[1])
    else:print(len(frame[0]),{k:tests[k] for k in ('launches','storage_ui','foreground','arrivals')})
