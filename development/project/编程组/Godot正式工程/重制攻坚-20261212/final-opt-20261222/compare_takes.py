"""Independent before / after comparison of fixed-step J1 headless captures."""
from repeatability import *

def info(folder):
    master=load(folder/'master.json')
    assert master['native_rgb_exact'] and master['native_pcm_exact']
    receipt=load(folder/'receipt.json')
    assert receipt['timeline_sha256']==digest(folder/'timeline.jsonl')
    assert digest(folder/'master.mkv')==master['sha256']
    events=rows(folder/'timeline.jsonl')
    sync=[r for r in events if r['event']=='mixer_boundary']
    assert len(sync)==1 and sync[0]['phase']==0 and sync[0]['waited'] in range(17)
    start=master['first_index']
    # Include the precise line and scene alongside all observed voice edges.
    timeline=[[r['event'],r['frame']-start,
              [r.get('reference',{}).get(key,r.get(key))for key in ('source','scene','step')],
              r.get('voice_path'),r.get('channel'),r.get('path'),r.get('kept')]for r in events
        if r['event']in ('audio_start','audio_end','dialogue','dialogue_fully_visible',
        'line_complete','voice_playing','chapter_card','movie_start','movie_end')]
    return dict(title=receipt['package'],job=load(folder/'job.json'),count=master['frames'],
                rgb=master['rgb24_sha256'],pcm=master['pcm'],events=timeline)

def compare(before,after,label,strict=True):
    assert all(re.fullmatch(r'[a-z0-9_-]+',tag)for tag in (before,after,label))
    origin=LAB/'并发录制'/before
    change=LAB/'并发录制'/after
    tests=[]
    takes=lambda root: sorted(p.name for p in root.glob('[0-9][0-9][0-9]'))
    assert takes(origin)==takes(change)
    for name in takes(origin):
        a,b=origin/name,change/name
        old,new=info(a),info(b)
        assert old['job']==new['job']
        checks={k:old[k]==new[k]for k in ('count','rgb','pcm','events')}
        entry={'name':name,'checks':checks,'before':old,'after':new}
        if not checks['pcm']:entry['lags']=correlate(pcm(a),pcm(b))
        print(name,old['job']['job_id'],old['count'],new['count'],checks,flush=True)
        tests.append(entry)
    assert len(tests)>0
    clean=all(all(v['checks'].values())for v in tests)
    save_json(QA/'repeat'/(label+'.json'),dict(before=before,after=after,tests=tests,passed=clean))
    if strict:assert clean
if __name__=='__main__':compare(*sys.argv[1:])
