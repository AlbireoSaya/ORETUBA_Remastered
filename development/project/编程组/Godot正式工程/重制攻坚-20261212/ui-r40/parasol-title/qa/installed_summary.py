"""Tie the two real launches to separately captured, byte-matched renderer frames."""
from run import HERE, v, rel
from assess import digest,read
from PIL import Image

pck,pin=rel.candidate('parasol02')
assert pin==digest(v.GAME/v.PACK)
result={'pck':pin,'exe':digest(v.GAME/'Wingless.exe'),'runs':{},'same_pck_renderer':{},
        'native_window_capture_ok':False,'launcher_and_exit_ok':False,
        'scope':'Screen frames come from the same PCK on the private QA host. The Windows desktop captures do not show gameplay.'}
for label in ('c02-installed','c04-installed'):
    folder=v.RUNS/label
    launch=read(folder/'launch.json')
    terminal=read(folder/'terminal.json')
    assert terminal['pck']==pin==launch['pck'] and terminal['desktop_mode']=='private'
    assert launch['args']==[str(v.GAME/'Wingless.exe')] and launch['probe'] is None
    assert launch['host_override']==digest(v.GAME/'override.cfg')==v.BASE['override.cfg']
    assert launch['profile']==str(folder/'roaming'/v.seat.PROFILE)
    assert terminal['desktop_owned'] and terminal['desktop_closed'] and terminal['desktop_handle_closed']
    assert terminal['cleanup_ok'] and terminal['returncode']==0 and not terminal['timed_out']
    assert not terminal['observer_errors'] and not terminal['launch_error'] and not terminal['errors']
    log=folder/'roaming'/v.seat.PROFILE/'logs/godot.log'
    assert str(log)==terminal['log'] and not any('ERROR' in row for row in log.read_text('utf8').splitlines())
    actions=[s['action'] for s in terminal['stages']]
    assert actions==[item[1] for item in launch['actions']]
    assert actions[1]=='click=171,840' and actions[-1]=='click=950,628'
    assert all(s['window']['title']==v.seat.TITLE for s in terminal['stages'])
    row={'actions':actions,'returncode':terminal['returncode'],'errors':terminal['errors'],
         'sha256':{p.name:digest(p) for p in [folder/'launch.json',folder/'terminal.json',log]}}
    if label=='c02-installed':
        assert not read(folder/'assertions.json')['ok']
        assert digest(folder/'ready.png')==digest(folder/'quit.png')
        with Image.open(folder/'ready.png') as im:colors=im.getcolors(4)
        assert colors and len(colors)==2
        row['capture']={'method':'printwindow','identical_two_colour_placeholders':colors}
    else:
        assert 'key=0x1b' in actions and actions.count('click=171,840')==2
        assert all(not e['frame']['method'] for e in terminal['stages'] if e['frame'])
        row['capture']={'method':'bitblt','result':'No pixels returned. The runner correctly failed the screenshot check after a clean application exit.'}
    result['runs'][label]=row
result['launcher_and_exit_ok']=True
for label in ('c02-cold','c02-saved'):
    folder=v.RUNS/label
    r=read(folder/'assertions.json')
    assert r['ok'] and r['pck']==pin and digest(folder/'title.png')==r['screens']['title.png']
    result['same_pck_renderer'][label]={'assertions':digest(folder/'assertions.json'),'title.png':r['screens']['title.png']}
assert not (v.HOST/v.PACK).exists() and not (v.HOST/'r40_probe.gd').exists()
v.emit(v.RUNS/'installed-summary.json',result)
print(digest(v.RUNS/'installed-summary.json'))
