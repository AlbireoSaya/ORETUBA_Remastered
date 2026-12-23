"""Bind the glasses fix to the existing portrait/media projection, retaining the first lock."""
from lock_portraits import projection, LEGACY, SELECTION, RUNTIME, inventory_paths, generate, lines, read, rel, js, sha, save, digest, ROOT, HERE, sys
from portrait_components import OLD, EYES, RIG, BEFORE, pieces
LOCK=HERE/'portrait-lock-r2.json'
def build(write=False):
    assert digest(OLD)=='6dc86e287d1758f388bfc5a5b830e75ef0768d9e639946d29f7aac3d26102739'
    assert digest(BEFORE)=='cb1b67b56876d3c6c1e33938c3b3ee8cdfa81bde3dca53501b4ff95f9ff0897e'
    old=read(OLD); before=read(BEFORE); after=pieces()
    pins=old['inputs'].copy()
    assert pins[rel(RIG)]==before['rig']
    assert before['components'].keys()==after['components'].keys()
    changed_eyes=[]; changed_other=[]
    for k,b in before['components'].items():
        a=after['components'][k]
        if a[:2]!=b[:2]:changed_other.append(k)
        if a[2]!=b[2]:changed_eyes.append(k)
    a=after['associations']; b=before['associations']
    changed_lids=sorted(k for k in set(a)|set(b) if a.get(k)!=b.get(k))
    changed=sorted(set(changed_eyes+changed_lids))
    if write:print('changed',len(changed),'eyes',len(changed_eyes),'links',len(changed_lids),'non-eye fields',changed_other)
    assert set(changed_other)==set(changed_eyes) and len(changed_eyes)==16
    assert len(changed)==len(changed_lids)==22 and all(after['components'][k][0]=='hiy'for k in changed)
    assert set(b)-set(a)==set(changed_eyes) and not set(a)-set(b)
    # Recreate both prior signatures in memory. Removing the guard and restoring blink should exactly recover revision 1.
    for r in read(RIG)['portraits']:
        k=r['id']
        if k not in changed_eyes:continue
        assert r['facial'].pop('eye_guard')=='glasses_alignment'
        eyes=r['facial'].pop('eyes')
        assert len(eyes)==2 and all(e['blink'] is False and e['gaze'] is False for e in eyes)
        for eye in eyes:eye['blink']=True
        assert [r['character_id'],sha(js(r).encode()),sha(js(eyes).encode())]==before['components'][k],k
    pins[rel(RIG)]=after['rig']
    pins[rel(EYES)]=after['lids']
    for p in (BEFORE,OLD,HERE/'portrait_components.py',HERE/'lock_portraits_r2.py',HERE/'assemble.py',HERE/'corrections.py'):
        pins[rel(p)]=digest(p)
    base={x['id']:x for path in inventory_paths()[:3] for x in lines(path)}
    rigs=read(RIG)['portraits']
    result,pack,aliases=generate(rigs,{},[],base,set(),{})
    current=projection(result,pack,aliases)
    for k,v in old['projection'].items():
        if k!='aliases_sha256':assert current[k]==v,(k,v,current[k])
    visible={r['id']:r['character_id']for r in result['portraits']}
    for k,row in read(EYES).items():
        assert visible[k]==visible[row[0]]
    assert all(digest(ROOT/q)==h for q,h in pins.items()),'An input changed; review its owner before signing.'
    item=dict(schema='wings-portrait-projection/2',previous=rel(OLD),inputs=pins,projection=current,
              before=dict(rig=before['rig'],lids=before['lids']),changed_eyes=sorted(changed_eyes),changed_lids=changed_lids,affected=changed)
    if write:
        assert not LOCK.exists() or read(LOCK)==item
        save(LOCK,(js(item)+'\n').encode())
    else:assert read(LOCK)==item
    print('portrait projection',current['display'],current['approved_ids'],'affected',len(changed),'lock',digest(LOCK))
    return current
if __name__=='__main__':
    assert __debug__
    build('--write' in sys.argv)
