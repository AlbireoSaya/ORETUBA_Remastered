"""Resolve natural-speed sequences and cold material diagnostics for one exact cumulative candidate."""
import sys, argparse, hashlib, json, re, collections
from pathlib import Path
Q=Path(__file__).resolve().parent
D=Q.parents[1]
ROOT=next(p for p in Q.parents if (p/'Galgame.md').is_file())
I=Q.parent/'integration'
T=ROOT/'临时/Wingless-Eyelids-20261222'
W=T/'qa'
OLD=ROOT/'临时/Wingless-Eyelids-20261221/release/eyelids07'
PIN='6cc77f14c59fbd5c115b66819298451e3e47af8699d70d7cee89e8d11b76d93f'
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p,pin=None):
    assert p.resolve(strict=True)==p and p.is_relative_to(ROOT)
    if pin:assert sha(p)==pin,p
    return json.loads(p.read_bytes())
def evidence(label,pck):
    assert re.fullmatch('[a-z][a-z0-9_-]+',label)
    root=W/label
    run=read(root/'run.json')
    result=read(root/'complete.json')
    assert run['pack']==pck and run['case']=='lids' and result['exit']==0
    assert sha(root/'run.json')==result['run'] and sha(root/'probe.gd')==run['probe']
    assert sha(Q/(label+'.json'))==run['witness']
    for k,v in result['receipt'].items():assert Path(k).name==k and sha(root/'lids'/k)==v
    seat=read(root/'lids/seat.json')
    t=seat['terminal']
    assert t['desktop_mode']=='private' and not t['timed_out'] and not seat['faults'] and t['cleanup_ok']
    r=read(root/'lids/result.json')
    assert r['pin']==pck and r['ok'] and r['profile']=='cleared' and r['all_ages'] and all(r['checks'].values())
    info=dict(pack=pck,complete=sha(root/'complete.json'),result=result['receipt']['result.json'],probe=run['probe'])
    if run['kind']=='natural':
        meta=read(root/'timeline.json')
        assert meta['complete']==info['complete'] and meta['timeline']==sha(root/'timeline.tsv') and meta['pck']==pck
        info.update(timeline=sha(root/'timeline.json'),skipped=meta['skipped'])
    else:
        meta=read(root/'audit.json')
        assert not meta['review'] and meta['complete']==info['complete'] and meta['pack']==pck
        info.update(audit=sha(root/'audit.json'))
    return info,r['samples']
def fixed(version):
    folder=T/'release'/('blink'+version)
    plan=read(T/'release'/('blink'+version+'.plan.json'))
    delivery=read(folder/'delta.json')
    assert plan['manifest']==delivery['manifest'] and delivery['plan_sha256']==sha(T/'release'/('blink'+version+'.plan.json'))
    assert delivery['base']==PIN and delivery['pck']==sha(folder/'Wingless.pck')
    registry=I/('r'+version)
    manifest=read(registry/'manifest.json',delivery['manifest'])
    delta=read(registry/'delta.json',manifest['delta_sha256'])
    assert delta['version']==manifest['version']=='r'+version and delta['base']==PIN
    return delivery,delta
def identity(diff,record):
    return [diff['signatures'].get('atlas',{}).get(record['card'])]+[
        diff['signatures'].get(program,{}).get(str(record['slot'])) for program in record['programs']]
def sequence(s,job):
    segs=[dict(actor=b['actor'],index=i,frames=len(b['frames']),peak=max(x[5]for x in b['frames']),
               first_draw=b['frames'][0][1],last_draw=b['frames'][-1][1],microseconds=b['frames'][-1][0]-b['frames'][0][0]) for i,b in enumerate(s['blinks'],1)]
    assert all(x['peak']>=.999 and x['last_draw']-x['first_draw']+1==x['frames'] for x in segs)
    return dict(job=job,title=s['title'],card=s['name'],shader=s['shader'],owners=s['owners'],segments=segs)
def collect(v,diagnostics):
    assert re.fullmatch('[0-9]{2}',v) and int(v)>0 and sha(OLD/'Wingless.pck')==PIN
    target,delta=fixed(v)
    branches={r['picture_id']:r for r in delta['gallery'] if r['slot'] in (653,797,999,1079)}
    assert len(branches)==4
    jobs={}; pilot={}; base={}; custom={}
    jobs['live07b'],reference=evidence('live07b',PIN)
    for label,s in reference.items():
        assert s['id'] in branches
        base[label]=sequence(s,'live07b')
    for num in range(int(v),0,-1):
        current=f'{num:02}'
        label='natural'+current
        if not (W/label/'complete.json').exists():continue
        pack,diff=fixed(current)
        info,observed=evidence(label,pack['pck'])
        for tag,s in observed.items():
            if tag not in base or tag in pilot:continue
            row=branches[s['id']]
            if identity(delta,row)!=identity(diff,row):continue
            assert s['source']==reference[tag]['source'] and s['geometry']==reference[tag]['geometry']
            assert s['name']==row['card'] and s['owners']==reference[tag]['owners']
            assert s['shader']==reference[tag]['shader']
            pilot[tag]=sequence(s,label);jobs[label]=info
    assert set(base)==set(pilot) and len(base)==4
    for pair in diagnostics:
        cold,warm=pair.split(',')
        def diagnostic(job):
            v=re.search('([0-9]{2})$',job).group(1)
            pack,d=fixed(v)
            jobs[job],images=evidence(job,pack['pck'])
            return images,d
        cold_images,dc=diagnostic(cold)
        warm_images,dw=diagnostic(warm)
        assert len(cold_images)==1
        tag,c=next(iter(cold_images.items()))
        uid=c['uid'];w=warm_images[tag]
        row=next(r for r in delta['story'] if r['use_id']==int(uid))
        assert identity(dc,row)==identity(dw,row)==identity(delta,row)
        assert c['shader'].endswith('/custom.gdshader') and w['shader'].endswith('/paper.gdshader')
        assert all(c[key]==w[key] for key in ('id','uid','name','source','title','geometry','owners','phases_expected'))
        phases={p[0]:c[p[0]]==w[p[0]] for p in c['phases_expected']}
        eyes=[i['sha']==j['sha'] for i,j in zip(c['eyes'],w['eyes'])]
        custom[uid]=dict(slot=row['slot'],cold=cold,warm=warm,tag=tag,phases=phases,eyes=eyes)
    def totals(d):
        segs=[s for rec in d.values()for s in rec['segments']]
        return dict(frames=sum(s['frames'] for s in segs),sequences=len(segs))
    doc=dict(version=delta['version'],base=PIN,pack=target['pck'],manifest=target['manifest'],delta=target['integration_delta'],
        reference=base,current=pilot,reference_counts=totals(base),counts=totals(pilot),jobs=jobs,diagnostic_pairs=custom)
    dest=W/('replay'+v+'.json')
    if dest.exists():assert read(dest)==doc
    else:
        with dest.open('x',encoding='utf8') as f:json.dump(doc,f,ensure_ascii=False,indent=1)
    print(dest.name,sha(dest),doc['counts'],'jobs',{k:q['job'] for k,q in pilot.items()})
    for uid,pair in custom.items():print(uid,'full match',sum(pair['phases'].values()),'eye match',pair['eyes'])
if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and ROOT.drive.upper()=='X:'):raise SystemExit('Use python -B -I -X utf8 on X')
    p=argparse.ArgumentParser()
    p.add_argument('version')
    p.add_argument('pair',nargs='*',help='cold label and warm label separated by a comma')
    a=p.parse_args()
    collect(a.version,a.pair)

