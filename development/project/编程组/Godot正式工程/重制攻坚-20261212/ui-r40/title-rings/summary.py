"""Summarise fixed paired timings with the qualified Windows receipts."""
from deploy import read,v,pub,LABEL,CURRENT,BASE,evidence
from statistics import median

def validate_run(tag,sha):
    folder=v.RUNS/tag
    launch=read(folder/'launch.json')
    result=read(folder/'result.json')
    term=read(folder/'terminal.json')
    assert launch['pck']==term['pck']==sha and result['ok']
    assert term['returncode']==0 and term['cleanup_ok'] and term['desktop_closed']
    assert not term['timed_out'] and not term['errors'] and not term['observer_errors']
    assert launch['probe']==v.digest(folder/'probe.gd')
    return result,launch['probe']

def summary():
    report=evidence()
    report['pack']=CURRENT
    report['motion']=read(v.RUNS/LABEL/'motion.json')
    report['domains']=validate_run('ring11-domains',CURRENT)[0]['events']
    assert [item['disabled'] for item in report['domains']]==[False,True,False]
    runs={'fast09':[],LABEL:[]}
    probes=set()
    for i,label in enumerate(('fast09',LABEL,LABEL,'fast09')):
        r,probe=validate_run('cmp11-'+str(i),CURRENT if label==LABEL else BASE)
        probes.add(probe)
        runs[label].append(r)
    assert len(probes)==1
    report['runs']=runs
    report['medians']={label:{key:median(r[key] for r in cases) for key in ('title','frame','click','ready','poem','wait','peak','first_text')} for label,cases in runs.items()}
    report['installed']=read(v.RUNS/'ring11-installed/assertions.json')
    assert report['installed']['installed']==CURRENT and report['installed']['ok']
    report['active_pack']=pub.facts(v.GAME/v.PACK)
    assert report['active_pack']['sha256']==CURRENT
    report['previous_pack']=pub.facts(v.candidate('fast09')[0])
    v.emit(v.RUNS/LABEL/'acceptance.json',report)
    print(report['medians'])
    print(report['cases']['ring11-natural'])
    print(report['active_pack'],report['previous_pack'])

if __name__=='__main__':summary()
