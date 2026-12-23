"""Replay the natural-speed acquisition. No rendering, interpolation or image output."""
from pathlib import Path
import csv, sys, re, json, hashlib, io, collections, statistics
import numpy as np
from PIL import Image
Q=Path(__file__).resolve().parent
ROOT=next(p for p in Q.parents if (p/'Galgame.md').is_file())
T=Path('E:/Wingless-Eyelids-20261222b/qa')
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def record(path,blob):
    if path.exists():assert path.read_bytes()==blob,path
    else:
        with path.open('xb') as f:f.write(blob)
def smooth(a,b,t):
    x=max(0.,min(1.,(t-a)/(b-a)))
    return x*x*(3-2*x)
def tiles(folder,eye,count):
    x,y,w,h=eye['box']
    assert 0<=x<x+w<=1920 and 0<=y<y+h<=1080
    frames=[]
    for sheet in eye['tiles']:
        assert re.fullmatch('[A-Za-z0-9_-]+[.]png',sheet['name'])
        with Image.open(folder/sheet['name']) as im:
            cols=sheet['columns']
            n=sheet['count']
            assert cols==5 and 0<n<=25 and sheet['first']==len(frames)
            assert im.size==(cols*w,((n+cols-1)//cols)*h)
            image=np.asarray(im)[:,:,:3].astype(np.int16)
            for ix in range(n):
                i,j=ix//cols,ix%cols
                region=image[i*h:(i+1)*h,j*w:(j+1)*w]
                frames.append((sheet['name'],i+1,j+1,region))
    assert count==len(frames)
    return frames
def check(label):
    assert re.fullmatch(r'[a-z][a-z0-9_-]{0,37}',label)
    path=T/label
    out=path/'lids'
    case=read(T/'spec'/(label+'.json'))
    run=read(path/'run.json'); receipt=read(path/'complete.json')
    assert run['kind']=='natural-story' and sha(path/'run.json')==receipt['run'] and receipt['exit']==0
    assert run['label']==label and run['witness']==sha(T/'spec'/(label+'.json')) and sha(path/'probe.gd')==run['probe']
    for k,v in receipt['receipt'].items():assert sha(out/k)==v
    seat=read(out/'seat.json')
    t=seat['terminal']
    assert not seat['faults'] and t['desktop_mode']=='private' and t['returncode']==0 and t['cleanup_ok'] and not t['timed_out']
    z=read(out/'result.json')
    assert z['ok'] and all(z['checks'].values()) and z['all_ages'] and z['profile']=='cleared' and not z['errors']
    assert z['pin']==run['pack']==case['pck'] and z['index']['count']==z['index']['display']==278
    assert set(z['samples'])==set(case['tags'].values())
    table=io.StringIO(newline='')
    lines=csv.writer(table,delimiter='\t',lineterminator='\n')
    lines.writerow('tag title blink eye actor eye_owner frame draw process ticks_us gap_ms clock_s applied_s closure eye_closure read_us image row column max_channel_diff_mean p99 count_ge32'.split())
    stats=[]; skipped=[];total=0
    for tag,s in z['samples'].items():
        key=s['uid']
        assert case['story'][key]['picture']==s['id'] and case['story'][key]['entry']['id']==s['name']
        assert case['story'][key]['entry']['sha']==s['source'] and case['tags'][key]==tag and s['mode']=='motion'
        assert s['fields'][:9]==['ticks_us','draw','process','time','applied_s','closure','shoulder','read_us','all_closures']
        assert len(s['owners'])==len(case['eyes'][key]) and set(s['owners'])=={b['actor'] for b in s['blinks']}
        assert all(n==2 for n in collections.Counter(b['actor'] for b in s['blinks']).values())
        for fail in s['skipped']:
            skipped.append([tag,fail['actor'],fail['cycle'],len(fail['frames']),max(i[5] for i in fail['frames'])])
        for seq,b in enumerate(s['blinks'],1):
            frames=b['frames']; n=len(frames); total+=n
            gaps=[(cur[0]-prev[0])/1000 for prev,cur in zip(frames,frames[1:])]
            assert min(gaps)>0 and all(a[1]+1==c[1] and a[2]+1==c[2] and a[3]<c[3] and a[4]<=c[4] for a,c in zip(frames,frames[1:]))
            assert frames[0][5]==frames[-1][5]==0 and max(f[5] for f in frames)>=.999
            for f in frames:
                if len(f)>9:assert s['fields'][9]=='body_applied_s' and f[3]==f[4] and f[9]<=f[4]
                age=f[4]-b['at']
                assert abs(f[5]-smooth(0,.126,age)*(1.-smooth(.182,.420,age)))<.0001 and f[5]==f[8][b['actor']]
            stats.append(dict(tag=tag,source=s['source'],title=z['titles'][s['id']],shader=s['shader'],blink=seq,actor=b['actor'],cycle=b['cycle'],
                              frames=n,span_ms=round(sum(gaps),3),gap_max_ms=max(gaps),median_read_us=statistics.median(f[7] for f in frames),
                              first_s=frames[0][3],last_s=frames[-1][3],peak=max(f[5] for f in frames)))
            for i,eye in enumerate(b['eyes']):
                own=s['owners'][i]
                cells=tiles(out,eye,n)
                if own==b['actor']:assert not np.array_equal(cells[0][-1],cells[max(range(n),key=lambda j:frames[j][5])][-1])
                for j,((image,row,col,pixels),f) in enumerate(zip(cells,frames)):
                    dt='' if not j else gaps[j-1]
                    m=p=q=''
                    if j:
                        diff=np.abs(pixels-cells[j-1][-1]).max(axis=2)
                        m=round(float(diff.mean()),4); p=round(float(np.percentile(diff,99)),2); q=int((diff>=32).sum())
                    lines.writerow([tag,z['titles'][s['id']],seq,i+1,b['actor'],own,j,f[1],f[2],f[0],dt,f[3],f[4],f[5],f[8][own],f[7],image,row,col,m,p,q])
    record(path/'timeline.tsv',table.getvalue().encode('utf-8-sig'))
    summary=dict(case=label,pck=case['pck'],complete=sha(path/'complete.json'),timeline=sha(path/'timeline.tsv'),frames=total,
        sequences=len(stats),skipped=skipped,maximum_draw_gap_ms=max(r['gap_max_ms'] for r in stats),segments=stats)
    record(path/'timeline.json',(json.dumps(summary,ensure_ascii=False,indent=1)+'\n').encode())
    print(label,'segments',len(stats),'frames',total,'skipped',skipped,'timeline',sha(path/'timeline.json'))
if __name__=='__main__':
    if not (__debug__ and sys.dont_write_bytecode and sys.flags.isolated):raise SystemExit('use python -B -I -X utf8')
    for label in sys.argv[1:]:check(label)

