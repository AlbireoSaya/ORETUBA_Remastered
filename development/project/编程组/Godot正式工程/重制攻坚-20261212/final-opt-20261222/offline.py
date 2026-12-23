"""Run a data-only test under the production template on the single E: installation."""
from runtime import *
from overlay import read

def code(mode):
    template=read("probe.gd")
    code="extends Node\n"+template[template.index('var output'):template.index('func _initialize')]
    code+=template[template.index('func _check'):template.index('func _run')]
    code+=template[template.index('func _end'):template.index('func _audio')].replace('\n\tquit(','\n\tget_tree().quit(')
    code+='''func _ready()->void:
	_measure.call_deferred()


func _measure()->void:
	get_tree().create_timer(1.0).timeout.connect(func()->void:get_tree().quit(83))
	setup=JSON.parse_string(FileAccess.get_file_as_string(output.path_join("fixture.json")))
	result={"mode":mode,"version":setup.pack,"release":OS.has_feature("template_release")}
	if not _check(OS.has_feature("template_release") and not OS.has_feature("editor"),"production"):
		_end()
		return
	data=load("res://fast/data.gd")
	art=load("res://fast/art.gd")
'''
    if mode in ('program','programcheck'):
        code+='\t_programs()\n\t_end()\n\n'+read('program_probe.gdpart')
    elif mode=='sidecheck':
        code+='\t_reviews()\n\t_end()\n\n'+read('reviewcheck.gdpart')
    elif mode=='stagecheck':
        code+='\t_stage_review()\n\t_end()\n\n'+read('stagecheck.gdpart')
    elif mode=='slots':
        code+='\t_save_rows()\n\t_end()\n\n'+read('slots.gdpart')+'\n\n'+read("rank_trials.gdpart")
    elif mode=='writer':
        code+='\t_automatic()\n\t_end()\n\n'+read('automatic_trials.gdpart')
    elif mode=='riff':
        code+='\t_bench_wave()\n\t_end()\n\n'+read('wave_bench.gdpart')
    elif mode=='songs':
        code+='\t_bench_songs()\n\t_end()\n\n'+read('songs.gdpart')
    elif mode=='entrance':
        code+='\t_prepare_sessions()\n\t_end()\n\n'+read('entrance_trials.gdpart')
    elif mode=='look':
        code+='\t_look()\n\t_end()\n\n'+read('look.gdpart')
    elif mode=='library':
        code+='\t_library_trial()\n\t_end()\n\n'+read('library_trials.gdpart')
    elif mode=='arrivals':
        code+='\t_arrivals()\n\t_end()\n\n'+read('arrival_trials.gdpart')
    elif mode in ('rulesource','rulecheck'):
        code+='\t_first_rules()\n\t_end()\n\n'+read('source_trials.gdpart')
    elif mode=='npgraph':
        code+='\t_graph()\n\t_end()\n\n'+read('graphcheck.gdpart')
    elif mode in ('menubuild','menucheck'):
        code+='\t_menus()\n\t_end()\n\n'+read('menucheck.gdpart')
    else:raise ValueError(mode)
    return code.encode()
def evaluate(mode,label):
    assert re.fullmatch('[a-zA-Z0-9_-]+',label)
    folder=QA/'runs'/label
    env=environment(folder)
    env.pop('WINGLESS_FORMAL_TEST_PROFILE',None)
    env.update(WFO_OUT=folder.as_posix(),WFO_QA=QA.as_posix(),WFO_MODE=mode)
    pin=digest(GAME/PCK)
    assert pin==json.loads((QA/'assembly.json').read_bytes())['pack']
    raw=code(mode)
    meta={'src':SRC.as_posix(),'game':GAME.as_posix(),'pack':pin,'script':sha(raw)}
    if mode=='slots':
        original=TEMP/'base/formal/player_storage.gd'
        assert original.read_bytes()==pck()[2]['formal/player_storage.gd']
        meta.update(legacy=original.as_posix(),legacy_sha=digest(original))
    save_json(folder/'fixture.json',meta)
    safe_write(folder/'probe.gd',raw)
    cmd=[str(GAME/'Wingless.exe'),'--headless','--audio-driver','Dummy','--quit-after','12','--log-file',(folder/'engine.log').as_posix()]
    with seat(),observe_boot(raw,mount='offline'):
        ok=private(cmd,folder,env,timeout=420)
    issues=errors(folder)
    r=json.loads((folder/'result.json').read_bytes())if (folder/'result.json').is_file()else {}
    print(label,ok,len(issues),str(r)[:815],flush=True)
    if not ok or issues:
        print((folder/'engine.log').read_text('utf8',errors='replace')[-950:])
    assert ok and r.get("ok") and r['release'] and not issues
    return r
if __name__=='__main__': evaluate(*sys.argv[1:])
