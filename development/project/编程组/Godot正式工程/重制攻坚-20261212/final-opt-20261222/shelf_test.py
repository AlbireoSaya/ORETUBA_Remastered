"""Time the extra per-title work, including frame continuity and early exits."""
from chapters import *
from profile_motion import identity

WAIT='''	var shelf=game.get_node_or_null("RouteScripts")
	if not check(is_instance_valid(shelf),"worker"):
		finish()
		return
	var start:=Time.get_ticks_usec()
	var pre:=OS.get_static_memory_usage()
	data.trace=[]
	var worst:=0
	var last:=start
	var seen:=""
	while shelf.is_processing() and last-start<11000000:
		var work:String=shelf._work
		if work!=seen:
			seen=work
			data.trace.append([work,last-start])
		if scenario=="quit" and not work.is_empty():
			data.exiting=work
			finish()
			return
		await get_tree().process_frame
		var now:=Time.get_ticks_usec()
		worst=maxi(worst,now-last)
		last=now
	data.worst=worst
	data.elapsed=last-start
	data.bytes=OS.get_static_memory_usage()-pre
	data.resident=shelf._loaded.keys()
	data.finished=shelf._issued.is_empty() and not shelf.is_processing()
	var required:Array=shelf.ROUTES+shelf.STORY_PROGRAMS
	check(data.finished and shelf.ROUTES.size()>=16 and shelf.STORY_PROGRAMS.size()==4 and data.resident.size()==required.size() and data.trace.size()>=8,"resident")
	var seen_classes:={}
	for key:String in required:
		check(not seen_classes.has(key) and key in data.resident,"retained "+key)
		seen_classes[key]=true
	check(game._ui._album==null and not game.has_node("Gallery") and game._prelude_opening==null,"no idle instances")
	for k:String in data.resident:
		check(ResourceLoader.has_cached(k) and is_same(load(k),shelf._loaded[k]),k)
		if shelf.PARENTS.has(k):
			var parent:Script=shelf._loaded[k].get_base_script()
			check(parent!=null and parent.resource_path==shelf.PARENTS[k] and parent.can_instantiate(),"parent "+k)
	armed=true
	await wait_s(.25)
	check(game.all_ages_enabled() and not game._playing and game._overlay==null and game._ui.artwork.is_visible_in_tree(),"title-idle")
	finish()
'''

def test(label,mode='idle'):
    t=script_for('journey')
    a=t.index('func drive()->void:')
    t=t[:t.index('\tawait wait_s(.45)',a)]+WAIT+'\n\n'+t[t.index('func home('):t.index('func opening(')]
    t=edit(diagnose(t),'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    raw=identity(t,False).encode()
    result=run_case(label,mode,raw,70,extra={'WFO_MOUNT':'1'})
    print(label,mode,[(k,result.get(k))for k in ('ok','elapsed','worst','bytes','finished','exiting')],len(result.get('resident',[])))
    if mode=='quit':assert result['exiting']
    else:assert len(result['resident'])>=20 and len(set(result['resident']))==len(result['resident'])
if __name__=='__main__':test(*sys.argv[1:])
