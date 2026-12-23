"""Revisit only the signed samples around timing outliers and precision boundaries."""
from packed_clock import *
import hashlib
from collections import defaultdict
ROOT='73da3269900c11dd184d5abcadfa5c85a47d4ac66f6d5c10e7adcd5d004c9073'

def inspect_samples():
    dest=RUN_DIR(FULL)
    assert sha(dest/'package.json')==ROOT
    root=load(dest/'package.json');folder=dest/'lines'
    for k,name in [('timing','timing02'),('summary','summary'),('clock','clock')]:
        assert root[k]==sha(folder/(name+'.json'))
    signs=load(folder/'timing02.json')['checks'];meta=load(folder/'summary.json')
    assert meta['detail']==sha(folder/'frames.jsonl')
    samples=defaultdict(dict)
    for s in map(json.loads,(folder/'frames.jsonl').open('rb')):
        samples[s['id']][s['frame']]=s
    targets=defaultdict(set)
    for uid,items in signs.items():
        for z in items['wrong_or_equal']:
            targets[uid].update(range(z['frame']-2,z['frame']+3))
        for f in meta['metrics'][uid]['strong_below11']:
            targets[uid].update(range(f-2,f+3))
    for boundary in root['boundaries']:
        uid=boundary['id']
        targets[uid].update(range(boundary['frame']-2,len(samples[uid])))
    doc,ledger=V.read(RUN_DIR(LABEL))
    assert root['base']==sha(RUN_DIR(LABEL)/'package.json')
    profiles=F.cache_profiles(meta['geometry'])
    base=RELEASE/LABEL;live=RELEASE/FULL
    assert sha(base/'mouth.jsonl')==doc['inputs']['visibility']['index']
    result={}
    plan=C.planned(RUN)['details']
    with (base/'mouth.rgb').open('rb') as src,(live/'har.rgb').open('rb') as dyn:
        for row in map(json.loads,(base/'mouth.jsonl').open('rb')):
            uid=row['id']
            if uid not in targets:continue
            states={};w,h=row['roi'][2:]
            for k in C.TAGS:
                state=row['states'][k]
                src.seek(state['offset']);data=src.read(state['bytes'])
                assert hashlib.sha256(data).hexdigest()==ledger[uid]['rgb_sha'][k]
                states[k]=np.frombuffer(data,np.uint8).reshape(h,w,3).astype(np.int16)
            feature=C.signature(row,profiles[uid],states)
            x,y,refs,inner,noise,bounds=feature
            assert bounds==meta['metrics'][uid]['bounds']
            tracks=[];t=plan[uid]['start']
            for n in sorted(targets[uid]):
                s=samples[uid][n]
                def read_frame(j):
                    dyn.seek((t+j)*49920);buf=dyn.read(49920)
                    assert hashlib.sha256(buf).hexdigest()==samples[uid][j]['sha256']
                    return np.frombuffer(buf,np.uint8).reshape(104,160,3).astype(np.int16)
                raw=read_frame(n);prev=read_frame(n-1)
                patch=raw[y,x,:];delta=np.abs(patch-prev[y,x,:]).max(axis=1)
                d,warm,visual=C.measure(raw[None,:,:,:],feature)[0],s['warm'],s['visual']
                assert [number(j) for j in d[0]]==s['distance']
                colour=C.warm_pixels(*np.moveaxis(patch,1,0))&inner
                assert int(colour.sum())==warm and (delta>10).sum()==s['motion10']
                assert np.absolute((s['distance'][0]/(s['distance'][0]+s['distance'][3]))-visual)<.00001
                bands=int(np.bincount(y[colour],minlength=104).astype(bool).sum())
                # Leading projection onto the measured rest-to-peak colour direction, no spatial shifts.
                v=refs[3]-refs[0]
                projected=number(((patch-refs[0])*v).sum()/(v*v).sum())
                tracks.append(dict(frame=n,origin=s['origin'],opening=s['q'],weight=s['weight'],active=s['active'],
                    warm_cells=warm,warm_rows=bands,max_change=int(delta.max()),above10=s['motion10'],
                    any_change=int((delta>0).sum()),visual=visual,projection=projected,end=s['distance'][4],peak=s['distance'][3]))
            result[uid]=dict(kind=profiles[uid]['kind'],bounds=bounds,area=len(y),
                direction_flags=signs[uid]['wrong_or_equal'],faint=meta['metrics'][uid]['strong_below11'],frames=tracks)
    assert set(result)==set(targets)
    for b in root['boundaries']:
        uid=b['id'];samples=result[uid]['frames'][-12:]
        assert samples[0]['frame']==b['frame'] and samples[0]['active']
        assert not any(z['active'] for z in samples[1:])
        assert all(z['opening']==z['above10']==z['warm_cells']==0 and z['end']<z['peak'] for z in samples)
    return dict(source=ROOT,code=sha(Path(__file__)),samples=result)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('--check',action='store_true')
    report=serial(inspect_samples())
    persist(RUN_DIR(FULL)/'lines',{'exceptions.json':report},cli.parse_args().check)
    print(digest(report))

