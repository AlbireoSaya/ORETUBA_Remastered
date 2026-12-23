"""Follow a real UI restore using an existing isolated all-ages saved position."""
import argparse
import sys
from run import HERE, DONOR, v, seed
from assess import read, digest


def check(revision, prefix, case):
    assert case in ('queued','resume','slot')
    label=v.name(prefix+'-'+case)
    dest=v.RUNS/label
    assert not dest.exists()
    resume=seed(v.name(label+'-seed'),'saved')
    v.private(argparse.Namespace(revision=revision,label=label,actions=[],installed=False,probe='parasol.gd',
             case=case,personal=True,legacy=False,resume=resume,timeout=95))
    data=read(dest/'result.json')
    expected=read(DONOR/'result.json')['frames']['body']
    states=data['states']
    play=data['play']
    print(case,[(p['action'],p['path'].split('/')[-1],p['frame']) for p in play],flush=True)
    checks={'exact_restore':all(states['restored'][k]==expected[k] for k in ('line','content')),
            'returned':states['returned']['visible'] and not states['returned']['playing'],
            'cleaned':not (v.HOST/v.PACK).exists() and not (v.HOST/'r40_probe.gd').exists()}
    if case=='slot':
        checks['slot']=data['slot']=='slot-02' and states['slots']['mode']=='load'
    if case=='queued':
        checks['early']=not states['before'].get('available',False) and states['before']['visible']
    where={'queued':'queued','slot':'load','resume':'continue'}[case]
    checks['single_open']=[p['path'].split('/')[-1] for p in play if p['action']==where]==['Open']
    if case!='slot':
        checks['no_automatic_back']=not any(p['path'].endswith('/Back') for p in play if p['action'] not in ('home','return-accept'))
    report={'case':case,'pck':read(dest/'terminal.json')['pck'],'checks':checks,'ok':all(checks.values()),
            'inputs':{p.name:digest(p) for p in [HERE/'restore.py',dest/'probe.gd',dest/'result.json',dest/'terminal.json']}}
    print(checks,flush=True)
    v.emit(dest/'assertions.json',report)
    return report['ok']


if __name__=='__main__':
    revision,prefix,*cases=sys.argv[1:]
    results=[check(revision,prefix,case) for case in cases]
    raise SystemExit(0 if all(results) else 1)
