"""Controlled measurements for the current-file readers on expensive OT entrances."""
from meter import *
PICKS='s01_01a s01_02a s01_04a s01_09c1 s02_03g2 s02_03i s02_05d s02_09d2 s03_03c1 s03_05b1 s04_26b s04_26c'
SP='''	if selected.get("gate_policy",{}).get("kind")!="exact_original_dispatch" or selected.get("rendition",{}).get("binding_provider") not in ["r09","exact-source-art-gap-r01"] \\
			or selected.get("rendition",{}).get("operation") not in ["file","replace_rgba"] or selected.has("platform_native_view") or selected.has("cross_name_native_view") or selected.has("solid_source_view"):
		return _pictures.preflight_ot_selection(selected,verified_paths)'''
def measure(tag,*modes):
    pk,h,_=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    k='fast/checks.gd'
    u=full[k].decode()
    cat="formal/presentation_catalog.gd"
    v=full[cat].decode()
    if 'priority' in modes:u=edit(u,'add_task(task.run,false','add_task(task.run,true')
    if 'limit3' in modes:u=edit(u,'const MAX_ACTIVE:=5','const MAX_ACTIVE:=3')
    if 'special' in modes:v=edit(v,'\tif UnifiedPictures.Paint.covered(selected):',SP+'\n\tif UnifiedPictures.Paint.covered(selected):')
    if 'sync' in modes:v=edit(v,'if scope.window.fresh==null:','if false and scope.window.fresh==null:')
    if 'shallow' in modes:u=edit(u,'if _queued.has(path):_take(path)','if _queued.has(path) and WorkerThreadPool.is_task_completed(_queued[path].job):_take(path)')
    u=edit(u,'var hits:=0','''static var runs:=[]
var hits:=0
var requests:=0
var reading:=0
var waited:=0
var aside:=0''')
    u=edit(u,'\tif not _root.is_empty() and is_same(_scope,checked):','''	requests+=1
	var t:=Time.get_ticks_usec()
	if not _root.is_empty() and is_same(_scope,checked):''')
    u=edit(u,'\t\t\thits+=1','''			hits+=1
			waited+=Time.get_ticks_usec()-t''')
    u=edit(u,'\treturn Art.verified(path,row,true)','''	aside+=Time.get_ticks_usec()-t
	t=Time.get_ticks_usec()
	var ok:=Art.verified(path,row,true)
	reading+=Time.get_ticks_usec()-t
	return ok''')
    u=edit(u,'\t_queued.clear()','''	runs.append([_paths.size(),started,requests,hits,waited,aside,reading])
	_queued.clear()''')
    delta=QA/(tag+'.check.pck')
    safe_write(delta,pk.encode(h,{k:u.encode(),cat:v.encode()}))
    t=script_for('journey')
    t=t[:t.index('\tmatch scenario:')]+'\tawait _audit_entries()\n\tfinish()\n\n'+ROUTE
    t=edit(diagnose(t),'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    t=identity(t,False,delta)
    t=edit(t,'\t\titem.us=Time.get_ticks_usec()-begin','''		item.us=Time.get_ticks_usec()-begin
		item.reads=load("res://fast/checks.gd").runs.duplicate(true)
		load("res://fast/checks.gd").runs.clear()
		item.art=load("res://fast/art.gd")._stats.duplicate()''')
    opts=['OT:'+s+'.sob' for s in PICKS.split()]
    r=run_case(tag,'entries',t.encode(),230,extra={'WFO_MOUNT':'1','STORY_FIRST':'0','STORY_OPTIONS':','.join(opts),'STORY_LIMIT':str(len(opts))})
    assert r['ok'] and len(r['entries'])==len(opts)
    info(tag)
def info(tag):
    r=load(QA/'windows'/tag/'entries/result.json')
    values=r['entries']
    matches=[i for i in values if i['reads']]
    print(tag,sum(i['us'] for i in matches if i['entered'])//1000,len(matches),sum(i['us']for i in values)//1000,values[-1]['art']['started'])
    for i in matches:
        q=i['reads'][0]
        print(i['id'][3:-4],int(i['us']/1000),q[:4],[round(t/1e3,1)for t in q[4:]])
if __name__=='__main__':measure(*sys.argv[1:])
