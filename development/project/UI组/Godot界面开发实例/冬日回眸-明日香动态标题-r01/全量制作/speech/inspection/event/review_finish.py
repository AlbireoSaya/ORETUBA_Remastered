"""Reconcile the last 242-item pass with the exact phase actually reviewed."""
from __future__ import annotations
from collections import Counter
from review_more import H,U,prepare,previous,review,sha,records,read,dump,PREV,checked
from review_edges import issue
from recheck import signed,TAGS
from difference import validate_version
import argparse

def frozen(guide,generation,groups):
    hashes={}
    verified={}
    for k in groups:
        result,sig=review(k,generation,guide)
        hashes[k]=sig
        for q in result:
            assert q['n'] not in verified
            verified[q['n']]={**q,'group':k}
    assert len(verified)==len(guide)
    return verified,hashes

def reference():
    rows=previous()
    guide11,_=prepare(11)
    guide14,_=issue(14)
    history={9:{r['n']:r['current']['observation'] for r in rows if r['current']['changed']}}
    signatures={9:read(U/'events-r09.json')['current_sight']}
    history[11],signatures[11]=frozen(guide11,3,'ABCD')
    history[14],signatures[14]=frozen(guide14,4,'BCD')
    assert [len(history[v]) for v in history]==[174,38,10]
    assert {n for n,z in history[11].items() if z['verdict']=='issue'}<=history[14].keys()
    assert all(z['verdict'] not in ('uncertain','issue') for z in history[14].values())
    return rows,history,signatures

def last():
    rows,history,signatures=reference()
    chosen={}
    for version in (9,11,14):
        for n in history[version]:chosen[n]=version
    by_version={v:validate_version(v)[2] for v in (9,11,14,16)}
    assert len(by_version[16])==len(rows)==242
    proof={}
    for v in (9,11,14):
        doc=H/f'compare-{v:02d}-16.json'
        data=read(doc)
        assert data['manifests']==[read(H/f'eventtrial{k:02d}.json')['manifest'] for k in (v,16)]
        assert data['time_or_outside_changed']==0 and data['rows']==sha(doc.with_suffix('.jsonl'))
        proof[v]=sha(doc)
    state=read(H/'eventtrial16.json')
    title=state['label']+'-'+state['manifest'][:12]+'-'+state['capture'][:12]
    changed=[]
    for raw in rows:
        n=raw['n']
        v=chosen.get(n,9)
        source=by_version[v][n]; final=by_version[16][n]
        assert raw['id']==source['id']==final['id']
        assert raw['asset_sha256']==source['sha256']==final['sha256']
        assert source['exit_rgb']==final['exit_rgb']==raw['prior']['exit_rgb']
        assert source['lid_reference']==final['lid_reference']
        diff=[tag for tag in TAGS if source['frames'][tag]['rgb']!=final['frames'][tag]['rgb']]
        if not diff:
            assert source['natural']==final['natural'],n
            if n not in chosen:assert all(raw['prior']['phase_rgb'][t]==final['frames'][t]['rgb'] for t in TAGS)
            continue
        assert n==130 and v==11 and diff==['half']
        ref=history[v][n]
        changed.append(dict(n=n,id=raw['id'],label=title,group=ref['group'],
            seen=['high','r11_half','r11_shut','half','shut'],eyes=ref['eyes']))
    assert len(changed)==1
    history[16],signatures[16]=frozen(changed,5,'C')
    assert signatures[16]['C']=='24ab7b5ffd13fe0e6e5479537ddbff22854b039e62330ae6b358b043fe53213c'
    chosen[130]=16
    assert len(chosen)==174
    return rows,history,signatures,chosen,proof

if __name__=='__main__':
    rows,history,signatures,chosen,proof=last()
    for v,data in history.items():
        print(v,dict(Counter(q['verdict'] for q in data.values())),signatures[v])
    print('Sample source',dict(Counter(chosen.values())),242-len(chosen),'baseline')
    print('Final observations',dict(Counter(history[chosen[r['n']]][r['n']]['verdict'] if r['n'] in chosen else r['prior']['observation']['verdict'] for r in rows)))
