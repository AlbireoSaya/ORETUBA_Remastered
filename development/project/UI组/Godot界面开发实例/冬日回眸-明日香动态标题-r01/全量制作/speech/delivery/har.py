"""Validate full HAR0151, MIT1012 and DAB1001 lines in the gallery viewport."""
from measure import *
import math

def gather(label):
    d=U/label
    q=read(d/'probe.json')
    assert q['window']==[1080,810] and not q['errors']
    info=q['details']['tracks']['har']
    assert info['pixels']==sha(d/'har.rgb') and info['log']==sha(d/'har.jsonl')
    tracks=read(SRC/'motion/voices/index.json')
    names=['portrait:har01i','portrait:har02i','portrait:mit01b','portrait:dai01b']
    plan=None
    if (d/'all-lines.json').exists():
        assert sha(d/'all-lines.json')=='f9c3dd9dd77fee2b9f7c37c2a9abaf5ac5ac2217d4e38acbb6d91d265ee44f3b'
        plan=read(d/'all-lines.json')
        names=plan['ids']
        assert len(names)==len(set(names))==35 and set(names)==set(info['items'])
        assert {i['actor'] for i in plan['details'].values()}==set(tracks)
        assert plan['frames']==sum(v['frames']for v in info['items'].values())
    checks={}
    rows=iter(lines(d/'har.jsonl'))
    with (d/'har.rgb').open('rb') as f:
        for k in names:
            rec=tracks[plan['details'][k]['actor'] if plan else k[9:12]]
            if plan:
                ref=plan['details'][k]
                assert ref['source']==rec['audio'] and ref['voice']==rec['voice_id']
                assert ref['audio_hash']==sha(SRC/rec['audio'][6:]) and ref['curve_hash']==sha(SRC/rec['curve'][6:])
                assert ref['start']==sum(s['frames'] for s in checks.values())
            curve=read(SRC/rec['curve'][6:])
            n=math.ceil(rec['duration']*60)+12
            assert info['items'][k]['frames']==n
            still=[]
            changing=[]
            gaps=[]
            samples=[]
            prev=None
            fail=[]
            for frame in range(n):
                row=next(rows)
                assert row['id']==k and row['frame']==frame and abs(row['t']-frame/60)<1e-6
                assert row['valid'] and row['recording']==rec['voice_id']
                e=np.interp(frame/60*rec['hz'],np.arange(len(curve)),curve) if frame<rec['duration']*60 else 0
                assert abs(e-row['mouth'])<1.1e-5
                assert abs(e-row['expected'])<1.1e-5
                def ease(t):
                    m=min(1.0,max(0.0,t))
                    return m*m*(3-2*m)
                # The presentation deliberately retains the original art outside speech.
                active=frame/60<rec['duration']-1e-8
                if abs(frame/60-rec['duration'])>1e-8:assert row['active']==active
                level=max(e,ease(frame/60/.115)*ease((rec['duration']-frame/60)/.14)) if row['active'] else 0.0
                assert abs(row['speech']-level)<1.1e-5,(k,frame,row['speech'],level)
                live=row['live']
                x,y,w,h=live['roi']
                assert w==160 and h==104 and x>=285 and x+w<=1059 and y>=87 and y+h<=667
                assert f.tell()==live['offset'] and live['bytes']==3*w*h
                buf=f.read(live['bytes'])
                assert len(buf)==live['bytes']
                roi=np.frombuffer(buf,dtype=np.uint8).reshape(h,w,3)
                mouth=roi[36:68,48:112,:].astype(int)
                change=int(np.any(abs(mouth-prev)>20,axis=2).sum()) if prev is not None else 0
                prev=mouth
                if e>.7:changing.append(frame)
                if e<.000001:still.append(frame)
                if row['active'] and e<.000001:gaps.append(frame)
                if not row['active'] and (row['playing'] or row['speech']>.0001 or e>.0001):fail.append(frame)
                samples.append([frame,x+80,y+52,round(float(e),6),round(row['speech'],6),change,hashlib.sha256(buf).hexdigest()])
            assert changing and gaps and not fail and len(still)>=10
            checks[k]=dict(frames=n,above70=changing,quiet=len(still),rests=gaps,shots=samples)
        assert next(rows,None) is None and f.tell()==(d/'har.rgb').stat().st_size
    return checks
if __name__=='__main__':
    for name in sys.argv[1:]:
        result=gather(name)
        persist(name+'-har',result)
        if (U/name/'all-lines.json').exists():
            old=read(U/'reports/small02-har.json')
            changes={}
            for k,a in old.items():
                b=result[k]
                assert a['frames']==b['frames']
                c=[]
                for x,y in zip(a['shots'],b['shots'],strict=True):
                    assert x[0:5]==y[0:5],(k,x,y)
                    if x[-1]!=y[-1]:c.append(x[0])
                changes[k]=c
            assert sum(v['frames'] for v in old.values())==1408
            persist(name+'-prior-lines',dict(baseline='small02',samples=1408,changes=changes))

