"""Windows private desktop comparison with the original release, no persistent profile."""
from host import *
import argparse
from deploy import managed,idle
from integrate import override

# Load the real title scene *after* mounting comparison data. Godot can parse
# the main scene before an autoload enters the tree and keep that first script.
# This tiny, inert scene is private to measurements, never part of a release.
GATE=b'[gd_scene format=3]\n\n[node name="LaunchMount" type="Node"]\n'
TRIGGER=b'''
func _ready() -> void:
	_start_after_mount.call_deferred()

func _start_after_mount()->void:
	var shell:=get_tree().current_scene
	if shell==null or shell.name!="LaunchMount":
		push_error("Expected the private startup scene")
		get_tree().quit(90)
		return
	if get_tree().change_scene_to_file("res://formal/title_startup.tscn")!=OK:
		get_tree().quit(91)
'''

@contextlib.contextmanager
def observe_boot(script=None,mount=False):
    idle()
    file=GAME/'private_probe.gd'
    config=override()
    assert (GAME/'override.cfg').read_bytes()==config and not file.exists()
    raw=(HERE/'runtime.gd').read_bytes() if script is None else script
    gate=GAME/'private_mount.tscn'
    assert not gate.exists()
    active=config.replace(b'[autoload]\n',b'[autoload]\nPrivateProfileProbe="*res://private_probe.gd"\n')
    if mount:
        if mount != 'offline':
            assert b'func _ready()' not in raw
            raw+=TRIGGER
        active+=b'\n[application]\nrun/main_scene="res://private_mount.tscn"\n'
    safe_write(file,raw)
    assert file.resolve()==file
    try:
        if mount:safe_write(gate,GATE)
        managed('override.cfg',active)
        yield
    finally:
        managed('override.cfg',config)
        assert file.resolve()==file and file.stat().st_nlink==1 and digest(file)==sha(raw)
        file.unlink()
        if mount and gate.exists():
            assert gate.resolve()==gate and gate.stat().st_nlink==1 and digest(gate)==sha(GATE)
            gate.unlink()
def run(label,base=False,mode='basic',chapter='OT:s01_08b.sob',extra=None,seed=None,timeout=175):
    assert re.fullmatch('[A-Za-z0-9_-]+',label)
    folder=QA/'windows'/label
    env=environment(folder)
    env.pop('WINGLESS_FORMAL_TEST_PROFILE',None)
    target=SRC if base else GAME
    data={'mode':mode,'baseline':base,'chapter':chapter,'game':target.as_posix(),'test':extra or {},'pck':digest(target/PCK)}
    if not (extra or {}).get('probes'):
        names=['formal/unified_picture_store.gd','formal/presentation.gd','formal/vendor/execution_store.gd','formal/portrait_reuse.gd']
        pins=json.loads((QA/'assembly.json').read_bytes())['inputs']
        data['identities']={n:digest(TEMP/'base'/n) if base else pins[n] for n in names}
    if seed:seed(folder)
    save_json(folder/'test.json',data)
    safe_write(folder/'runtime.gd',(HERE/'runtime.gd').read_bytes())
    cmd=[str(GAME/'Wingless.exe'),'--audio-driver','Dummy','--rendering-driver','opengl3','--log-file',(folder/'engine.log').as_posix(),
         '--disable-vsync','--max-fps','120']
    if base:
        cmd.extend(['--','--formal-data-root='+(SRC/'formal_data').as_posix(),'--np-r10-media-root='+(SRC/'np-media').as_posix()])
    stats={'peak':0,'samples':0}
    def observe(s):
        try:
            p=psutil.Process(s['pid'])
            stats['peak']=max(stats['peak'],p.memory_info().rss)
            stats['samples']+=1
        except psutil.NoSuchProcess:pass
    with seat(),observe_boot(mount=bool(base or (extra or {}).get('mount'))):ok=private(cmd,folder,env,timeout=timeout,observe=observe)
    save_json(folder/'monitor.json',stats)
    issues=errors(folder)
    rep=json.loads((folder/'result.json').read_bytes()) if (folder/'result.json').exists() else {}
    print(label,ok,stats,str(issues)[:350],str(rep)[:620],flush=True)
    if not ok or not rep:
        print((folder/'engine.log').read_text('utf8',errors='replace')[-925:])
    assert ok and not issues and rep.get('ok')==True
    return rep
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('label')
    p.add_argument('--base',action='store_true')
    p.add_argument('--mode',default='basic')
    p.add_argument('--chapter',default='OT:s01_08b.sob')
    run(**vars(p.parse_args()))
