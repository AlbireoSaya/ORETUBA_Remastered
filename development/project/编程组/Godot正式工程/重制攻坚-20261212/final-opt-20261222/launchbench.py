"""Deterministic startup comparisons on the sole release. Trial packs contain only a few scripts."""
from win_probe import *
import runtime

def variant(warm,title,options):
    if 'firstinput' in options and 'func _begin()' not in warm:
        warm=edit(warm,'\t_render_once.call_deferred()','''	# Wait for title_startup to handle input before the first draw request.
	_begin.call_deferred()


func _begin()->void:
	if not is_inside_tree():return
	for i in 4:
		await RenderingServer.frame_post_draw
		if not is_inside_tree():return
	_render_once.call_deferred()''')
    if 'displayonly' in options:
        warm=edit(warm,'["motion/faces/portrait.gdshader","motion/actors/display.gdshader"]','["motion/actors/display.gdshader"]')
    if 'portraitonly' in options:
        warm=edit(warm,'["motion/faces/portrait.gdshader","motion/actors/display.gdshader"]','["motion/faces/portrait.gdshader"]')
    if 'eager' in options:
        title=edit(title,'\t_opening.request_resources()','''	_opening.request_resources()
	if not OS.get_cmdline_user_args().has("--formal-opening-probe=hold-until-handoff") and not OS.get_cmdline_user_args().has("--formal-opening-probe=hold-until-bg01"):
		_request_player()''')
    if 'notice' in options:
        title=edit(title,'\tvar prepared := _opening.poll_resources()','''	var was:Dictionary=_opening._pending.duplicate()
	var prepared := _opening.poll_resources()
	for x in was:
		if not _opening._pending.has(x):print("TRIAL request ",x," ",Time.get_ticks_usec())''')
        title=edit(title,'\t_player_requested = true','\tprint("TRIAL PLAYER ",Time.get_ticks_usec())\n\t_player_requested = true')
        title=edit(title,'\t\t\t_check_empty_slots()','\t\t\tprint("TRIAL WORK ",Time.get_ticks_usec())\n\t\t\t_check_empty_slots()')
        title=edit(title,'\tvar scene := ResourceLoader.load_threaded_get(PLAYER_SCENE)','\tprint("TRIAL TAKEN ",Time.get_ticks_usec())\n\tvar scene := ResourceLoader.load_threaded_get(PLAYER_SCENE)')
    if 'earlyshader'in options:
        warm=edit(warm,'const ACTORS := ','''const MATERIALS:=[preload("res://motion/faces/portrait.gdshader"),preload("res://motion/actors/display.gdshader")]
const ACTORS := ''')
        warm=edit(warm,'''	for name: String in ["motion/faces/portrait.gdshader","motion/actors/display.gdshader"]:
		var program := ResourceLoader.load("res://"+name,"Shader") as Shader''','''	for program:Shader in MATERIALS:
		var name:=program.resource_path.trim_prefix("res://")''')
    if 'actorlate'in options:
        warm=edit(warm,'\tif OS.get_processor_count()>=4', '''	# Wait for the main scene's script loads to return the engine loader.
	_begin_actors.call_deferred()


func _begin_actors()->void:
	if not is_inside_tree():return
	while not is_instance_valid(get_tree().current_scene):
		await get_tree().process_frame
		if not is_inside_tree():return
	if OS.get_processor_count()>=4''')
    if 'actorearly' in options:
        start=warm.index('\tif OS.get_processor_count()>=4')
        end=warm.index('\n\n\nfunc _process',start)
        block=warm[start:end]
        warm=warm[:start]+warm[end:]
        warm=edit(warm,'\tset_process(false)\n\tRenderingServer.frame_post_draw.connect','\tset_process(false)\n'+block+'\n\tRenderingServer.frame_post_draw.connect')
    if 'nofs' in options:
        warm=edit(warm,'\t_render_once.call_deferred()','\tpass')
    if 'delay' in options:
        warm=edit(warm,'\t_render_once.call_deferred()','''	while not is_instance_valid(get_tree().current_scene):
		await get_tree().process_frame
		if not is_inside_tree():return
	_render_once.call_deferred()''')
    if 'pool' in options:
        title=edit(title,'load_threaded_request(PLAYER_SCENE, "PackedScene", false)','load_threaded_request(PLAYER_SCENE, "PackedScene", true)')
    if 'early' in options:
        title=edit(title,'\t_hold_player_for_bg01 = "--formal-opening-probe=hold-until-bg01" in OS.get_cmdline_user_args()',
               '''	_hold_player_for_bg01 = "--formal-opening-probe=hold-until-bg01" in OS.get_cmdline_user_args()
	if not _hold_player_for_bg01 and not _hold_player_for_probe:
		_request_player()''')
    return warm,title

def patch(label,options):
    pk,header,orig=pck()
    release=pk.parse((GAME/PCK).read_bytes())
    k='fast/prepare.gd'
    titlepath='formal/title_startup.gd'
    warm,t=variant(release[k].decode(),release[titlepath].decode(),options)
    # Time the loader calls separately from the draw. Zero release overhead.
    trace=[]
    for n,line in enumerate(warm.splitlines()):
        match=line.lstrip('\t')
        if match.startswith(('var tile','var program','add_child(tile)','if OS.get_processor_count','_pending=ResourceLoader','set_process(_pending)','_finish()','var px','_actors=')):
            trace.append('\t'*(len(line)-len(match))+'print("TRIAL ",Time.get_ticks_usec()," '+str(n)+' '+match[:14].replace('"','')+'")')
        trace.append(line)
    path=QA/(label+'.start.pck')
    safe_write(path,pk.encode(header,{k:('\n'.join(trace)+'\n').encode(),titlepath:t.encode()}))
    return path
def summary(label):
    f=QA/'windows'/label
    r=load(f/'result.json')
    events=[json.loads(l) for l in (f/'events.jsonl').read_bytes().splitlines()]
    prior=next(x['us']for x in events if x['event']=='boot')
    stalls=[]
    for delta in load(f/'frames.json'):
        if delta>92000:stalls.append([round(prior/1e3),round(delta/1e3)])
        prior+=delta
    if not r.get('old'):
        assert r.get('cue_catalog') and r.get('visual_catalog')
    trace=[s[6:] for s in (f/'engine.log').read_text('utf8').splitlines() if s.startswith('TRIAL ')]
    last=[round(t['us']/1e3) for t in events if t['event']=='player']
    print(label,[round(r[k]/1e3)for k in ['drawn','ready','first','chapter_us']],last,'stalls',stalls,trace)
    return {'stalls':stalls,'trace':trace,'player':last}
def run(label,*options):
    assert re.fullmatch('[A-Za-z0-9_-]+',label)
    runtime.run(label,mode='chapter',extra={'probes':patch(label,options).as_posix(),'mount':True},timeout=55)
    row=summary(label)
    assert row['trace'] or 'nofs' in options,'Comparison override was not loaded'
    save_json(QA/'windows'/label/'launch.json',{'flags':options,**row})
if __name__=='__main__':run(*sys.argv[1:])
