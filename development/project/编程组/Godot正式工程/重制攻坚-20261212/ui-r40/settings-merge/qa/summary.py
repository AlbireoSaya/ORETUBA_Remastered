"""SETTINGS-QA-01 binding of observed behavior, PCK and renderer evidence."""
from pathlib import Path
from run import v, BASE, read, HERE
from PIL import Image

root=v.RUNS
labels={'old02':'choice01','new03':'settings01','legacy01':'settings01','restart01':'settings01',
        'story01':'settings01','reset01':'settings01','final02':'settings02','story02':'settings02'}
pins={s:read(HERE.parent/'release'/(s+'.json')) for s in ('settings01','settings02')}
delta=[k for k,h in pins['settings01']['overlay'].items() if pins['settings02']['overlay'][k]!=h]
assert set(delta)=={'formal/smoke_driver.gd','system/settings.gd'}
out={'changed_since_settings01':delta,'runs':{},'scope':'Actual game on a guarded private Windows desktop. Renderer frames, isolated appdata, dummy audio. No claim of speaker or movie playback. Release 02 rechecks title settings, story settings, labels, search, switches and config. Window modes and resets reuse release 01 evidence.'}
def validate(label,revision):
    base=root/label
    launch,term,result=[read(base/f) for f in ('launch.json','terminal.json','result.json')]
    assert (BASE if revision=='choice01' else pins[revision]['pck'])==term['pck']==launch['pck']
    assert launch['revision']==revision and launch['profile']==str(base/'roaming'/v.seat.PROFILE)
    assert launch['probe']==v.digest(base/'probe.gd') and launch['args'][0]==str(v.HOST/'Wingless.exe')
    assert term['desktop_mode']=='private' and term['desktop_owned'] and term['desktop_closed'] and term['desktop_handle_closed']
    assert term['cleanup_ok'] and term['returncode']==0 and not term['timed_out']
    assert not term['observer_errors'] and not term['launch_error'] and not term['errors']
    assert result['ok'] and result['tests'] and all(result['tests'].values())
    files=[base/(k+'.json') for k in ('launch','terminal','result')]
    pictures={}
    for tag in result['screens']:
        p=base/(tag+'.png')
        with Image.open(p) as image: size=image.size
        pictures[tag]={'sha256':v.digest(p),'size':size}
    if revision!='choice01':
        assert result['frames']>5 and not result['leaks'] and not result['layout'] and not result['focus']
        assert all(not r['failures'] for r in result['values'].values())
        if launch['case']=='fresh':
            assert len(result['search'])==10
            assert all(r[1] and r[2] in (0,2,3) and not r[3] and '/Preferences/' in r[4] for r in result['search'].values())
            if revision=='settings02':
                assert result['smoke_entry'] and len(result['aliases'])==4 and all(result['tests']['alias_'+k] for k in result['aliases'])
                assert all(result['tests'][k] for k in ['title_real_display','title_original','title_video'])
    else:
        assert len(result['np'])==4 and result['np']['voice_enabled']['visible'] and result['back']==dict(old=False,prefs=True)
    return {'pck':launch['pck'],'case':launch['case'],'probe':launch['probe'],'checks':len(result['tests']),'observed_frames':result.get('frames'),
            'screens':pictures,'receipts':{p.name:v.digest(p) for p in files}}
for label,rev in labels.items():
    out['runs'][label]=validate(label,rev)
for src,dest,story in [('old02','story01',True),('old02','story02',True),('old02','legacy01',False),('new03','restart01',False),('legacy01','reset01',False)]:
    rel='formal-saves-cleared/settings.cfg' if story else 'settings.cfg'
    assert read(root/(dest+'-donor')/'seed.json')[str(Path(rel))]==v.digest(root/src/'roaming'/v.seat.PROFILE/'settings.cfg')
v.emit(root/'settings-verified.json',out)
print([(k,v['checks'],v['observed_frames']) for k,v in out['runs'].items()])

