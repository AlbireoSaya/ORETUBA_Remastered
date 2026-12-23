"""Check release evidence in an isolated, read-only verification run before atomic replacement."""
from release import HERE, WORK, ROOT, GAME, PACK, OLD, BACKUP, verify, deploy, digest
from suite import CASES, read, terminal, inspect
from batch import engine, private, module, emit, measure, BASE
import json, statistics, sys, traceback
REV='r10'
PIN='41b7e3c45e5ae73dbf40a107d72429b47a6f0e157705a941abbf98257288e569'
FOLDER=WORK/REV
TMP=ROOT/'临时/翼重制后端-20261218'

def assess(out):
    desktop=private()
    assert desktop.startswith('d77_private_')
    core=read(FOLDER/'core.json')
    assert core['sha256']==PIN==digest(FOLDER/PACK)
    assert set(core['passes'])==set(CASES) and core['desktops']==27
    gate=ROOT/read(FOLDER/'receipt-check.json')['where']
    report=read(gate/'report.json')
    assert report['counts']['accepted'] and report['counts']['pck']==PIN
    assert digest(FOLDER/'core.json')==report['core_sha256']
    assert terminal(read(gate/'desktop.json'))==report['desktop']
    api=module(BASE/'verify.py')
    metrics=[]
    starts=[]
    static_frames={}
    for label,res in core['results'].items():
        folder=WORK/label
        result=api.verify(folder,PIN)
        if 'trip' in res:
            result['trip']=measure(api,folder)
            metrics.append(result['trip'])
        assert result==res, label
        if 'music' in res:starts.append(res['music'])
        if 'frame_deltas' in res:static_frames[label]=res['frame_deltas']
    assert len(metrics)==5 and len(starts)>=7 and not any(item['bad_starts'] for item in starts)
    extra=read(FOLDER/'extra.json')
    assert extra['sha256']==PIN and terminal(read(FOLDER/'host-extra/desktop.json'))==extra['desktop']
    assert [res['case'] for res in extra['results'].values()]==['legacy','personal-quick','personal-align','preludes','released']
    for label,res in extra['results'].items():
        assert api.verify(WORK/label,PIN)==res
        static_frames[label]=res['frame_deltas']
    probe=TMP/'mod10'
    term=read(probe/'terminal.json')
    terminal(term)
    assert term['pck']==PIN and term['probe']==digest(probe/'host/probe.gd')
    assert term['launcher']==terminal(read(probe/'outer.json'))
    tests=read(probe/'report.json')
    assert len(tests['pictures'])==9 and all(tests['pictures'].values())
    assert len(tests['audio'])==9 and all(tests['audio'].values())
    assert tests['bad_empty']==[False]*3 and tests['bad_over_good']==[False,1,False,1]
    assert tests['empty_payload']==[False]*3 and tests['post_unlock']==['auto-01','unlocked',True]
    media=read(FOLDER/'assets3/final.json')
    assert not media['problems'] and media['sha256']==PIN and media['counts']['png']==4080
    assert terminal(read(FOLDER/'assets3/desktop.json'))==media['desktop']
    result={}
    for case,pin in [('stock',OLD),(REV,PIN)]:
        folder=TMP/'field'/('visit-'+case)
        actual=api.meta(folder,pin)
        terminal(actual)
        records={it['event']:it for it in api.events(folder)}
        assert 'lock-failed' not in records and records['log']['yes']
        assert records['quick-save']['status']=='saved' and records['quick-load']['status']=='loaded'
        assert records['before-lock']['auto']==records['during-lock']['auto']=={'auto-01':[1,'s01_01a.sob','line-13']}
        assert records['after-release']['auto']==records['stable']['auto']
        assert records['stable']['auto'].get('auto-02')==([1,'s01_02a.sob','line-14'] if pin==PIN else None)
        for event,line in [('returned79',79),('continued95',95),('jump95',95)]:
            m=records[event]
            assert m['whole'] and m['plan']==m['admitted'] and m['plan'] and m['visible'] and m['at']==f's01_02a.sob/line-{line}'
            assert read(folder/(event+'.json'))['background']['asset']['asset_key']==api.BACKDROP
        assert records['continued95']['text']==records['jump95']['text']
        result[case]={'auto':records['stable']['auto'],'ms':records['quick-load']['us']/1000,'sha256':pin,
                      'events':digest(folder/'events.jsonl'),'desktop':actual['desktop_name']}
    assert verify(OLD)[PACK]==digest(BACKUP/PACK)
    emit(out/'evidence.json',{'desktop':desktop,'sha256':PIN,'core':digest(FOLDER/'core.json'),
        'game_runs':len(core['results'])+len(extra['results'])+1, 'extra':digest(FOLDER/'extra.json'),'music':starts,'trips':metrics,'static':static_frames,
        'media':media['counts'],'lock':result,'module_report':digest(probe/'report.json')})

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    action,label=sys.argv[1:3]
    assert label.isalnum() and label.startswith('approval')
    out=FOLDER/label
    if action=='inside':
        try:assess(out)
        except Exception:
            (out/'error.txt').open('x',encoding='utf8').write(traceback.format_exc())
            raise
    elif action=='verify':
        out.mkdir()
        env={}
        for name in ['APPDATA','LOCALAPPDATA','USERPROFILE','TEMP','TMP']:
            path=out/name
            path.mkdir()
            env[name]=str(path)
        rec=engine.BASE['LAUNCH']['run_private_observed']([sys.executable,'-B','-X','utf8',__file__,'inside',label],ROOT,env,timeout=150)
        emit(out/'desktop.json',rec)
        assert terminal(rec)==read(out/'evidence.json')['desktop']
        emit(out/'final-check.json',{'where':inspect(REV,'all')})
        deploy('check',REV,PIN)
    elif action=='publish':
        ev=read(out/'evidence.json')
        assert ev['desktop']==terminal(read(out/'desktop.json')) and ev['sha256']==PIN
        assert ev['core']==digest(FOLDER/'core.json') and ev['extra']==digest(FOLDER/'extra.json')
        folder=ROOT/read(out/'final-check.json')['where']
        scan=read(folder/'report.json')
        assert not scan['problems'] and scan['counts']['pck']==PIN and scan['group']=='all'
        assert scan['desktop']==terminal(read(folder/'desktop.json'))
        deploy('publish',REV,PIN)
    else:
        raise ValueError(action)
