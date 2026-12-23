"""Read, change progress, go home or exit on the exact autosave submission frame."""
from saves import *
TEST='''var posted:=[]
func heard(receipt:Dictionary)->void:
	posted.append([receipt.get("status"),receipt.get("slot_written",false),Thread.is_main_thread()])


func send_one(key:String)->bool:
	var before:=Time.get_ticks_usec()
	var state:Dictionary=game._write_slot(key,game._bookmark(),{},heard)
	data.calls.append(Time.get_ticks_usec()-before)
	return state.status=="posting" and load("res://formal/progress_domain.gd")._pending_file!=null


func checkpoint()->void:
	var target:="OT:s01_10b.sob"
	var action:=OS.get_environment("STORY_FENCE")
	var domain=load("res://formal/progress_domain.gd")
	data.calls=[]
	if not check(await _to_chapter("OT:s01_02a.sob" if action=="read" else target),"initial"):return
	if action=="read":
		domain.finish_autosave()
		var record:Dictionary=game._read_slot("auto-06")
		if not check(record.get("payload",{}).has("bookmark"),"survived"):return
		if not check(game._restore_slot("auto-06",record),"applied"):return
		await wait_s(.59)
		if not check(_scene()==target and _line() and _step()=="line-250","landed"):return
		if not await mark("read"):return
		await home()
		return
	if not check(await _advance_to(target,"line-250",.65),"anchor"):return
	domain.finish_autosave()
	if not await mark("write"):return
	if not check(game._flush_profile() and game._can_post_checkpoint(),"ordinary"):return
	if action=="late":
		if not check(send_one("auto-04"),"queued"):return
		game._profile_dirty=true
		var record:Dictionary=game._read_slot("auto-04")
		if not check(domain._pending_file==null and game._profile_dirty and posted==[["saved",true,true]] and record.get("payload",{}).has("bookmark"),"dirty"):return
		if not check(game._flush_profile() and not game._profile_dirty,"next-profile"):return
		if not check(send_one("auto-05"),"queued-home"):return
		await home()
		data.counters=domain.saves.duplicate()
		check(domain._pending_file==null and posted.size()==2 and posted.back()==["saved",true,true],"home-safe")
		return
	if not send_one("auto-06"):
		check(false,"quit-job")
		return
	data.before_quit=domain.saves.duplicate()
	data.before_quit.alive=domain._pending_file.is_alive()
	# No yield or explicit join. Player._exit_tree is responsible.
	check(posted.is_empty(),"pending-exit")
'''

def run_fences(tag,action):
    code=script_for('journey')
    source=code[:code.index('\tmatch scenario:')]+'\tawait checkpoint()\n\tfinish()\n\n'
    source+=code[code.index('func home('):code.index('func opening(')]
    source+=code[code.index('func _to_chapter('):code.index('func _log_jump(')]
    source=diagnose(versioned(source+TEST,False))
    def seed(out):
        cleared(out)
        if action=='read':
            old=QA/'windows'/tag/'exit'
            assert load(old/'result.json')['checks']['pending-exit']
            src=old/PROFILE/'formal-saves-cleared'
            files=list(src.glob('auto-06.?.save'))
            assert len(files)==1 and files[0].resolve()==files[0]
            safe_write(out/PROFILE/'formal-saves-cleared'/files[0].name,files[0].read_bytes())
    r=run_case(tag,action,source.encode(),138,seed=seed,extra={'STORY_MODE':'live','STORY_FENCE':action})
    root=QA/'windows'/tag/action/PROFILE/'formal-saves-cleared'
    assert r['ok'] and r['all_ages'] and not list(root.rglob('*.tmp')) and not (root/'.write-lock').exists()
    if action=='exit':
        assert r['before_quit']['alive'] and len(list(root.glob('auto-06.?.save')))==1
    if action=='read':
        previous=load(QA/'windows'/tag/'exit'/'result.json')
        for key in ('position','kind','body','cursor','background','layers','order','audio_keys','bridge_mode'):
            assert previous['cards'][0][key]==r['cards'][0][key],key
    print(action,r['calls'],r.get('before_quit',r.get('counters')),flush=True)
if __name__=='__main__':
    for step in sys.argv[2:] or ('late','exit','read'):run_fences(sys.argv[1],step)
