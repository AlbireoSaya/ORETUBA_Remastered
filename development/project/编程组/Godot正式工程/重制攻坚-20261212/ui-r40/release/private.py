"""Serial r40 native runs on the existing Windows private desktop. No visible fallback."""
import argparse, json, os, shutil, sys, time, _winapi
from r40paths import BASE, ENGINE, GAME, HERE, OLD, PACK, ROOT, RUNS, TASK, candidate, digest, emit, name, sha
sys.path.insert(0, str(ROOT/'临时/翼重制攻坚-20261212/display1440-r02'))
import verify_private as seat

HOST = RUNS/'host'
assert seat.GAME == GAME

def prepare_host():
    HOST.mkdir(exist_ok=True)
    assert HOST.resolve() == HOST and RUNS.resolve() == RUNS
    for key in ['formal_data', 'prelude-source', 'np-media']:
        target = (GAME/key).resolve(strict=True)
        assert target == GAME/key
        if not (HOST/key).exists():
            _winapi.CreateJunction(str(target),str(HOST/key))
        assert (HOST/key).resolve(strict=True) == target
    for key, h in BASE.items():
        if key == PACK or not key.endswith(('.gd','.exe','.dll','.pck','.cfg')):
            continue
        assert digest(GAME/key) == h
        target = HOST/key
        if not target.exists():
            old = OLD/'host'/key
            if key.endswith(('.dll','.exe')) and old.is_file() and digest(old)==h and not old.samefile(GAME/key):
                os.link(old, target)
            else:
                shutil.copyfile(GAME/key,target)
        assert target.resolve()==target and digest(target)==h and not target.samefile(GAME/key)
    assert (HOST/'override.cfg').stat().st_nlink == 1
    assert not (HOST/PACK).exists() and not (HOST/'r40_probe.gd').exists()

def environment(root, args):
    env = {}
    for k, leaf in [('APPDATA','roaming'),('LOCALAPPDATA','local'),('USERPROFILE','home'),('TEMP','temp'),('TMP','temp')]:
        path = root/leaf
        path.mkdir(exist_ok=True)
        env[k] = str(path)
    profile = root/'roaming'/seat.PROFILE
    if args.resume:
        donor = RUNS/name(args.resume)/'roaming'/seat.PROFILE
        assert donor.resolve(strict=True)==donor and all(p.resolve()==p for p in donor.rglob('*'))
        shutil.copytree(donor,profile)
    else:
        profile.mkdir(parents=True)
        active = profile
        if not args.personal:
            active = profile/'formal-saves-cleared'
            active.mkdir()
            selector = profile/'formal-save-mode'
            selector.mkdir()
            identity = 'formal-save-mode/1\ncleared\n1'
            (selector/'active.a.dat').write_text(identity+'\n'+sha(identity.encode())+'\n',encoding='utf8',newline='\n')
        (profile/'content-rating.cfg').write_text('[content]\nall_ages=true\n','utf8')
        if args.legacy:
            assert not args.personal
            donor = OLD/'base03/roaming'/seat.PROFILE/'formal-saves-cleared/auto-02.a.save'
            shutil.copyfile(donor,active/donor.name)
        if not args.probe:
            (active/'settings.cfg').write_text('[audio]\nmaster_volume=0\n[formal_ui]\nmaster_volume=0.0\n','utf8')
    os.environ.pop('WINGLESS_FORMAL_TEST_PROFILE', None)
    return env, profile

def input_event(window, event, output):
    if event == 'close':
        assert seat.BASE['post'](window['hwnd'],16,0,0)
    elif event.startswith('key='):
        seat.key(window['hwnd'],int(event[4:],0))
    elif event.startswith('click='):
        x, y = [int(v) for v in event[6:].split(',')]
        w,h = window['client']
        k = min(w/1440, h/1080)
        seat.click(window['hwnd'], round((w-k*1440)/2+k*x), round((h-k*1080)/2+k*y))
    elif event.startswith('snap='):
        return seat.capture(window,output/(name(event[5:])+'.png'))
    else:
        raise ValueError(event)

def private(args):
    pck, pin = candidate(args.revision)
    output = RUNS/name(args.label)
    output.mkdir()
    env, profile = environment(output, args)
    installed = getattr(args,'installed',False)
    game = GAME if installed else HOST
    assert not installed or (not args.probe and args.revision!='r10')
    command = [str(game/'Wingless.exe')]
    probe = None
    log = profile/'logs/godot.log'
    if args.probe:
        probe = HERE/'frames.gd' if args.probe=='frames' else (TASK/'tests'/args.probe).resolve(strict=True)
        assert (probe==HERE/'frames.gd' or probe.is_relative_to(TASK/'tests')) and probe.suffix=='.gd'
        shutil.copyfile(probe,output/'probe.gd')
        env.update(BACKEND_OUTPUT=str(output),BACKEND_CASE=args.case)
        log = output/'game.log'
        command.extend(['--audio-driver','Dummy','--log-file',str(log)])
    plan = []
    for item in args.actions:
        delay, action = item.split(':',1)
        plan.append((float(delay),action))
    assert 0 < args.timeout <= 900 and (probe or plan)
    events = []
    start = None
    prior = None
    stopped = False
    def observe(stamp):
        nonlocal prior,start,stopped
        assert stamp['desktop_mode']=='private' and stamp['desktop_name'].startswith('d77_private_')
        windows = [w for w in seat.BASE['owned_windows'](stamp['desktop_handle'],stamp['pid'])
                   if w['visible'] and w['title']==seat.TITLE]
        if len(windows)!=1:
            return
        now = time.monotonic()
        w = windows[0]
        if start is None:
            start = prior = now
            emit(output/'window.json',w)
        if not stopped and log.is_file() and now-start>4 and 'Parse Error:' in log.read_text('utf8',errors='replace'):
            stopped = True
            input_event(w,'close',output)
        if args.probe!='frames' and len(events)<len(plan):
            wait,action=plan[len(events)]
            if now-prior>=wait:
                prior=now
                frame=input_event(w,action,output)
                events.append({'t':round(now-start,3),'action':action,'window':w,'frame':frame})

    with seat.BASE['SLOT']['heavy_slot']() as ticket:
        if not ticket:
            raise RuntimeError('Shared Windows seat unavailable')
        if installed:
            assert digest(game/PACK)==pin and all(digest(game/k)==v for k,v in BASE.items()
                                                  if k not in (PACK,'成品说明.md'))
        else:
            prepare_host()
        config = game/'override.cfg'
        cfg = config.read_bytes()
        if not installed:
            os.link(pck,HOST/PACK)
        try:
            if probe:
                shutil.copyfile(output/'probe.gd',HOST/'r40_probe.gd')
                config.write_bytes(cfg+b'\nR40Probe="*res://r40_probe.gd"\n')
            launch = {'args':command, 'profile':str(profile), 'host_override':digest(config),
                      'revision':args.revision, 'pck':pin, 'actions':plan, 'case':args.case, 'resume':args.resume,
                      'probe':digest(output/'probe.gd') if probe else None, 'runner':digest(HERE/'private.py')}
            emit(output/'launch.json',launch)
            terminal=seat.BASE['LAUNCH']['run_private_observed'](command,game,env,observer=observe,
                                                              timeout=args.timeout,poll_interval=.16)
        finally:
            if not installed:
                assert (HOST/PACK).samefile(pck)
                (HOST/PACK).unlink()
            if probe:
                config.write_bytes(cfg)
                (HOST/'r40_probe.gd').unlink(missing_ok=True)
    errors=[]
    if log.is_file():
        lines=log.read_text('utf8',errors='replace').splitlines()
        errors=[ln for ln in lines if 'ERROR' in ln or 'adaptation' in ln or 'SCRIPT ERROR' in ln]
    elif probe:
        errors=['Missing probe log']
    terminal.update(pck=pin,errors=errors,stages=events,log=str(log) if log.is_file() else None)
    emit(output/'terminal.json',terminal)
    print(args.label,pin[:12],terminal['returncode'],terminal['cleanup_ok'],terminal['desktop_closed'],
          terminal['observer_errors'],terminal['launch_error'],errors[:6],len(events),flush=True)
    assert terminal['desktop_owned'] and terminal['desktop_closed'] and terminal['desktop_handle_closed']
    assert terminal['desktop_mode']=='private' and terminal['desktop_name'].startswith('d77_private_')
    assert terminal['cleanup_ok'] and not terminal['observer_errors'] and not terminal['launch_error']
    assert terminal['returncode']==0 and not terminal['timed_out'] and not errors and digest(pck)==pin
    assert start and (args.probe=='frames' or len(events)==len(plan)) and all(r['frame']['method'] for r in events if r['frame'])
    if probe:
        assert json.loads((output/'result.json').read_bytes())['ok'] is True

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('label')
    parser.add_argument('actions',nargs='*',help='since last event, seconds:action, e.g. 5:snap=title .1:close')
    parser.add_argument('--probe',help='GDScript relative to ui-r40/tests')
    parser.add_argument('--case',default='smoke')
    parser.add_argument('--timeout',type=int,default=50)
    parser.add_argument('--personal',action='store_true')
    parser.add_argument('--installed',action='store_true',help='post-publication no-arguments verification only')
    parser.add_argument('--legacy',action='store_true')
    parser.add_argument('--resume',help='copy only isolated test profile from a previous run')
    private(parser.parse_args())
