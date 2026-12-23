"""Measure restore work separately from equal, simulated confirmation dwell.
Entry validation, actual captures and callbacks are identical in both runs.
"""
from chapters import *
from entry_compare import normalized,events,stats

def run_wait(name,select,dwell='180',edition='live'):
    ms=int(dwell)
    assert 0<=ms<=1000 and edition in ('prior','live','cancel','skip')
    t=script(False)
    enabled=edition!='prior'
    if enabled:
        # Explicit baseline overlay skips the optional hint only, never the
        # chapter confirmation itself or the formal restore.
        setup='''		var ticket=nav._arrival
		if not data.has("arrivals"):
			data.arrivals={}
		var before:Dictionary=ticket.counts.duplicate()
'''
        target='\t\tnav._choose_slot(card)\n'
        if edition=='skip':
            setup+='''		var directory:String=nav._arrival_root
		nav._arrival_root=""
'''
        t=edit(t,target,setup+target+('\t\tnav._arrival_root=directory\n' if edition=='skip' else ''))
    steps=''
    if edition=='cancel':
        steps+='''		var location:=_location()
		var stamp:Dictionary=game._session.profile().duplicate(true)
		var chosen:int=ticket.counts.picked
		nav.cancel_confirmation()
		if not check(not nav.has_confirmation() and not ticket._committed and ticket._jobs.is_empty() and nav._pending_chapter=="" and ticket.counts.picked==chosen and _location()==location and stamp==game._session.profile(),"no change "+str(ordinal)):return
		nav._choose_slot(card)
		if not check(nav.has_confirmation() and nav._pending_chapter==id,"ask again "+str(ordinal)):return
'''
    if ms:steps+='\t\tawait wait_s('+str(ms/1000)+')\n'
    if enabled:
        steps+='''		var arrived={}
		for file:String in ticket._jobs:
			if WorkerThreadPool.is_task_completed(ticket._jobs[file].id):arrived[file]=true
		if not check(not ticket._committed and not ticket._offer and ticket.counts.picked==before.picked,"not admitted "+str(ordinal)):return
'''
        t=edit(t,'\t\tobservation={}\n','''		data.arrivals[id]=[ticket.counts.started-before.started,ticket.counts.picked-before.picked,ticket.counts.completed-before.completed,arrived.size(),ticket.counts.peak,ticket.counts.dropped-before.dropped]
		if not check(not ticket._committed and ticket._jobs.is_empty() and ticket._offer==null,"released "+str(ordinal)):return
		observation={}
''')
    t=edit(t,'\t\tnav._begin_restore()','''		data.request_ready=Time.get_ticks_usec()
'''+steps+'''\t\tnav._begin_restore()''')
    t=edit(t,'\t\tvar card:Dictionary=nav._catalog_slot(id)','''		var card:Dictionary=nav._catalog_slot(id)
		if not data.has("prompt"):data.prompt={}
		data.prompt[id]=Time.get_ticks_usec()''')
    t=edit(t,'\t\tdata.request_ready=Time.get_ticks_usec()','\t\tdata.prompt[id]=Time.get_ticks_usec()-int(data.prompt[id])')
    opts={'STORY_MODE':'live','STORY_FIRST':'0','STORY_OPTIONS':select,'STORY_LIMIT':str(len(select.split(','))),'STORY_SETTLE':'18000'}
    r=run_case(name,'entries',t.encode(),601,extra=opts)
    assert not r['reject'] and len(r['entries'])==len(select.split(',')) and r['all_ages']
    print(name,'request',stats(r['entries'])['request'],'prompt',round(max(r['prompt'].values())/1000,3))
    if enabled:
        rows=[sum(x) for x in zip(*r['arrivals'].values())]
        assert rows[0]==rows[1]+rows[5]
        if edition=='skip':assert not rows[0]
        print('jobs',rows[:4],'peak',max(q[4] for q in r['arrivals'].values()),'discard',rows[5])
    return r

def compare(a,b):
    x,y=[load(QA/'windows'/name/'entries/result.json')for name in (a,b)]
    assert x['catalog']==y['catalog'] and x['ok'] and y['ok']
    pairs=[]
    for i,j in zip(x['entries'],y['entries'],strict=True):
        assert normalized(i)==normalized(j) and all(events(i,k)==events(j,k)for k in ('procedures','completions')),i['id']
        pairs.append((round((i['us']-j['us'])/1000,1),i['id'],round(i['us']/1000,1),round(j['us']/1000,1),y['arrivals'][i['id']][:4]))
    print(a,b,'same state',len(pairs),'improved',sum(int(p[0]>0)for p in pairs),[stats(v['entries'])['request'] for v in [x,y]])
    print('top',sorted(pairs,reverse=True)[:5],'other',sorted(pairs)[:5])
if __name__=='__main__':
    if sys.argv[1]=='compare':compare(*sys.argv[2:])
    else:run_wait(*sys.argv[1:])
