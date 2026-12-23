"""No-argument installed lifecycle test. Only the owned private HWND receives messages."""
import argparse, sys
from run import v, candidate, read

def check(label,revision):
    pck,pin=candidate(revision)
    folder=v.RUNS/v.name(label)
    assert not folder.exists() and v.digest(v.GAME/v.PACK)==pin
    actions='12:click=171,840 .9:key=0x1b .85:click=171,840 .85:click=950,628'.split()
    v.private(argparse.Namespace(revision=revision,label=label,actions=actions,installed=True,
        probe=None,case='installed',personal=True,legacy=False,resume=None,timeout=50))
    launch,term=[read(folder/(i+'.json')) for i in ('launch','terminal')]
    assert v.digest(v.GAME/v.PACK)==v.digest(pck)==pin==term['pck']==launch['pck']
    assert launch['args']==[str(v.GAME/'Wingless.exe')] and launch['probe'] is None
    assert launch['host_override']==v.digest(v.GAME/'override.cfg')==v.BASE['override.cfg']
    assert launch['profile']==str(folder/'roaming'/v.seat.PROFILE)
    assert term['desktop_mode']=='private' and term['desktop_owned'] and term['desktop_closed'] and term['desktop_handle_closed']
    assert term['cleanup_ok'] and term['returncode']==0 and not term['timed_out']
    assert not term['observer_errors'] and not term['launch_error'] and not term['errors']
    log=folder/'roaming'/v.seat.PROFILE/'logs/godot.log'
    assert str(log)==term['log'] and not any('ERROR' in row for row in log.read_text('utf8').splitlines())
    events=[s['action'] for s in term['stages']]
    assert events==[i[1] for i in launch['actions']]==['click=171,840','key=0x1b','click=171,840','click=950,628']
    assert all(s['window']['title']==v.seat.TITLE and s['window']['visible'] for s in term['stages'])
    assert len({s['window']['hwnd'] for s in term['stages']})==1
    receipt={'launcher_and_exit_ok':True,'pck':pin,'exe':v.digest(v.GAME/'Wingless.exe'),'actions':events,
        'returncode':term['returncode'],'errors':term['errors'],'desktop_closed':True,'profile_isolated':True,
        'sha256':{p.name:v.digest(p) for p in [folder/'launch.json',folder/'terminal.json',log]},
        'scope':'Launch and normal quit only. Gameplay captures come from same-PCK isolated renderer runs.'}
    v.emit(folder/'verified.json',receipt)
    print(receipt)
if __name__=='__main__':check(*sys.argv[1:])
