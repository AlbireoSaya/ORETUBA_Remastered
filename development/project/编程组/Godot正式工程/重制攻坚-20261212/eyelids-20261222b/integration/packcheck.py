"""Verify every complete new package member and all shared/donor panel references."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import assemble as a

sys.path.insert(0,str(b.D/'ui-r40/release'))
from pck40 import parse

DONOR='995937c9500e661cbf7dc4e779cc9d9fef073cac36ba40c97d6957d5f0939146'


def verify(version,emit=False):
    meta,delta=a.read(version)
    release='sweep'+version[1:]
    out=b.T/'release'/release
    pin=b.load(out/'delta.json')
    assert pin['base']==b.PIN and pin['label']==release and pin['manifest']==b.sha(b.pack(meta))
    assert pin['integration_delta']==meta['delta_sha256'] and pin['items']==887
    assert pin['plan_sha256']==b.sha((out.parent/(release+'.plan.json')).read_bytes())
    baseline=(b.ARCHIVE/'Wingless.pck').read_bytes()
    assert b.sha(baseline)==b.PIN
    old={key:b.sha(blob) for key,blob in parse(baseline).items()}
    del baseline
    candidate=(out/'Wingless.pck').read_bytes()
    assert b.sha(candidate)==pin['pck']
    members=parse(candidate)
    del candidate
    assert len(members)==887 and old.keys()==members.keys()
    differences={}
    for name,blob in members.items():
        digest=b.sha(blob)
        if digest!=old[name]:
            differences[name]=dict(before=old[name],sha256=digest,bytes=len(blob))
    assert differences==pin['overlay']
    assert {name:proof['sha256'] for name,proof in differences.items()}==meta['files']
    assert all(name.startswith(b.PREFIX) for name in differences)
    payload={key:members[b.PREFIX+key] for key in b.files}
    a.verify(payload,delta.get('panels',{}))
    assert members['motion/events.gd']==b.service
    assert members[b.PREFIX+'links.json']==b.files['links.json']
    for program in sorted(a.old.PROGRAMS | {'plain'}):
        path=program+'.gdshader'
        blob=members[b.PREFIX+path]
        assert blob.count(b'motion *= 0.15;')==1
        if program=='plain':
            assert b.PREFIX+path not in differences
            continue
        oldshader=b.files[path]
        candidate_scope=a.scope.signatures(program,oldshader,blob,a.old.SLOTS)
        assert {str(k):v for k,v in candidate_scope.items()}==delta['signatures'].get(program,{})
    cards=json.loads(payload['index.json'])['items'] | json.loads(payload['lids.json'])
    donors={name:{'iris_patch':card['paired']} for name,card in cards.items() if 'paired' in card}
    bank=members[b.PREFIX+'lids.bin']
    assert b.sha(bank)==DONOR and len(donors)==b.verify_atlas(bank,donors)==17
    assert all(v['iris_patch']==b.cards[k]['paired'] for k,v in donors.items())
    atlas=payload['iris.bin']
    assert b.verify_atlas(atlas,cards)==184 and len(atlas)==len(b.files['iris.bin'])==31489620
    panels={}
    for name,r in delta.get('panels',{}).items():
        key=cards[name]['iris_patch']
        source=b.atlas_slice(b.files['iris.bin'],b.cards[name]['iris_patch'])
        current=b.atlas_slice(atlas,key)
        changed=[i for i,(x,y) in enumerate(zip(source,current,strict=True)) if x!=y]
        assert len(changed)==r['bytes'] and len({i//4 for i in changed})==r['pixels']
        pair=(r['bytes'],r['pixels'])
        assert panels.setdefault(key['offset'],pair)==pair
    result=dict(version=version,base=b.PIN,pack=pin['pck'],receipt=b.sha((out/'delta.json').read_bytes()),
                manifest=pin['manifest'],members=len(members),modified=sorted(differences),
                unchanged=len(members)-len(differences),service_sha=b.sha(b.service),donor_sha=DONOR,
                donors_checked=len(donors),checked_iris_regions=184,modified_cards=len(delta.get('panels',{})),
                modified_distinct_regions=len(panels),changed_bytes=sum(r[0] for r in panels.values()),
                changed_pixels=sum(r[1] for r in panels.values()),links_sha=b.sha(payload['links.json']))
    b.save(b.HERE/'coverage'/(version+'-包内核对.json'),b.pack(result),emit)
    print(version,'scope',len(differences),'members,',len(panels),'regions,',result['changed_pixels'],'pixels,',
          result['changed_bytes'],'bytes, evidence',b.sha(b.pack(result)))
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('versions',type=a.release,nargs='+')
    ap.add_argument('--emit',action='store_true')
    args=ap.parse_args()
    for version in args.versions:
        verify(version,args.emit)
