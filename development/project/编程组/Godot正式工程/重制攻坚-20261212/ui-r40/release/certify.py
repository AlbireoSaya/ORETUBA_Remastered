"""Reconcile the final 18-case Windows pass against the clean package and visual evidence."""
from pathlib import Path
import argparse, json
from r40paths import HERE, RUNS, TASK, candidate, digest, emit, name
from receipts import read, inspect, endings
from framing import bounds
from matrix import PROBES

CASES='launch menus reading actions options restart gallery routes reopen edskip save load continue legacy prelude preopen anchor cross'.split()

def certify(label,group,replacement,offline,destination):
    folder,pin=candidate(label)
    reports=RUNS/'checks'/name(offline)
    original=read(RUNS/(name(group)+'-matrix.json'))
    assert original['revision']==label and original['pck']==pin
    assert sorted(original['cases'])==sorted(group+'-'+test for test in CASES)
    alternate=read(RUNS/(name(replacement)+'-matrix.json'))
    assert alternate['revision']==label and alternate['pck']==pin and alternate['ok']
    failed=[k for k,v in original['cases'].items() if not v['ok']]
    assert failed==[group+'-launch'] and list(alternate['cases'])==[replacement+'-launch']
    first=read(RUNS/failed[0]/'terminal.json')
    assert first['timed_out'] and first['cleanup_ok'] and first['desktop_closed']
    assert first['pck']==pin and not first['errors'] and first['stages'][-1]['t']<20
    audit=read(reports/'report.json')
    desktop=read(reports/'desktop.json')
    assert desktop['desktop_name']==audit['desktop'] and desktop['returncode']==0 and desktop['cleanup_ok']
    assert audit['revision']==label and audit['counts']['pck']==pin and not audit['problems']
    cases={}
    for test in CASES:
        tag=(replacement if test=='launch' else group)+'-'+test
        finished=inspect(tag,label)
        case=(alternate if test=='launch' else original)['cases'][tag]
        assert case['ok'] and case['terminal']==finished['terminal'] and not finished['warnings'],tag
        if test in PROBES:
            source,scenario,timeout=PROBES[test]
            assert finished['case']==scenario and finished['probe']==digest(TASK/'tests'/source),tag
        elif test!='launch':
            assert finished['probe']==digest(HERE/'frames.gd')
        else:
            term=read(RUNS/tag/'terminal.json')
            assert term['stages'][0]['t']>=23 and finished['noargs']
        if test=='edskip':
            movies=finished['endings']
            assert len({m['hero'] for m in movies if m['photo'] and m['skip']})==7 and len(movies)==8
        cases[tag]=finished
    ending_report=endings(label,['ed04','run3-edsecond'])
    natural=[m for row in ending_report['cases'].values() for m in row['endings'] if not m['skip']]
    assert len(natural)==7
    panel=read(RUNS/(group+'-menus')/'result.json')['frames']
    assert panel['status']['panel']['fits'] and panel['status']['panel']['single_line']
    assert panel['products']['panel']['height']==panel['cleared']['panel']['height']
    prelude=RUNS/(group+'-prelude')
    framing={}
    for stem in ('chapter_picker','first_line','quick_restored'):
        for suffix in ('','_window','_return'):
            path=prelude/(stem+suffix+'.jpg')
            row=bounds(path)
            expect=0 if suffix=='_window' else 240
            assert row['size']==([1280,960] if not expect else [1920,1080])
            assert all(abs(v-expect)<=2 for key in ('top_bounds','frame_bounds') for v in row[key]),row
            framing[path.name]=row
    result={'revision':label,'pck':pin,'cases':cases,'cases_passed':len(cases),
            'screenshots':sum(len(r.get('screenshots',{})) for r in cases.values()),
            'offline':{'location':offline,'hash':digest(reports/'report.json'),'counts':audit['counts']},
            'prelude_framing':framing,'menu_status':[panel[t]['panel'] for t in ('products','status','cleared')],
            'natural_ending_tests_before_cleanup':ending_report,
            'baseline_launch_timeout':{'tag':failed[0],'terminal':digest(RUNS/failed[0]/'terminal.json'),
                'last_action':first['stages'][-1]['t'],'replacement':replacement+'-launch'},
            'reports':{p.name:digest(p) for p in (folder.parent/'delta.json',folder.parent/'inventory.json',
                   folder.parent/'compare.json',HERE/'remove-r01.json',HERE/'成品说明.md')}}
    emit(RUNS/(name(destination)+'-receipts.json'),result)
    print(label,pin,len(cases),'passes',result['screenshots'],'screenshots',len(framing),'prelude viewport checks')
    for tag,row in cases.items():
        print(tag,row.get('checks',row.get('tests','-')),len(row.get('screenshots',{})))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('label','group','replacement','offline','destination'):
        cli.add_argument(key)
    certify(**vars(cli.parse_args()))

