"""Per-picture and per-run review ledger for the verified 242-item revision 16."""
from __future__ import annotations
from collections import Counter,defaultdict
from hashlib import sha256
from recheck import signed,checked,sha,read,records,dump,H,U,TAGS,RUNS
from ledger import compile_record,signed_files
from review_finish import last
from series_report import report
import argparse

def archive16(write=False):
    current,archive=compile_record(16,machine_only=True)
    baseline,history,signatures,chosen,comparison=last()
    assert sha(U/'watch-r09.jsonl')=='56aa18c8df5caf5fa2274226d7243f652fdbb59d375e335fdb039bd72dc97dd8'
    assert sha(U/'watch-r09.json')=='62706bc5ba05ff16c0a128a5c5e919a760ca91bf327795c311127474c6a9ddc4'
    watch={q['n']:q for q in records(U/'watch-r09.jsonl')}
    assert len(watch)==84
    courses,series=report()
    assert dump(courses)==(U/'series-r16.jsonl').read_bytes()
    assert read(U/'series-r16.json')['data']==sha(U/'series-r16.jsonl')
    archive['series']={'ledger':sha(U/'series-r16.jsonl'),'manifest':sha(U/'series-r16.json'),
                       'actors':series['people'],'distinct':series['items'],'windows':series['frames'],'limits':series['limits']}
    per_item=defaultdict(list)
    for q in courses:per_item[q['n']].append(q)
    archive['schema']='wings-demo-event-inspection/2'
    archive['current_sight']=signatures
    archive['comparison_sha256']=comparison
    archive['reference']={'ledger09':sha(U/'events-r09.jsonl'),'manifest09':sha(U/'events-r09.json'),
                          'watch_reason':sha(U/'watch-r09.jsonl'),'watch_reference':sha(U/'watch-r09.json')}
    archive['review_runs']={}
    for version in (9,11,14,16):
        folder,_,_,_,state=signed(version)
        archive['review_runs'][version]=dict(signed_files(folder),inputs=state)
    for row,old in zip(current,baseline,strict=True):
        assert all(row[k]==old[k] for k in ('id','asset_sha256','n','mode','people','eyes','prior','windows','original_mesh'))
        n=row['n'];selected=chosen.get(n,0)
        rec=row['current']
        assert bool(rec['changed'])==bool(selected)
        if selected:observed=history[selected][n]
        else:observed=old['prior']['observation']
        assert observed['eyes']==[w['person'] for w in row['windows']]
        row['reviews']=[{'version':v,'observation':history[v][n]} for v in history if n in history[v]]
        rec['adjudication']=observed['verdict']
        rec['observation']=observed
        rec['review_source']=f'eventtrial{selected:02}' if selected else row['prior']['run']
        rec['rechecked_by']='actual' if selected==16 else 'exact_frame_rgb'
        if n in watch:
            rationale=watch[n]
            assert rationale['id']==row['id'] and rationale['asset_sha256']==row['asset_sha256']
            assert rationale['reference']==history[9][n]
            row['r09_watch_reason']=rationale['reason']
        if n in per_item:row['continuous']=per_item[n]
        assert rec['adjudication'] in ('ok','watch'),(n,rec['adjudication'])
    stats=archive['facts']
    stats['current_verdict']=dict(Counter(r['current']['adjudication'] for r in current))
    stats['problem_ids']={v:[r['n'] for r in current if r['current']['adjudication']==v] for v in ('watch','issue','uncertain','pending')}
    stats['new_visible']=sum(len(item['seen']) for version in history for item in history[version].values())
    stats['reviews_per_pass']={v:len(z) for v,z in history.items()}
    stats['last_review_source']=dict(Counter(r['current']['review_source'] for r in current))
    stats['series_corner_review']=[q['n'] for q in courses if q['series']==(17,)]
    assert stats['current_verdict']=={'ok':140,'watch':102}
    archive['records_sha256']=sha256(dump(current)).hexdigest()
    expected=(U/'events-r16.jsonl',U/'events-r16.json')
    for p,data in zip(expected,(dump(current),dump([archive]))):
        if write:print(p.name,checked(p,data))
        else:assert p.read_bytes()==data,p
    print(stats['current_verdict'],stats['last_review_source'])
    return current,archive

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    archive16(p.parse_args().write)
