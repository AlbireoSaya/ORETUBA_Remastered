"""Read-only comparison against independent, possibly growing, sibling tables."""
import json
from collections import Counter, defaultdict
import sys
sys.dont_write_bytecode=True
import build as b


def compare():
    if not __debug__:
        raise RuntimeError('Run without -O, checks rely on assertions.')
    kinds={r['key']:r['kind'] for r in b.records(b.OUT/'kinds.jsonl')}
    links={r['key']:r for r in b.records(b.LINKS)}
    assert len(kinds)==3542 and set(links)==set(kinds)
    ot=b.Q/'original_ot/pages.jsonl'
    pages={r['asset_key']:r for r in b.records(ot)}
    original=defaultdict(set)
    old_background=Counter()
    for key,v in links.items():
        for o in v['origins']:
            if o['source']!='OT':
                continue
            raw=o['asset_key']
            original[raw].add(kinds[key])
            tab=pages[raw]['tab']
            if tab in (1,2,3,4,5,6) and v['old_kind']=='background':
                old_background[key[0],kinds[key]]+=1
    assert set(original)==set(pages) and len(original)==853
    assert old_background=={('a','cg'):35,('h','cutin'):3}
    assert all(len(vals)==1 for vals in original.values())
    exceptions={}
    for raw,vals in original.items():
        tab=pages[raw]['tab']
        if tab is None:
            assert 'cg' not in vals, raw
        elif vals!=({'background'} if tab==7 else {'cg'}):
            exceptions[raw]=next(iter(vals))
    assert exceptions=={'OT:PIC.LPK/bg71.elg':'other',
                       **{'OT:PIC.LPK/'+n+'.elg':'cutin' for n in
                          ('kob18b','kob18c','zz_02','zz_03','zz_04','zz_05')}}
    print('OT original assets',len(pages),'source SHA256',b.sha(ot))
    print('OT specific picture uses',json.dumps(exceptions,sort_keys=True))
    catalog=b.MOTION.parent.parent/'catalog/cg.jsonl'
    if b.sha(catalog)=='eb4c8132a8ade8740dec942ef13a3fab9da27a985f91c55df63b2ec10ce38dc5':
        old=b.records(catalog)
        matches=0
        for entry in b.records(b.DELTA):
            if entry['old_catalog_line'] is not None:
                row=old[entry['old_catalog_line']-1]
                assert row['reason']==entry['old_reason'] and row['id']==entry['cg_id']
                matches+=1
        assert matches==16
        print('Historical HD admission records',matches)
    else:
        print('Old admission catalog has changed. See dated snapshot in ota-delta.jsonl.')
    for team in ('visual','scenery','inserts'):
        path=b.Q/team/'visual.jsonl'
        if not (b.ROOT/path).is_file():
            print('Not available',team)
            continue
        source=b.records(path)
        assert len({r['key'] for r in source})==len(source)
        for row in source:
            key=row['key']
            assert links[key]['sha256']==row['sha256'],key
            assert kinds[key]==row['kind'],(key,kinds[key],row['kind'])
        print(team,'matched',len(source),'source SHA256',b.sha(path))


if __name__=='__main__':
    compare()
