"""Reconcile declared catalogue groups, actual displayed poses and RGB readbacks."""
from overlay import *
from measure import persist
from collections import defaultdict,Counter
from itertools import permutations,combinations
HIY={'portrait:hiy_c14x','portrait:hiy_c15x','portrait:hiy_e14x'}
def report(label):
    probe=read(U/label/'probe.json')
    assert not probe['errors'] and probe['window']==[1440,1080]
    return probe['details']
def cohorts(label):
    data=report(label)
    retired=data['retire']
    group=data['cohort']
    families=data['families']
    for q in [retired,group,families]:assert q['ok'] and not q['errors'] and not q['failures']
    rows={row['id']:row for row in read(SRC/'motion/catalog/index.json')['portraits']}
    bins=defaultdict(list)
    for k,v in rows.items():bins[tuple(v[key] for key in ['actor_id','outfit','camera','pose_id'])].append(k)
    assert len(bins)==341
    def separate(a,b):
        return ((a in HIY)!=(b in HIY)) or (rows[a]['actor_id']=='kur' and (rows[a]['source']=='Prelude')!=(rows[b]['source']=='Prelude'))
    pairs={tuple(sorted(pair)) for group_ids in bins.values() for pair in combinations(group_ids,2)}
    split={pair for pair in pairs if separate(*pair)}
    assert len(pairs)==families['count']==5424 and len(split)==91
    assert {tuple(sorted(pair))for pair in families['removed']}==split
    assert len(group['observed'])==72 and len(group['pairs'])==24
    for key,step,picked,wait,fade,capture in group['observed']:
        old,new=key.split('>')
        cut=group['pairs'][key]
        assert separate('portrait:'+old,'portrait:'+new)==cut
        expected=old if cut and step==0 else new
        assert picked=='portrait:'+expected and wait==(cut and step==0)
        if cut or step==2:assert capture['rgb']==group['refs'][expected]['rgb']
        else:
            s=[.115,.15][step]/.23
            assert abs(fade-s*s*(3-2*s))<1e-5
    return {'id':label,'probe':sha(U/label/'probe.json'),'groups':len(bins),'combinations':len(pairs),'direct_switch':len(split),
        'sampled_directions':len(group['pairs']),'sampled_immediate_after_delay':sum(group['pairs'].values()),
        'actions':retired['checks'],'cross':retired['cross'],'release':retired['released'],'removed':sorted(map(list,split))}
def cuts(label):
    data=report(label)['cuts']
    poses=set(['asu02','asu02a','asu02b','asu02f','asu02j'])
    assert data['ok'] and set(data['pure'])==poses
    assert {(q['a'],q['b'])for q in data['pairs']}==set(permutations(poses,2))
    for x in data['pairs']:
        assert len(x['steps'])==10
        for i,step in enumerate(x['steps'],1):
            n,shown,wait,frame,ok=step
            right=x['a']if n<9 else x['b']
            assert n==i and shown=='portrait:'+right and frame==data['pure'][right][n] and ok
            assert abs(wait-max(9-n,0)/60)<.00001
    return dict(label=label,directions=len(data['pairs']),steps=200,sha256=sha(U/label/'probe.json'))
def actions(*labels):
    transitions={}
    expected={}
    counts=Counter()
    signatures={}
    for label in labels:
        d=U/label
        report_row=report(label)['changes']
        actual=d/'body-switch.jsonl'
        assert not report_row['failures'] and report_row['ok'] and sha(actual)==report_row['sha256']
        signatures[label]=sha(actual)
        counts.update({k:report_row[k]for k in ['groups','multi','directed','outside','expressions','single','steps','supersede','cancel','rgb']})
        for row in lines(actual):
            key=row['group']
            if 'pure'in row:
                assert key not in expected
                expected[key]=row['pure']
                transitions[key]=set()
            if 'old'not in row:continue
            a,b=row['old'],row['new']
            assert row['ids']==[a]*8+[b]
            assert row['rgb']==expected[key][a][:2]+expected[key][b][2:]
            assert (a,b)not in transitions[key]
            transitions[key].add((a,b))
    assert counts['groups']==120 and counts['directed']==862 and counts['multi']==91
    for k,ids in expected.items():assert transitions[k]==set(permutations(ids,2))
    assert sum(len(q)for q in transitions.values())==counts['directed']+counts['outside']
    return dict(inputs=signatures,observations=dict(counts))
if __name__=='__main__':
    action,*labels=sys.argv[1:]
    persist('-'.join(labels)+'-'+action,dict(cuts=cuts,cohort=cohorts,actions=actions)[action](*labels))

