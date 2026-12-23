"""Verify native 30-tick event windows and preserve the exact supplying batch of each tick."""
from measure import *
from collections import Counter
from pathlib import Path


def check(group='fullcycle',pin='7a96de5f84df7b0a9c382c9a8750130e144bf801f5a9466f9ca7558fc4beb2cf'):
    folder=U.parent/'inspection/eventcritical'/group
    assert folder.resolve()==folder and sha(folder/'source.json')==pin
    meta=read(folder/'source.json')
    assert sha(folder/'guide.jsonl')==meta['guide']
    rows=lines(folder/'guide.jsonl')
    batches={};sources={}
    order=[];total=0;eyes=0;counts=Counter()
    for n in sorted(map(int,meta['sources'])):
        run=f'eventtrial{n}'
        d=U/run
        log=U/'reports'/(run+'-cross.json')
        data=read(log)
        proof=data['receipt']['hashes']
        source=read(d/'result.json')
        assert source['source_unchanged'] and not source['errors'] and source['terminal']['returncode']==0 and source['terminal']['cleanup_ok']
        for name in ['result.json','actual.json','launch.json','event.jsonl','probe.json']:
            assert sha(d/name)==proof[name],(run,name)
        src=source['after']
        sources[n]=dict(report=sha(log),events=proof['event.jsonl'],runtime={k:src['motion/cg/'+k]for k in ('paper.gdshader','surface.gd')})
        bank={}
        for card in lines(d/'event.jsonl'):
            for film in card['film']:
                for sample in film['samples']:
                    key=(card['n'],film['person'],sample['tick'])
                    assert key not in bank and card['id']==sample['id']
                    bank[key]=sample
        assert len(bank)==data['windows']
        batches[n]=bank
    for person in rows:
        identity=(person['n'],person['person'])
        assert identity not in order
        order.append(identity)
        eyes+=len(person['eyes'])
        seq=person['samples']
        assert [s['tick'] for s in seq]==list(range(30))
        assert min(s['closure']for s in seq)==0 and max(s['closure']for s in seq)==1
        for s in seq:
            n=s['source'];tick=s['tick']
            d=U/f'eventtrial{n}'
            raw=batches[n][(*identity,tick)]
            assert raw|{'source':n}=={k:v for k,v in s.items()if k!='prior'}
            assert Path(s['file']).name==s['file'] and sha(d/s['file'])==s['png']
            assert abs(s['t']-seq[0]['t']-tick/60)<1e-6
            total+=1
            counts[n]+=1
    assert (len(order),total,eyes)==(221,6630,419)
    assert meta['windows']==total and counts=={int(k):v for k,v in meta['source_counts'].items()}
    return dict(actors=len(order),windows=total,eyes=eyes,applications={str(k):counts[k]for k in sorted(counts)},guide=meta['guide'],provenance=pin,batches={str(k):v for k,v in sources.items()})

if __name__=='__main__':
    persist('eventtrial33-cycle',check())

