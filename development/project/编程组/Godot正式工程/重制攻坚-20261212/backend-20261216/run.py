"""Use an isolated game host. All game execution is through the project private desktop guard."""
from pathlib import Path
from hashlib import sha256
import os,sys,shutil,json,re
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
sys.path.insert(0,str(ROOT/'临时/翼重制攻坚-20261212/display1440-r02'))
import verify_private as v
WORK=ROOT/'临时/翼重制后端-20261216/exec'
GAME=WORK/'host'
def sha(path):return sha256(path.read_bytes()).hexdigest()
def run(rev,case,label):
    assert all(re.fullmatch('[a-zA-Z0-9-]+',name) for name in [rev,case,label])
    if (WORK/(label+'.cancel')).exists():
        raise SystemExit('Stopped before private launch at a requested batch boundary.')
    output=WORK/label
    output.mkdir()
    env={'BACKEND_OUTPUT':str(output),'BACKEND_CASE':case}
    for name,leaf in {'APPDATA':'roaming','LOCALAPPDATA':'local','USERPROFILE':'home','TEMP':'temp','TMP':'temp'}.items():
        folder=output/leaf
        folder.mkdir(exist_ok=True)
        env[name]=str(folder)
    profile=output/'roaming'/v.PROFILE
    profile.mkdir(parents=True)
    if not case.startswith('personal'):
        (profile/'formal-saves-cleared').mkdir()
        selector=profile/'formal-save-mode'
        selector.mkdir()
        identity='formal-save-mode/1\ncleared\n1'
        (selector/'active.a.dat').write_text(identity+'\n'+sha256(identity.encode()).hexdigest()+'\n','utf-8',newline='\n')
    (profile/'content-rating.cfg').write_text('[content]\nall_ages=true\n','utf-8',newline='\n')
    if case in {'legacy','damaged','recover'}:
        donor=WORK/'base03/roaming'/v.PROFILE/'formal-saves-cleared/auto-02.a.save'
        shutil.copyfile(donor,profile/'formal-saves-cleared'/donor.name)
    if case=='recover':
        donor=WORK/'old-damaged/roaming'/v.PROFILE/'formal-saves-cleared/slot-01.a.save'
        shutil.copyfile(donor,profile/'formal-saves-cleared'/donor.name)
    if case in {'personal-j1','personal-align','personal-pose','personal-pulse','personal-quick'}:
        donor=ROOT/'临时/翼重制攻坚-20261212/J1/production/takes/common-003-e4d342b8c1/roaming'/v.PROFILE/'formal-saves/quick-02.a.save'
        (profile/'formal-saves').mkdir()
        shutil.copyfile(donor,profile/'formal-saves'/donor.name)
    os.environ.pop('WINGLESS_FORMAL_TEST_PROFILE',None)
    pck=(ROOT/'临时/翼重制攻坚-20261212/I9/pack/r01' if rev=='base' else WORK/rev)/'Wingless.pck'
    if rev=='base' and not pck.exists():pck=ROOT/'备份/我们没有翅膀 重制版/backend-20261216-I9/Wingless.pck'
    digest=sha(pck)
    assert digest==('d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814' if rev=='base' else json.loads((pck.parent/'delta.json').read_bytes())['pck'])
    import _winapi
    GAME.mkdir(exist_ok=True)
    assert not GAME.is_symlink() and GAME.resolve()==GAME.absolute()
    for name in ['formal_data','np-media','prelude-source']:
        if not (GAME/name).exists():_winapi.CreateJunction(str((v.GAME/name).resolve(strict=True)),str(GAME/name))
        assert (GAME/name).resolve(strict=True)==(v.GAME/name).resolve(strict=True)
    log=output/'game.log'
    headless=case in {'menus','runtime','slots'}
    cmd=[str(GAME/'Wingless.exe'),'--audio-driver','Dummy','--log-file',str(log)]
    if headless:
        module='chapters' if case=='slots' else 'runtime'
        old=HERE.parent/module/('probe_'+case+'.gd')
        marker=f'/翼重制攻坚-20261212/{module}/light/'
        source=old.read_text('utf8')
        assert source.count(marker)==1 and 'extends SceneTree' in source
        source=source.replace(marker,'/翼重制后端-20261216/exec/'+label+'/roaming/Wingless/Candidate-20261212-RC02/')
        guard=r"""	if OS.get_user_data_dir().replace("\\","/").simplify_path()!=OS.get_environment("BACKEND_OUTPUT").replace("\\","/").path_join("roaming/Wingless/Candidate-20261212-RC02").simplify_path() or AudioServer.get_driver_name()!="Dummy" or DisplayServer.get_name()!="headless" or not OS.has_feature("template_release"):
		quit(9)
		return
	print("PRIVATE_CHECK ",OS.get_user_data_dir()," ",AudioServer.get_driver_name())
"""
        pos=source.index('\n',source.index('func _initialize()'))+1
        source=source[:pos]+guard+source[pos:]
        source=(source.replace('extends SceneTree','extends Node').replace('func _initialize()', 'func _ready()')
                .replace('quit(', 'get_tree().quit(').replace('root.add_child(player)', 'get_tree().root.add_child(player)')
                .replace('current_scene=player', 'get_tree().current_scene=player').replace('await process_frame', 'await get_tree().process_frame'))
        source=source.replace('print("PRIVATE_CHECK ",OS.get_user_data_dir()," ",AudioServer.get_driver_name())',
             'FileAccess.open(OS.get_environment("BACKEND_OUTPUT").path_join("headless.txt"),FileAccess.WRITE).store_line("PRIVATE_CHECK "+OS.get_user_data_dir()+" "+AudioServer.get_driver_name())')
        if case=='slots':
            # The third reference case is protected. Verify the rejection and
            # use a fourth, permitted chapter for the full slot round trip.
            source=source.replace('"OT:s04_25b.sob"]','"OT:s04_25a.sob"]')
            before='\tfor i in TARGETS.size():'
            source=source.replace(before,'\tvar protected_id := "OT:s04_25b.sob"\n\tvar denied: Dictionary = player._session.cleared_chapter_selection(protected_id,"cleared")\n\tchecks["protected-refusal"] = player.age_chapter_locked(protected_id) and not player._restore_cleared_chapter(denied,false).get("ok",false)\n'+before,1)
            source=source.replace("checks.size()==21","checks.size()==22")
        for key in ['RESULT','SLOTS']:
            source=source.replace('print("'+key+' ",JSON.stringify(', 'FileAccess.open(OS.get_environment("BACKEND_OUTPUT").path_join("result.txt"),FileAccess.WRITE).store_line("'+key+' "+JSON.stringify(')
        (output/'probe.gd').write_text(source,'utf8',newline='\n')
        cmd.extend(['--headless','--','private-backend'])
    obs=[]
    def observe(stamp):
        assert stamp['desktop_mode']=='private' and stamp['desktop_name'].startswith('d77_private_')
        if not obs:
            obs.extend([w for w in v.BASE['owned_windows'](stamp['desktop_handle'],stamp['pid']) if w['visible'] and w['title']==v.TITLE])
    with v.BASE['SLOT']['heavy_slot']() as seat:
        if not seat:raise RuntimeError('Shared Windows seat unavailable')
        for path in [v.GAME/'Wingless.exe',*v.GAME.glob('*.dll'),v.GAME/'wingless_display_1440.pck',v.GAME/'wingless_display_1440.gd']:
            dest=GAME/path.name
            if not dest.exists():shutil.copyfile(path,dest)
            assert sha(path)==sha(dest) and not path.samefile(dest)
        assert not (GAME/'Wingless.pck').exists()
        os.link(pck,GAME/'Wingless.pck')
        try:
            if headless:
                (GAME/'private_boot.tscn').write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://probe.gd" id="1"]\n[node name="Private" type="Node"]\nscript = ExtResource("1")\n','utf8')
                (GAME/'override.cfg').write_bytes((v.GAME/'override.cfg').read_bytes()+b'\n[application]\nrun/main_scene="res://private_boot.tscn"\n')
                shutil.copyfile(output/'probe.gd',GAME/'probe.gd')
            else:
                (GAME/'override.cfg').write_bytes((v.GAME/'override.cfg').read_bytes()+b'BackendProbe="*res://probe.gd"\n')
                shutil.copyfile(HERE/'probe.gd',GAME/'probe.gd')
            if not headless:shutil.copyfile(HERE/'probe.gd',output/'probe.gd')
            shutil.copyfile(__file__,output/'run.py')
            terminal=v.BASE['LAUNCH']['run_private_observed'](cmd,GAME,env,observer=observe,timeout=65 if case in {"slots","menus"} else 555,poll_interval=.20)
        finally:
            assert (GAME/'Wingless.pck').samefile(pck)
            (GAME/'Wingless.pck').unlink()
    lines=log.read_text('utf8',errors='replace').splitlines() if log.exists() else ['ERROR: missing log']
    if headless and (output/'headless.txt').exists():lines.extend((output/'headless.txt').read_text('utf8').splitlines())
    errors=[ln for ln in lines if 'ERROR' in ln or 'adaptation' in ln]
    terminal.update(case=case,rev=rev,pck=digest,windows=obs,errors=errors,probe=sha(output/'probe.gd'))
    (output/'terminal.json').write_text(json.dumps(terminal,indent=2,ensure_ascii=False),'utf8')
    print(label,terminal['returncode'],terminal['desktop_closed'],terminal['observer_errors'],terminal['launch_error'],errors[:6],flush=True)
    assert terminal['returncode']==0 and terminal['cleanup_ok'] and terminal['desktop_closed'] and not terminal['observer_errors'] and (obs if not headless else any('PRIVATE_CHECK ' in ln and 'Dummy' in ln for ln in lines)) and not errors and sha(pck)==digest
if __name__=='__main__':
    if not __debug__:raise SystemExit('Safety guards require Python assertions.')
    run(*sys.argv[1:])


