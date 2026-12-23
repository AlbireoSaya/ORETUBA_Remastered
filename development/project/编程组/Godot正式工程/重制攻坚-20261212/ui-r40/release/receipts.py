"""Reconcile a finished Windows pass from disk. Interim progress is never success."""
import argparse, json
from pathlib import Path
from PIL import Image, ImageStat
from r40paths import BASE, GAME, HERE, RUNS, candidate, digest, emit, name, sha
from pck40 import HEROES

def read(file):
    return json.loads(file.read_bytes())

def inspect(tag, revision=None):
    root=RUNS/name(tag)
    assert root.resolve(strict=True)==root
    launch=read(root/'launch.json')
    term=read(root/'terminal.json')
    revision=revision or launch['revision']
    delta=read(RUNS/name(revision)/'delta.json')
    assert launch['revision']==revision and term['pck']==launch['pck']==delta['pck']
    assert term['desktop_mode']=='private' and term['desktop_name'].startswith('d77_private_')
    assert term['desktop_owned'] and term['desktop_handle_closed'] and term['desktop_closed']
    assert term['cleanup_ok'] and not term['observer_errors'] and not term['launch_error']
    assert term['returncode']==0 and not term['timed_out'] and not term['errors']
    assert term['terminal_status']=='exited'
    assert Path(launch['profile'])==root/'roaming/Wingless/Candidate-20261212-RC02'
    assert Path(launch['args'][0]) in {RUNS/'host/Wingless.exe',GAME/'Wingless.exe'}
    log=Path(term['log'])
    assert log.resolve(strict=True)==log and log.is_relative_to(root)
    rows=log.read_text('utf8',errors='replace').splitlines()
    assert not any('ERROR:' in row or 'SCRIPT ERROR' in row for row in rows)
    warnings=[row for row in rows if 'WARNING:' in row]
    record={'revision':revision,'pck':term['pck'],'warnings':warnings,'log':digest(log),
            'terminal':digest(root/'terminal.json'),'launch':digest(root/'launch.json')}
    if (root/'assertions.json').exists():
        assertions=read(root/'assertions.json')
        assert assertions['ok'] and all(record[k]==assertions[k] for k in ('terminal','launch'))
        assert assertions['result']==(digest(root/'result.json') if launch['probe'] else None)
        record['assertions']=digest(root/'assertions.json')
    if not launch['probe']:
        assert 'assertions' in record
        assert len(launch['args'])==1 and launch['host_override']==BASE['override.cfg']
        assert [x['action'] for x in term['stages']]==['click=1296,935','key=0x1b','click=1296,935','click=950,628']
        assert not (root/'result.json').exists() and not (root/'probe.gd').exists()
        record['noargs']=True
        return record
    assert Path(launch['args'][0])==RUNS/'host/Wingless.exe'
    assert launch['args'][1:]==['--audio-driver','Dummy','--log-file',str(root/'game.log')]
    assert launch['probe']==digest(root/'probe.gd')
    result=read(root/'result.json')
    assert result['ok'] is True and not result.get('errors')
    record.update(result=digest(root/'result.json'),probe=launch['probe'],case=launch['case'])
    if launch['case']=='regression':
        assert 'assertions' in record
        assert [e[1] for e in result['events']]==[e[1] for e in launch['actions']]
        assert all(frame['saved']==0 for frame in result['frames'].values())
    for key in ('checks','tests'):
        if key not in result:
            continue
        checks=result[key]
        if isinstance(checks,dict):
            assert checks and all(v is True for v in checks.values()),checks
            record[key]=len(checks)
        else:
            assert checks and all(v['ok'] is True for v in checks)
            record[key]=len(checks)
    frames={}
    for path in sorted(root.iterdir()):
        if path.suffix.lower() not in ('.jpg','.png'):
            continue
        with Image.open(path) as im:
            assert im.width>32 and im.height>32
            im.thumbnail((160,120))
            contrast=max(ImageStat.Stat(im.convert('RGB')).stddev)
            assert contrast>1,(tag,path)
        frames[path.name]=digest(path)
    if 'screens' in result:
        for s in result['screens']:
            assert any(s+ext in frames for ext in ('','.jpg','.png')),(tag,s)
    if 'frames' in result and launch['case']=='regression':
        assert all(k+'.jpg' in frames for k in result['frames'])
    record['screenshots']=frames
    if 'birds' in result:
        assert result['domain']=='cleared' and result['all_ages'] and result['birds']==7 and result['back']
        ed=[]
        for data in result['tests']:
            assert len(data['receipts'])==1
            receipt=data['receipts'][0]
            assert receipt['did_start'] and receipt['released'] and receipt['original_cleanup_completed']
            assert receipt['decoder']=='FFmpegVideoStream' and receipt['texture_submissions']>=3
            assert receipt['state']==('cancelled' if data['skip'] else 'ended')
            assert data['returned']==('shelf' if data['photo'] else 'movies')
            if data['photo']:
                assert data['stamp']=='~ Fin ~'
            if not data['skip']:
                assert data['elapsed']>=data['expected_seconds']*.95 and data['photo']
                assert all(prefix+data['hero']+'.jpg' in frames for prefix in ('still_','playing_'))
            ed.append({**{k:data[k] for k in ('hero','photo','skip','elapsed','expected_seconds','returned')},
                       'state':receipt['state'],'texture_submissions':receipt['texture_submissions']})
        assert len([d for d in ed if not d['photo']])==1
        record['endings']=ed
    return record

def grouped(group):
    matrix=read(RUNS/(name(group)+'-matrix.json'))
    assert matrix['ok']
    rev=matrix['revision']
    cases={}
    for tag,entry in matrix['cases'].items():
        case=inspect(tag,rev)
        assert entry['ok'] and case['terminal']==entry['terminal'] and entry['pck']==matrix['pck']==case['pck']
        cases[tag]=case
    return cases

def endings(current,flags):
    records={tag:inspect(tag) for tag in flags}
    for skip in (True,False):
        people=[d['hero'] for r in records.values() for d in r['endings'] if d['photo'] and d['skip']==skip]
        assert sorted(people)==sorted(HEROES)
    revisions={current,*[r['revision'] for r in records.values()]}
    members=['formal/ui/ending/'+x for x in ('film.gd','library.gd','photo.gd','photo.gdshader','paper.gd')]
    members+=['formal/presentation_movie.gd','gallery/gallery.gd','formal/ui/story_completion.gd']
    hashes={label:{k:v[1] for k,v in read(RUNS/name(label)/'inventory.json').items() if k in members} for label in sorted(revisions)}
    assert all(len({inv[k] for inv in hashes.values()})==1 for k in members[:2]+members[3:4])
    changed={k for k in members if len({inv[k] for inv in hashes.values()})>1}
    return {'cases':records,'modules':hashes,'changed_between_runs':sorted(changed)}

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode',choices=['group','cases','ed'])
    cli.add_argument('report')
    cli.add_argument('items',nargs='+')
    args=cli.parse_args()
    if args.mode=='ed':
        result=endings(args.items[0],args.items[1:])
    elif args.mode=='group':
        result={'cases':{k:v for item in args.items for k,v in grouped(item).items()}}
    else:
        result={'cases':{tag:inspect(tag) for tag in args.items}}
    for tag,row in result['cases'].items():
        print(tag,len(row.get('screenshots',[])),row.get('checks',row.get('tests')),len(row['warnings']))
    emit(RUNS/(name(args.report)+'-receipts.json'),result)

