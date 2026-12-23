"""Freeze the portrait projection independently of the developing CG approvals."""
from assemble import *
LOCK=HERE/'portrait-lock.json'
def projection(result,pack,aliases):
    displayed=result['portraits']
    permitted=[r for r in aliases if r['id'].startswith('portrait:')]
    selected=[r for r in pack if not r['id'].startswith('cg:')]
    used={p['id']for r in displayed for p in r.get('parts',[r])}
    actual=[r['id'] for r in displayed]
    identifiers=actual+[k for r in displayed for k in r['alias_ids']]
    assert len(identifiers)==len(set(identifiers))==len(permitted)
    assert set(identifiers)=={r['id']for r in permitted}
    assert len(used)==len(selected) and used=={r['id'] for r in selected}
    for r in displayed:
        assert r['eligible'] is True
        for p in r.get('parts',[r]):
            assert p['eligible'] and p['file']=='res://motion/assets/'+p['sha256']+'.blob'
    return dict(display=len(displayed),approved_ids=len(permitted),alias_ids=len(identifiers)-len(actual),
                characters=len({r['character_id'] for r in displayed}),combinations=sum('parts'in r for r in displayed),
                files=len(selected),blobs=len({r['sha256'] for r in selected}),physical_part_ids=sum(r['id'].startswith('part:')for r in selected),
                display_sha256=sha(js(displayed).encode()),aliases_sha256=sha(js(permitted).encode()),pack_sha256=sha(js(selected).encode()))
def build(write):
    sources=[*inventory_paths()[:3],LEGACY,SELECTION,RUNTIME/'portraits/index.json']
    evidence=[HERE/name for name in ('historical-pins.json','stage-checks.json','formal-summary.json','slot-evidence.jsonl','unresolved.jsonl','unresolved-sources.json',
                                      'formal-assets.jsonl','references.jsonl.gz','fallbacks.jsonl.gz','bindings.jsonl','dispatch.jsonl')]
    code=[HERE/name for name in ('inventory.py','prelude.py','extra.py','formal.py','verify_stage.py','gaps.py','historical.py','lock_portraits.py')]
    pins={rel(q):digest(q)for q in sources+evidence+code}
    base={r['id']:r for path in inventory_paths()[:3] for r in lines(path)}
    pts=read(RUNTIME/'portraits/index.json')['portraits']
    selection={r['id']:r for r in lines(SELECTION)}
    accepted={k for k,r in base.items()if r['eligible']}
    assert {r['id'] for r in pts if r['eligible']}==accepted
    assert {k for k in accepted if k.startswith('portrait:extra_')}==set(selection)
    assert all(r['decision']=='include' and r['reason'] and r['asset_key']==base[k]['asset_key'] and r['size']==base[k]['size'] for k,r in selection.items())
    values=generate(pts,{},[],base,set(),{})
    expected=projection(*values)
    assert expected['display']==1667 and expected['approved_ids']==1672 and expected['combinations']==135
    assert all(digest(ROOT/q)==h for q,h in pins.items())
    item=dict(schema='wings-portrait-projection/1',inputs=pins,projection=expected)
    if write:
        assert not LOCK.exists() or read(LOCK)==item,'Independent portrait revision required'
        save(LOCK,(js(item)+'\n').encode())
    else:assert read(LOCK)==item
    print(js(expected))
    return expected
if __name__=='__main__':
    assert __debug__
    build('--write' in sys.argv)
