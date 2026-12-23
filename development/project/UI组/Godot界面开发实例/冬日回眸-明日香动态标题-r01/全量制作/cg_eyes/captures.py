"""Match the local visual observations to the tester's existing captures.
This does not run the game or write, decode or render any picture.
"""
import json
from eligible import HERE, ROOT, rows, lines, check, digest

RELEASE = ROOT / '临时/Wingless-FullMotion-20261219/release'
CASES = {
    'cg04': 'hiy13 hiy14',
    'cg05': 'ai_31 asu68 cg_asu05 cg_miy01a hiy13 hiy14',
    'cg06': 'asu68 cg_asu05 e_yy_10a hiy71 mis72 nar66 yy_09',
    'cg07': 'mis72',
}
CLOSURE = dict(normal=0.,half=.5,shut=1.)


def observations():
    counts={r['id']:r['eyes'] for r in lines((HERE/'coverage.jsonl').read_bytes())}
    results={}
    for batch,names in CASES.items():
        folder=RELEASE/batch
        check(folder.resolve().is_relative_to(ROOT),batch)
        ref=(folder/'combined.json').read_bytes()
        probe=(folder/'probe.json').read_bytes()
        data=json.loads(probe)
        check(data['errors']==[],batch)
        samples=[]
        for k in names.split():
            r,c=rows[k]
            phases=('normal','half','shut') if batch=='cg04' else ('normal','shut')
            for phase in phases:
                label=k+'-'+phase
                record=data['records'][label]
                extra=record['extra']
                check(extra['id']==extra['requested']==r['id'] and extra['size']==r['size'],label)
                check(extra['ready'] and extra['mode']=='dynamic' and not extra['error'],label)
                check(extra['eyes']==counts[r['id']], label)
                values=[a['closure'] for a in extra['channels']]
                check(values==[CLOSURE[phase]]*len(c['people']),label)
                path=(folder/(label+'.png')).resolve()
                check(path.parent==folder.resolve() and digest(path.read_bytes())==record['png'],label)
                samples.append(dict(id=r['id'],phase=phase,eyes=extra['eyes'],png=record['png']))
        results[batch]=dict(index=json.loads(ref)['inputs']['motion/cg/index.json'],
                            combined=digest(ref),probe=digest(probe),samples=samples)
    return results


if __name__=='__main__':
    cases=observations()
    check(cases==json.loads((HERE/'observed.json').read_bytes()),'capture version changed')
    frames=[s for b in cases.values() for s in b['samples']]
    print(len(cases),'sample batches,',len(set(f['id'] for f in frames)),'distinct IDs,',
          len(frames),'existing captures matched; different index revisions')
