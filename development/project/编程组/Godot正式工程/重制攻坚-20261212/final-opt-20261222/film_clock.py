"""Compare each recorded texture submission to its source MP4 presentation tick."""
from paths import *
from cut import PROBE,run,watch_stop
import base64,struct,re

def source(path):
    assert path.is_file() and path.resolve(True)==path and path.is_relative_to(GAME/'formal_data/media')
    assert re.fullmatch('[0-9a-f]{64}[.]mp4',path.name) and path.parent.name==path.stem[:2] and digest(path)==path.stem
    obj=json.loads(run([PROBE,'-v','error','-select_streams','v:0','-show_entries',
            'stream=nb_frames,time_base,start_pts,duration,width,height:packet=pts','-of','json',path]))
    desc,=obj['streams']
    pts=sorted(int(e['pts']) for e in obj['packets'])
    assert desc['width']==1920 and desc['height']==1080 and int(desc['start_pts'])==pts[0]==0
    assert int(desc['nb_frames'])==len(pts) and len(pts)>0
    num,den=(int(x) for x in desc['time_base'].split('/'))
    assert 0<num<=den
    expected=[(x*num*60+den-1)//den for x in pts]
    assert all(a<b for a,b in zip(expected,expected[1:]))
    assert all(0<=tick*den-x*num*60<den for x,tick in zip(pts,expected))
    return expected,float(desc['duration'])

def compare(path,reported,count,elapsed=None):
    ticks,duration=source(path)
    encoded=base64.b64decode(reported['ticks'],validate=True)
    assert len(encoded)==4*count and isinstance(reported['first'],int) and reported['first']>=0
    observed=[r[0] for r in struct.iter_unpack('<i',encoded)]
    if elapsed is not None:
        ticks=[t for t in ticks if t<=elapsed]
    if observed!=ticks:
        first=next((k for k,(a,b) in enumerate(zip(observed,ticks)) if a!=b),min(len(observed),len(ticks)))
        raise AssertionError(('Movie frame cadence',path.stem[:8],count,len(ticks),first,observed[first:first+5],ticks[first:first+5]))
    return {'source':path.stem,'seconds':duration,'first':reported['first'],'frames':count,'ticks_sha256':sha(encoded),'last':ticks[-1]}

def verify(folder,job,terminal,events):
    films=terminal['movies']
    reports=[]
    for item in films:
        name=item['id']
        path=GAME/'formal_data/media'/name[:2]/name
        assert item.get('kind')=='movie' and Path(item['resource'])==path
        start,stop=item['start_frame'],item['end_frame_exclusive']
        begin,=[e for e in events if e['event']=='movie_begin' and e.get('movie_id')==name and e['frame']==start]
        assert begin['resource']==item['resource'] and begin['stream_seconds']==item['stream_seconds']
        ret,=[e for e in events if e['event']=='movie_return' and start<=e['frame']<=stop]
        assert ret['status']=='ended' and ret['frame'] in (stop-1,stop)
        with watch_stop(folder):proof=compare(path,ret['submitted'],ret['frames_submitted'])
        assert abs(proof['first']-begin['process_frame'])<=1
        if 'first_draw' in begin or 'draw' in ret['submitted']:
            first=begin['first_draw']
            assert ret['submitted']['draw']==first and first in (start-1,start)
            assert first+proof['last']<ret['frame']
            assert abs((ret['frame']-first)/60-proof['seconds'])<=1/60
            proof.update(first_draw=first,first_observed=start)
        assert abs(proof['seconds']-item['stream_seconds'])<=1/60
        assert abs(proof['seconds']-item['last_position'])<=2/60
        assert abs((ret['frame']-start)/60-proof['seconds'])<=2/60
        assert proof['first']+proof['last']<ret['process_frame']
        reports.append(proof)
    if job.get('required_movie'):assert any(m['id']==job['required_movie'] for m in films)
    return reports

def check(label):
    folder=QA/'windows'/label
    data=json.loads((folder/'result.json').read_bytes())
    plan=json.loads((folder/'test.json').read_bytes())
    assert len(data)==len(plan['cases'])
    proof=[]
    for sample,spec in zip(data,plan['cases']):
        path=Path(sample['path'])
        assert sample['path']==spec['path']
        receipt=sample['receipt']
        end=receipt['state']=='ended'
        assert receipt['did_start'] and receipt['released'] and receipt['ok']
        if not end:assert receipt['state']=='cancelled' and receipt['texture_submissions']==sample['count']
        result=compare(path,receipt['capture_film'],receipt['texture_submissions'],None if end else round(sample['position']*60))
        if end:assert result['frames']==spec['n']
        result['complete']=end
        proof.append(result)
    save_json(folder/'cadence.json',{'pack':plan['pck'],'films':proof})
    print(label,len(data),sum(a['frames'] for a in proof),'complete',sum(a['complete'] for a in proof),flush=True)
if __name__=='__main__':check(sys.argv[1])
