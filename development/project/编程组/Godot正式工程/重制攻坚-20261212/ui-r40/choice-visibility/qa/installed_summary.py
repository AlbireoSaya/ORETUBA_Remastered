"""Validate the actual no-argument launch lifecycle separately from screenshot availability."""
from installed import v, rel, read, digest
folder=v.RUNS/'c01-installed'
launch=read(folder/'launch.json')
term=read(folder/'terminal.json')
pck,pin=rel.candidate('choice01')
assert digest(v.GAME/v.PACK)==pin==term['pck']==launch['pck']==digest(pck)
assert launch['args']==[str(v.GAME/'Wingless.exe')] and launch['probe'] is None
assert launch['host_override']==digest(v.GAME/'override.cfg')==v.BASE['override.cfg']
assert launch['profile']==str(folder/'roaming'/v.seat.PROFILE)
assert term['desktop_mode']=='private' and term['desktop_owned'] and term['desktop_closed'] and term['desktop_handle_closed']
assert term['cleanup_ok'] and term['returncode']==0 and not term['timed_out']
assert not term['observer_errors'] and not term['launch_error'] and not term['errors']
log=folder/'roaming'/v.seat.PROFILE/'logs/godot.log'
assert str(log)==term['log'] and not any('ERROR' in row for row in log.read_text('utf8').splitlines())
actions=[s['action'] for s in term['stages']]
assert actions==[i[1] for i in launch['actions']]==['snap=ready','click=171,840','snap=quit','key=0x1b','click=171,840','click=950,628']
assert all(s['window']['title']==v.seat.TITLE and s['window']['visible'] for s in term['stages'])
assert len(set(s['window']['hwnd'] for s in term['stages']))==1
assert all(not e['frame']['method'] for e in term['stages'] if e['frame'])
assert not (v.HOST/v.PACK).exists() and not (v.HOST/'r40_probe.gd').exists()
receipt={'launcher_and_exit_ok':True, 'native_window_capture_ok':False,'pck':pin,'exe':digest(v.GAME/'Wingless.exe'),
    'actions':actions,'returncode':term['returncode'],'errors':term['errors'],'desktop_closed':True,'profile_isolated':True,
    'sha256':{p.name:digest(p) for p in [folder/'launch.json',folder/'terminal.json',log,v.RUNS/'scene-verified.json']},
    'capture':'BitBlt returned no frames, so the private runner failed only its capture assertion after successful exit. No visual claim from the uninstrumented run.'}
v.emit(v.RUNS/'installed-summary.json',receipt)
print(receipt)
