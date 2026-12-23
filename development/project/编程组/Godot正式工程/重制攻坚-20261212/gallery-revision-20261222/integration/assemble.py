"""Create a cumulative, reproducible overlay on sweep16. Never writes to an earlier version."""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import source as b

M = b.PREFIX
C = M+'contract.gd'
S = M+'surface.gd'
L = M+'links.json'
X = M+'index.json'
Y = M+'lids.json'
ATLAS = M+'iris.bin'
def release(version):
    assert re.fullmatch('r[0-9]{2}',version),version
    return version

def digest_code(out, script, target):
    old, new = [b.sha(f[target]).encode() for f in (b.F,out)]
    assert out[script].count(old)==1,(script,target)
    out[script] = out[script].replace(old,new)

def registrations(promote):
    data = deepcopy(b.links)
    for slot in sorted(b.static):
        key = b.picture[slot]
        del data['gallery'][key]
        del data['gallery_scope'][key]
    for use in b.removed:
        del data['story'][str(use)]
    for slot in promote:
        row = data['gallery'][b.picture[slot]]
        assert slot in b.missing|{949,950,951} and row['mode']=='breath'
        row['mode']='motion'
        for use,mode in b.uses_by_slot[slot]:
            call=data['story'][str(use)]
            assert call['id']==row['id'] and mode==('motion' if slot in b.reuse else 'breath')
            call['mode']='motion'
    return data

def payload(out,links,cards):
    out[L] = b.pack(links)
    out[X] = b.pack(b.index | {'items':{k:cards[k] for k in b.index['items']}})
    out[Y] = b.pack({k:cards[k] for k in b.lids})
    assert max(len(out[n]) for n in [L,X,Y])<1048576
    for name in ('basic','custom','plain','paired','soft_lids'):
        digest_code(out,S,M+name+'.gdshader')
    for key in (S,L,X,Y,M+'paper.gdshader'):
        digest_code(out,C,key)
    uses = sorted(map(int,links['story']))
    assert set(uses)==b.used.keys()-b.removed
    expression = ','.join(f'{u}:true' for u in uses).encode()
    out[C],n = re.subn(rb'(?<=const USES := \{)[0-9:true,]+(?=\})',expression,out[C])
    assert n==1 and set(map(int,re.findall(rb'([0-9]+):true',out[C])))==set(uses)
    return {k:v for k,v in out.items() if b.F.get(k)!=v}

def inventory(links,cards):
    if 'prelude' in links:
        import concert,additional
    def record(slot,e,**values):
        c=cards[e['id']]
        active=e['mode']=='motion'
        eyes=b.eyes(c) if active else 0
        if active:
            assert eyes>0 and c['iris_slot']==slot
        programs=b.programs(c,e) if active else ['plain']
        if not active and c['sha256']=='2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd':
            programs=['paper']
        if 'prelude' in links and slot in concert.CLOCKS:
            programs=[concert.CLOCKS[slot]]
        return dict(slot=slot,card=e['id'],mode=e['mode'],eyes=eyes,programs=programs,
                    rect=e['rect'],**values)
    gallery=[]
    story=[]
    for slot,key in sorted(b.picture.items()):
        if key in links['gallery']:
            entry=links['gallery'][key]
            assert b.mapping[slot]['row']['image']==entry['image']
            gallery.append(record(slot,entry,picture_id=key))
    for use,slot in sorted(b.used.items()):
        if str(use) in links['story']:
            entry=links['story'][str(use)]
            story.append(record(slot,entry,use_id=use,sha=entry['sha'],size=entry['size']))
    assert len(gallery)==len(links['gallery'])==len(links['gallery_scope'])==226
    assert len(story)==len(links['story'])==383
    groups=len({b.mapping[g['slot']]['title'] for g in gallery})
    assert groups==128
    result=dict(gallery=gallery,story=story,groups=groups)
    if 'prelude' in links:
        result['prelude']=[record((concert.CUES|additional.CUES)[site][0],e,site=site,sha=e['sha'],size=e['size'],processing_word=e['processing_word']) for site,e in links['prelude'].items()]
    return result

def write(version,previous,files,delta,sources,emit):
    large=b.OUT/version/'project'
    small=b.HERE/version
    assert large.resolve()==large and b.OUT.drive.upper()=='E:'
    digests={k:b.sha(v) for k,v in files.items()}
    for name,blob in files.items():
        target=large/name
        assert target.resolve()==target and target.is_relative_to(large)
        if emit and previous and not target.exists():
            prior=b.OUT/previous/'project'/name
            if prior.is_file() and prior.read_bytes()==blob:
                target.parent.mkdir(parents=True,exist_ok=True)
                target.hardlink_to(prior)
        b.save(target,blob,emit)
    assert {k.relative_to(large).as_posix() for k in large.rglob('*') if k.is_file()}==set(files)
    report=b.pack(delta)
    meta=dict(base=b.PIN,base_manifest=b.LAST,version=version,sources=sources,
              files=digests,delta_sha256=b.sha(report),gallery=len(delta['gallery']),
              story=len(delta['story']),groups=delta['groups'])
    b.save(small/'delta.json',report,emit)
    b.save(small/'manifest.json',b.pack(meta),emit)
    print(version,'manifest',b.sha(b.pack(meta)),'delta',b.sha(report))
    print('catalog',meta['groups'],Counter(r['mode'] for r in delta['gallery']))
    print('story',Counter(r['mode'] for r in delta['story']),'members',list(files))

def run(version,previous=None,eyes=None,performance=None,emit=False):
    assert int(version[1:]) == (1 if previous is None else int(previous[1:])+1)
    previous_sha=b.LAST
    old_slots=set()
    old_eyes={}
    if previous:
        prior=b.HERE/previous
        previous_sha=b.sha((prior/'manifest.json').read_bytes())
        assert b.load(prior/'manifest.json')['delta_sha256']==b.sha((prior/'delta.json').read_bytes())
        old_delta=b.load(prior/'delta.json')
        old_slots=set(old_delta['slots'])
        old_eyes=old_delta.get('eyes',{})
    out = b.F.copy()
    cards = deepcopy(b.cards)
    sources = {b.SCOPE.name:b.SOURCE}
    promote = set(b.reuse)
    if version>='r02':
        import donors
        promote.update(donors.PAIRS)
        sources['integration/donors.py']=b.sha((b.HERE/'donors.py').read_bytes())
    if version>='r05':
        import profiles
        promote.update(profiles.NEW)
        sources['integration/profiles.py']=b.sha((b.HERE/'profiles.py').read_bytes())
    links=registrations(promote)
    if version>='r06':
        assert performance
        import concert
        concert.install(performance,links,out,sources)
        if version>='r10':
            import additional
            additional.apply(links,out,sources)
    else:
        assert performance is None
    if version>='r02':
        donors.apply(cards,links,out)
    extra={}
    more={652,1134} if version=='r10' else set()
    if performance:
        extra['performance_revision']=performance
        if old_delta.get('performance_revision')!=performance:
            more.update(concert.CLOCKS)
            if version=='r06':
                more.add(1111)
    if eyes:
        import imports
        state=imports.eyes(eyes,cards,links,out,sources)
        extra.update(eyes=state,eyes_revision=eyes)
        more.update(int(s) for s in state.keys()|old_eyes.keys() if state.get(s)!=old_eyes.get(s))
    else:
        assert not old_eyes
    if version>='r04':
        import seams
        seams.apply(out)
        sources['integration/seams.py']=b.sha((b.HERE/'seams.py').read_bytes())
        if version=='r04':
            more.update(donors.PAIRS)
    if version>='r05':
        import trim
        trim.apply(out)
        if version>='r07':
            import framing
            framing.bind(profiles,out,sources)
            if version=='r07':
                more.update(profiles.NEW)
        if version>='r08':
            import wings,glaze
            wings.apply(out,cards,links,sources)
            glaze.bind(profiles,out,sources)
            if version=='r08':
                more.update(profiles.NEW|wings.SLOTS)
        if version>='r09':
            import junctions
            junctions.bind(profiles,out,sources)
            if version=='r09':
                more.update(junctions.SLOTS)
        profiles.apply(cards,links,out,profiles.NEW)
        sources['integration/trim.py']=b.sha((b.HERE/'trim.py').read_bytes())
        if version=='r05':
            more.update(donors.PAIRS)
    files=payload(out,links,cards)
    if version=='r01':
        assert set(files)=={C,L}
    touched=sorted(b.static|promote|set(map(int,extra.get('eyes',{})))|(set(concert.CLOCKS) if performance else set()))
    delta=dict(base=b.PIN,version=version,previous=previous or 'sweep16',previous_manifest=previous_sha,
               static_slots=sorted(b.static),removed_uses=sorted(b.removed),promoted=sorted(promote),
               slots=touched,incremental={'slots':sorted((set(touched)^old_slots)|more)},**inventory(links,cards),**extra)
    write(version,previous,files,delta,sources,emit)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('version',type=release)
    ap.add_argument('--previous',type=release)
    ap.add_argument('--eyes',type=release)
    ap.add_argument('--performance',type=release)
    ap.add_argument('--emit',action='store_true')
    run(**vars(ap.parse_args()))
