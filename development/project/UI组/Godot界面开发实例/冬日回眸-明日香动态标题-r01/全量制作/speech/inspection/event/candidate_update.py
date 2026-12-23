"""Validate the two event overrides independently of the game source and the gallery.
The default is read-only. Only an explicitly approved pair can replace the r09 pair.
"""
from __future__ import annotations
import argparse, math, json, os
from collections import Counter
from candidate_check import audit,TOOLS,PAIRS
from delta import block, PINS09
from agenda import P,U,sha
from recheck import H,pack,signed,read,records,checked,dump
from review_temple import prepare,list_changes
from blend import validate_clip

TARGET=P/'speech/project/motion/cg'
RUNTIME={
 16:('0c46a8864f15a05830c2c0fd396d1c637682dece62a0e5bc81c722767b91af2e','435df1f9e602c52afb9041f672dd56427c4afcf63860afa5b794a79f615078d0'),
 18:('74d565617d5344d3a95e7d44092e0127011cd756952b64f3646a5a406b3fe315','435df1f9e602c52afb9041f672dd56427c4afcf63860afa5b794a79f615078d0')}

def verify(no,installed=False):
    original=audit(9)
    expected=U/f'revisions/{no:02d}'
    signatures=dict(zip(('surface.gd','paper.gdshader'),RUNTIME[no],strict=True))
    assert signatures=={f:sha(expected/f) for f in TOOLS}
    if installed:
        assert signatures=={f:sha(TARGET/f) for f in TOOLS}
        assert {p.name for p in TARGET.iterdir()}==set(TOOLS)
    for v in (14,15,16,17):
        assert signed(v)[-1]['files']==read(H/'eventtrial16.json')['files']
    assert sha(U/'events-r16.jsonl')==read(U/'events-r16.json')['records_sha256']
    assert sha(U/'events-r16.json')=='eb8d25b3a5f7f846e82c77d25a588af6a781d1d1663e0106ead300e8fe8ef2f4'
    if no==18:
        prepare()
        assert signed(18)[-1]['files']==signed(19)[-1]['files']
    src=(expected/'surface.gd').read_text('utf8')
    old=(U/'revisions/09/surface.gd').read_text('utf8')
    assert src.replace(block(src),'')==old.replace(block(old),'')
    data,before=map(lambda s:json.loads(block(s)),(src,old))
    rows,cards,_=pack()
    assert set(data)==set(before)
    keys={q['sha256']:q['n'] for q in rows}
    metadata=read(expected/'corrections.json')
    assert {n for n,p,i in metadata['target_eyes']}==set(metadata['target_cards'])
    changes=list_changes(before,data)
    approved=set()
    for n,person,i in metadata['target_eyes']:
        q=rows[n-1]; ps=cards[q['id']]['people']
        assert 0<=i<len(ps[person]['eyes'])
        approved.add((q['sha256'],str(sum(len(p['eyes']) for p in ps[:person])+i)))
    assert set(changes)<=approved
    counts=Counter()
    codes=Counter()
    for k,settings in data.items():
        q=rows[keys[k]-1]
        eyes=[e for person in cards[q['id']]['people'] for e in person['eyes']]
        assert set(settings)==set(before[k])=={str(i) for i in range(len(eyes))}
        for i,eye in enumerate(eyes):
            f=settings[str(i)]
            assert set(f)<={'code','pad','top','floor','middle','left','right','keep','brow','brow_width','roots'}
            assert eye['style']!=8 and 1<=f['code']<=29
            codes[f['code']]+=1
            counts['eyes']+=1
            counts['sides']+=sum(s in f for s in ('left','right'))
            counts['protected_eyes']+=int('left' in f or 'right' in f)
            counts['brows']+=int('brow' in f)
            for j,(top,ink,bottom,mid) in enumerate(eye['line']):
                high=f.get('top',{}).get(str(j),top)
                low=f.get('floor',{}).get(str(j),bottom)
                line=f.get('middle',{}).get(str(j),mid)
                assert all(math.isfinite(v) for v in (high,ink,low,line))
                assert high<=ink<=low and abs(line-mid)<=4
                counts['coordinates']+=1
            for side in ('left','right','brow'):
                if side in f:
                    p=f[side]
                    assert len(p)==8 and all(math.isfinite(t) for t in p)
                    # The GPU takes exactly four knots, so a 2- or 3-knot
                    # line repeats its last identical point at the end.
                    parts=[p[j:j+2] for j in range(0,8,2)]
                    while len(parts)>2 and parts[-2]==parts[-1]:parts.pop()
                    assert all(a[0]<b[0] for a,b in zip(parts,parts[1:]))
                    if side!='brow':assert validate_clip(parts,eye)==p
            assert len(f.get('roots',[]))<=5
            assert all(0<=j<len(eye.get('fringe',[])) for j in f.get('keep',[]))
    assert counts['eyes']==415 and counts['coordinates']==7055 and set(codes)==set(range(1,30))
    assert len(rows)==original['eligible']==242 and len(data)==174
    return dict(runtime=no,reviewed=16,base='09',ids=len(rows),settings=len(data),files=signatures,
        loaded_lid_pairs=PAIRS,mode_counts=dict(sorted(codes.items())),program_deltas=len(changes),**counts)

def install(no):
    proof=verify(no)
    assert {p.name for p in TARGET.iterdir()}==set(TOOLS)
    source=U/f'revisions/{no:02d}'
    previous={f:PINS09[f] for f in TOOLS}
    actual={f:sha(TARGET/f) for f in TOOLS}
    if actual!=proof['files']:
        assert actual==previous
        temp={}
        for f in TOOLS:
            target=TARGET/f
            dest=TARGET/('incoming-event-'+f)
            assert not dest.exists()
            with dest.open('xb') as stream:
                stream.write((source/f).read_bytes())
            assert sha(dest)==proof['files'][f] and sha(target)==previous[f]
            temp[target]=dest
        for target,dest in temp.items():
            assert sha(target)==previous[target.name]
            os.replace(dest,target)
    assert verify(no,True)==proof
    print('installed',checked(U/f'candidate-r{no:02d}.json',dump([dict(proof,previous=previous)])))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('version',type=int,choices=list(RUNTIME))
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--install',action='store_true')
    group.add_argument('--installed',action='store_true')
    args=ap.parse_args()
    if args.install:install(args.version)
    else:print(verify(args.version,args.installed))
