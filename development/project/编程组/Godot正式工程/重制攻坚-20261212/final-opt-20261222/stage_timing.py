"""Quantify actual overlap by source and by size with the private Windows runner."""
from meter import *

def select():
    rows=[]
    size={pin['source']+':'+pin['scene']:pin['rows'] for pin in load(SRC/'formal_data/image-library/index.json')['scenes']}
    for group,count in [('OT',64),('OTA',40),('OTV',7),('OTR',22),('NP',16)]:
        items=[]
        for i in range(1,5):
            for item in load(QA/'windows'/('cf%02d'%i)/'entries/result.json')['entries']:
                if item['kind']=='bookmark' and item['id'].startswith(group+':'):
                    items.append(item['id'])
        items.sort(key=lambda k:size.get(k,0))
        count=min(count,len(items))
        rows.extend([items[round((len(items)-1)*i/(count-1))]for i in range(count)])
    assert len(set(rows))==len(rows)
    return ','.join(rows)

def patch(tag,active):
    pk,h,_=pck()
    src=pk.parse((GAME/PCK).read_bytes())
    k='formal/unified_picture_store.gd'
    assert k not in excluded(src)
    s=src[k].decode()
    s=edit(s,'var _pass:ScenePass','var _pass:ScenePass\nstatic var bench:Dictionary={}')
    s=edit(s,'\tvar adopted:=false','\tvar adopted:=false\n\tvar cost:=0')
    s=edit(s,'\t\tready=not scratch._scene_rows(pin.source,pin.scene).is_empty()','''		var stamp:=Time.get_ticks_usec()
		ready=not scratch._scene_rows(pin.source,pin.scene).is_empty()
		cost=Time.get_ticks_usec()-stamp''')
    s=edit(s,'\tvar work:=ScenePass.new()','''	bench.rows=pin.rows
	bench.key=key
	bench.begin=Time.get_ticks_usec()
	if OS.get_environment("WFO_ROWS")!="yes":return null
	var work:=ScenePass.new()''')
    s=edit(s,'\tlease.join()','''	bench.needed=Time.get_ticks_usec()-bench.begin
	var tick:=Time.get_ticks_usec()
	lease.join()
	bench.waited=Time.get_ticks_usec()-tick''')
    s=edit(s,'\twork.finish()','''	var tick:=Time.get_ticks_usec()
	work.finish()
	bench.discard=Time.get_ticks_usec()-tick
	bench.cost=work.cost
	bench.adopted=work.adopted''')
    b=s.encode()
    dest=QA/(tag+'.measure.pck')
    safe_write(dest,pk.encode(h,{k:b}))
    t=script_for('journey')
    t=t[:t.index('\tmatch scenario:')]+'\tawait _audit_entries()\n\tfinish()\n\n'+ROUTE
    t=edit(diagnose(t),'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    t=edit(identity(t,False,dest),sha(src[k]),sha(b))
    t=edit(t,'\t\tvar begin:=Time.get_ticks_usec()','''		var owner=load("res://formal/unified_picture_store.gd")
		owner.bench={}
		var begin:=Time.get_ticks_usec()''')
    t=edit(t,'\t\titem.us=Time.get_ticks_usec()-begin','''		item.us=Time.get_ticks_usec()-begin
		item.work=owner.bench''')
    ids=select()
    params={'WFO_MOUNT':'1','STORY_FIRST':'0','STORY_OPTIONS':ids,'STORY_LIMIT':str(len(ids.split(','))),'WFO_ROWS':'yes' if active else 'no'}
    r=run_case(tag,'entries',t.encode(),420,extra=params)
    summary(r)
    assert r['ok'] and len(r['entries'])==len(ids.split(','))
    stats(r)

def stats(r):
    groups=defaultdict(list)
    for x in r['entries']:groups[x['id'].split(':')[0]].append(x)
    for series,entries in groups.items():
        j=[x['work']for x in entries if x.get('work')]
        hits=[v for v in j if v.get('adopted')]
        print(series,len(entries),'jobs',len(j),'used',len(hits),'needed',sum('needed'in v for v in j),
              'cpu/ms',round(sum(v.get('cost',0)for v in j)/1000,1),
              'waste',round(sum(v.get('discard',0)for v in j)/1000,1),
              'hidden',round(sum(max(0,v['cost']-v['waited'])for v in hits)/1000,1),
              'wall', round(sum(x['us']for x in entries)/1000,1))
if __name__=='__main__':patch(sys.argv[1],'--off' not in sys.argv[2:])
