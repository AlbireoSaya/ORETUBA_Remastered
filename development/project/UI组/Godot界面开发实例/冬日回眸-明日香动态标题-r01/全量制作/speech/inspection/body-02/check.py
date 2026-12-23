"""Read-only entry point for the corrected HIY guard and its live render receipts."""
import argparse
import difflib
import json
from pathlib import Path
from build import INPUT,ID,PIN,HERE,DST,ALLOWED
from measure import ROOT,sha,read
from artwork import OLD,collect
from audit import audit,FINAL,SHADER,smooth

U=HERE.parents[1]
RUNTIME=U/'project/motion/actors'
PROOF=DST/'receipt.json'
EDGE='152fed24f520da1f62dea4d1543f61d283fea4c71637448a3cc9b86db25f6b67'
STEPS=[0,114,115,116,230]
MOUTH=[.03,.73,.96,.59,.17]
PAIRS=[(a,b)for a,peers in ALLOWED.items()for b in peers]


def pack(path,except_file=None):
    return {f.relative_to(path).as_posix():sha(f) for f in sorted(path.rglob('*'))
            if f.is_file()and f!=except_file and '__pycache__' not in f.parts}


def historical(deep):
    # The original verifier pins the live slot. Read its signed snapshot instead.
    # This function never redirects or writes any file used by the original script.
    import verify_body as first
    assert sha(first.OUT)==OLD
    report=read(first.OUT)
    assert sha(INPUT)==report['slot']==PIN
    assert sha(RUNTIME/'stage.gd')==report['stage']
    assert sha(RUNTIME/'display.gdshader')==report['shader']==SHADER
    assert sha(first.PROOF/'运行清单.sha256')==report['base']==first.BASE
    assert sha(first.HERE.parent/'menu/receipt.json')==report['historical_menu']
    assert pack(first.HERE)==report['code'] and pack(first.E,first.OUT)==report['work']
    for name,digest in report['peers'].items():
        kind,n=name.split('/')
        file=f'body_sight/{n}/observations.jsonl' if kind=='sight' else f'mark_sight/{n}.jsonl'
        assert sha(first.E.parent/file)==digest
    for name,digest in report['reports'].items():
        assert sha(ROOT/f'reports/{name}.json')==digest
    assert first.continuity()==report['reuse']
    if deep:
        assert first.runs()==report['runs']
        first.replay()
    return dict(body01=OLD,snapshot=PIN,previous_runs=len(report['runs']))


def speech(first,latest):
    paths=[]
    for sig in (first,latest):
        p=ROOT.parent/'profile'/f'{sig}.json'
        if not p.is_file():
            p=U/'project/motion/faces/speech.json'
        assert sha(p)==sig
        paths.append(read(p))
    a,b=paths
    targets={ID+k for pair in PAIRS for k in pair}
    linked={a[k]['donor']for k in targets if 'donor' in a[k]}
    assert len(targets)==8 and len(linked)==2
    assert not [k for k in a.keys()|b.keys()if k.startswith(ID) and a.get(k)!=b.get(k)]
    assert all(k in a and k in b and a[k]==b[k] for k in targets|linked)
    return dict(versions=[first,latest],targets=sorted(targets),donors=sorted(linked))


def regions():
    p=ROOT/'regions01'
    result=read(p/'result.json')
    assert sha(p/'result.json')=='dada27f21fe2df9f8a2a31a53b698f2eb7216fbcbdaaecb894f17e70ef8b1ab4'
    assert sha(p/'probe.json')=='47d097d61a318a72609af97a4e7f43deecad3204f8d06b3261e2a764fa6b3514'
    assert sha(HERE/'regions.gd')==read(p/'actual.json')['helpers']['inspection/body-02/regions.gd']==EDGE
    t=result['terminal']
    assert t['desktop_mode']=='private' and t['cleanup_ok'] and t['desktop_closed']
    assert t['returncode']==0 and not t['timed_out'] and not result['errors'] and result['source_unchanged']
    after=result['after']
    assert after==read(p/'launch.json')['before'] and after['motion/actors/slot.gd']==FINAL
    assert after['motion/actors/display.gdshader']==SHADER
    before=read(ROOT/'truepairs03/result.json')['after']
    changed=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))
    assert changed==['motion/cg/paper.gdshader','motion/cg/surface.gd','motion/faces/speech.json']
    names=speech(before[changed[-1]],after[changed[-1]])
    probe=read(p/'probe.json')
    assert not probe['errors']
    d=probe['details']['regions']
    assert d['ok'] and not d['errors'] and not d['failures'] and not d['source_delta']
    assert len(d['records'])==100 and len(d['ink'])==25 and d['speech']==140
    points=0
    for i,(a,b) in enumerate(PAIRS):
        rows=d['records'][i*20:i*20+20]
        for j,ms in enumerate(STEPS):
            clips=[]
            for n,(old,new)in enumerate(((a,a),(b,b),(a,b),(b,a))):
                left,right,phase,clock,mouth,mix,regions=rows[n*5+j]
                assert (left,right,phase)==(old,new,ms)
                assert abs(clock-(3.7+ms/1000.))<1e-6 and abs(mouth-MOUTH[j])<1e-6
                assert abs(mix-(1 if old==new else smooth(ms)))<1e-6
                assert len(regions)==5 and all(len(v)==64 for v in regions)
                clips.append(regions)
            assert clips.count(clips[0])==4
            left,right,when,fwd,rev=d['ink'][5*i+j]
            assert (a,b,ms)==(left,right,when) and fwd==rev and fwd[0]>0 and fwd[1]==0
            points+=fwd[0]+rev[0]
    assert points==441156
    return dict(captures=100,speech=d['speech'],ink=points,wrong=0,regions=5,
                mouth=MOUTH,ms=STEPS,comparisons=250,changed=changed,profiles=names,
                evidence={k:sha(p/k)for k in ('launch.json','actual.json','result.json','probe.json')})


def inspect(replay,previous):
    current=DST/'lip/slot.gd'
    assert sha(current)==FINAL==sha(RUNTIME/'slot.gd')
    assert sha(DST/'artwork.json')=='7aaacc29cd78de7762352e1021127c184b9445260b51e2a6c9fc8ab0f73b1855'
    assert sha(DST/'audit.json')=='975a43d3bb5aadcd41d57e77a1197cf6bdcb7f5dc47506b735a55e5b3da1ee40'
    delta=''.join(difflib.unified_diff(INPUT.read_text('utf8').splitlines(True),
        current.read_text('utf8').splitlines(True),'body-01/slot.gd','body-02/lip/slot.gd'))
    assert (DST/'body-01-to-02.diff').read_bytes()==delta.encode()
    assert '\n-' not in delta and delta.count('\n@@ ')==4
    if replay:
        assert collect()==read(DST/'artwork.json')
        assert audit()==read(DST/'audit.json')
    return dict(version='WINGS-SPEECH-03/body-02',candidate=FINAL,display=SHADER,
        original=historical(previous),dynamic=regions(),checks=pack(HERE),evidence=pack(DST,PROOF))


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    opts=p.add_mutually_exclusive_group()
    opts.add_argument('--record-new',action='store_true')
    opts.add_argument('--verify',action='store_true')
    p.add_argument('--replay',action='store_true',help='Recompute original pixel and live pair audit')
    p.add_argument('--previous',action='store_true',help='Also recompute 18 signed batches and 11 outputs from body-01')
    args=p.parse_args()
    checks=inspect(args.replay,args.previous)
    if args.record_new:
        with PROOF.open('xb') as out:
            out.write((json.dumps(checks,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode())
    assert read(PROOF)==checks
    print(json.dumps(dict(ok=True,slot=FINAL,signature=sha(PROOF),previous=args.previous,replay=args.replay)))
