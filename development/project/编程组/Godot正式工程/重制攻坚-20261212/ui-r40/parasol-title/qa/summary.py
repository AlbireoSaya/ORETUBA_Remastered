"""Bind independent desktop receipts and the default vs quiet mixer comparison."""
import json
import sys
from pathlib import Path
from assess import digest,read
from run import HERE, v, rel


def collect(revision, prefix):
    path,pin=rel.candidate(revision)
    root=v.RUNS
    out={'revision':revision,'sha256':pin,'checks':{},'cases':{},'probes':{},
         'tools':{p.name:digest(p) for p in HERE.glob('*.py')}}
    for case in ('cold','saved','queued','menus','audio','start','slot','early','muted','quiet','nohover'):
        folder=root/v.name(prefix+'-'+case)
        launch=read(folder/'launch.json')
        terminal=read(folder/'terminal.json')
        states=read(folder/'result.json')
        assertions=read(folder/'assertions.json')
        assert pin==terminal['pck']==launch['pck']==assertions['pck']
        assert terminal['desktop_mode']=='private' and terminal['desktop_name'].startswith('d77_private_')
        assert terminal['desktop_closed'] and terminal['cleanup_ok'] and terminal['desktop_handle_closed']
        assert not terminal['observer_errors'] and not terminal['errors'] and not terminal['timed_out']
        assert terminal['returncode']==0 and not terminal['launch_error'] and terminal['desktop_owned']
        assert launch['profile']==str(folder/'roaming'/v.seat.PROFILE) and launch['args'][1:3]==['--audio-driver','Dummy']
        assert states['ok'] and states['audio']=='Dummy'
        assert digest(folder/'probe.gd')==launch['probe']
        assert assertions['ok'] and all(assertions['checks'].values())
        out['cases'][case]={'ok':True,'checks':len(assertions['checks']),
                            'sha256':{p:digest(folder/p) for p in ('launch.json','result.json','terminal.json','game.log','assertions.json')},
                            'signals':[(p['action'],p['cue']) for p in states['signals']]}
        out['probes'].setdefault(launch['probe'],[]).append(case)
    assert len(out['probes'])==1 and digest(HERE/'tests/parasol.gd') in out['probes']
    def metrics(case):return read(root/(prefix+'-'+case)/'assertions.json')
    for case in ('cold','saved'):
        out[case]=metrics(case)['visual']
    base,quiet,muted,hover=[metrics(k)['audio'] for k in ('audio','quiet','muted','nohover')]
    ratios={k:round(quiet['windows'][k]['peak']/base['windows'][k]['peak'],6) for k in base['events']}
    out['mix']={'bus':'Master','stage':'AudioEffectCapture at Master before the Master fader',
                'master_db':base['master_db'],'ui_db':base['ui_db'],'quiet_ui_db':quiet['ui_db'],
                'ratios':ratios,'wav':base['wav'],'rate':base['rate'],'frames':base['mix']['frames'],
                'default_peaks':{k:a['peak'] for k,a in base['windows'].items()},
                'operation_off_peak':max(a['peak'] for a in muted['windows'].values()),
                'hover_off_events':hover['events']}
    out['checks']={'reduced_volume':all(abs(r-.25)<.005 for r in ratios.values()),
        'operation_off':not muted['events'] and out['mix']['operation_off_peak']==0,
        'hover_off':len(hover['events'])==6 and all(t!=['Touch'] for t in hover['events'].values()),
        'no_dropped_samples':all(a['mix']['discarded']==0 for a in (base,quiet,muted,hover))}
    out['ok']=all(out['checks'].values())
    assert out['ok']
    out['candidate_unchanged']=digest(path)==pin
    assert out['candidate_unchanged']
    assert not (v.HOST/v.PACK).exists() and not (v.HOST/'r40_probe.gd').exists()
    assert v.digest(v.HOST/'override.cfg')==v.BASE['override.cfg']
    v.emit(root/(prefix+'-summary.json'),out)
    print(json.dumps({'pck':pin,'cases':list(out['cases']),'mix':out['mix'],'checks':out['checks']},ensure_ascii=False))


if __name__=='__main__':collect(*sys.argv[1:])
