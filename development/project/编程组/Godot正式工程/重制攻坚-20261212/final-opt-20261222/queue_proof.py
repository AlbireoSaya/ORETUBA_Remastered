"""Check final deliverables from scheduling modes by content, not container IDs."""
from repeatability import *

def compare(label,pipelined,serial,strict=True):
    assert all(re.fullmatch('[a-z0-9_-]+',k) for k in (label,pipelined,serial))
    data=[]
    owner=None
    for name in (pipelined,serial):
        base=LAB/'并发录制'/name
        v=load(base/'batch.json')
        assert v['ok'] and v['lanes']==v['overlapping_video']==v['peak_render_admission']
        info={k:v[k] for k in ('lanes','total_s','peak_tasks','peak_render_admission','post_slots','concurrent_post_at_admission')}
        info.update(name=name,jobs={})
        for k,j in sorted(v['jobs'].items()):
            f=base/j['folder']
            job=load(f/'job.json')
            r=load(f/'receipt.json')
            if owner is None:owner=r['package']
            m=load(f/'master.json')
            assert r['package']==owner and r['timeline_sha256']==digest(f/'timeline.jsonl')
            assert m['native_pcm_exact'] and m['native_rgb_exact'] and m['sha256']==digest(f/'master.mkv')==j['master']
            assert (f/'view.mp4').stat().st_size>0 and j['status']=='recorded'
            t=rows(f/'timeline.jsonl')
            sync=[x for x in t if x['event']=='mixer_boundary']
            assert len(sync)==1 and sync[0]['phase']==0
            events=[[x['event'],x['frame']-m['first_index']]for x in t if x['event']in
                ('dialogue','audio_start','voice_playing','dialogue_fully_visible','line_complete','chapter_card','audio_end')]
            info['jobs'][k]={'job':job,'frames':m['frames'],'rgb':m['rgb24_sha256'],'pcm':m['pcm'],'events':events}
        print(name,round(v['total_s'],2),v['peak_tasks'],v['concurrent_post_at_admission'])
        data.append(info)
    a,b=data
    # Even without extra slots the second lane can start another task once its
    # own export finishes. Distinguish that from admitting more than N jobs.
    assert a['lanes']==b['lanes'] and a['concurrent_post_at_admission']>0
    assert a['lanes']<a['peak_tasks']<=a['lanes']+a['post_slots']
    assert b['peak_tasks']<=b['lanes'] and b['post_slots']==0
    assert a['jobs'] and set(a['jobs'])==set(b['jobs'])
    diff={k:[n for n,v in d.items() if b['jobs'][k][n]!=v] for k,d in a['jobs'].items() if d!=b['jobs'][k]}
    print('mismatches',diff,'saved',round(100*(1-a['total_s']/b['total_s']),1),'%')
    save_json(QA/'repeat'/(label+'.json'),dict(package=owner,takes=data,differences=diff))
    if strict:assert not diff

if __name__=='__main__':compare(*sys.argv[1:])
