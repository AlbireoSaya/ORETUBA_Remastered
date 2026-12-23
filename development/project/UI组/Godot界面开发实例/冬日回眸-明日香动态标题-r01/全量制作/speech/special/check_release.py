"""Recheck the fixed v8 artifact and the original local release captures."""
import json
from collections import Counter
from captured import RELEASE, merged_table, report
from verify import HERE, require, sha, versions

PAIR = ('set05','set06b')
FIX = {'portrait:dai01b','portrait:lr201h','portrait:sak01c','portrait:sak02c'}

def main():
    old, new = [json.loads((RELEASE / label / 'actual.json').read_bytes()) for label in PAIR]
    for k in ('assets','baseline'):
        require(old[k] == new[k],k)
    prev, now = [r['overlay']['overlay'] for r in (old,new)]
    key = 'motion/faces/speech.json'
    diff={k for k in set(prev)|set(now) if prev.get(k)!=now.get(k)}
    require(diff == {key},'different runtime',diff)
    signed = versions()['speech.v8.json']
    ofile,nfile = merged_table(prev[key]),merged_table(now[key])
    require(all(signed[k] == nfile[k] for k in signed),'rows differ from set06b')
    require({k for k in signed if ofile[k]!=nfile[k]} == FIX,'unexpected changes')
    expected = json.loads((HERE/'captured.v8.json').read_bytes())
    data = report(PAIR,'speech.v8.json')
    require(expected == data,'capture summary mismatch')
    require(data['covered']==64 and not data['pending'],'missing portraits')
    counts=data['counts']
    for k in ('mute_different','outside','protected','fixed_lower_changed'):
        require(counts[k] == 0,k,counts[k])
    require(counts['active_rest_peak']==64 and counts['guard_samples']>0
            and counts['fixed_lower_samples']>0,'missing pixel tests')
    phases=('rest_weak','weak_half','half_peak','rest_peak')
    entries=data['entries']
    minimum = {phase:min(r[phase] for r in entries.values()) for phase in phases}
    require(min(minimum.values())>0,'stationary interval')
    require(all(entries[k]['batch']==PAIR[1] for k in FIX),'untested adjustments')
    previous=json.loads((HERE/'captured.set05.json').read_bytes())
    require(previous['runs'][PAIR[0]]==data['runs'][PAIR[0]],'capture identity')
    changed=sorted(k for k,d in entries.items()
                   if d['phase_hashes']!=previous['entries'][k]['phase_hashes'])
    require(set(changed)==FIX,'unexpected pixel differences',changed)
    final=dict(counts=counts,minimum=minimum,changed=changed,table=now[key],
               revisions=dict(Counter(v['batch'] for v in entries.values())),
               profile=sha((HERE/'speech.v8.json').read_bytes()),
               capture=sha((HERE/'captured.v8.json').read_bytes()))
    print(json.dumps(final,ensure_ascii=False,indent=2,sort_keys=True))

if __name__=='__main__':
    main()
