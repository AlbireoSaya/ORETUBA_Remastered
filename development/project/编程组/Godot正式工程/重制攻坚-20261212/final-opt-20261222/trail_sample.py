"""Collect isolated, all-ages branch snapshot inputs for differential pool replay.
Only a dedicated fresh QA profile is touched. No changes in the recorded session.
"""
from profile_motion import *
SAMPLE='''
static var recent_inputs:=[]
func _sample_field(name:String,value:Variant)->int:
	var input:=var_to_bytes(value)
	var pool:int=_parts.get_instance_id()
	var before:int=_parts.size()
	var start:=Time.get_ticks_usec()
	var index:int=_parts.intern(value)
	var us:=Time.get_ticks_usec()-start
	recent_inputs.append([pool,name,before,index,_parts.size(),input,us])
	return index
'''
def profile(tag):
    pk,h,base=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    k='formal/navigation_history.gd'
    t=full[k].decode()
    for n in ('runtime','presentation'):
        old=n+'[field] = _parts.intern(value)'
        t=edit(t,old,n+'[field] = _sample_field("'+n+'."+field,value)')
    delta=QA/(tag+'.trace.pck')
    safe_write(delta,pk.encode(h,{k:(t+'\n\n'+SAMPLE).encode()}))
    t=read_old('after01')
    t=edit(t,'\tdata.perf=preload("res://formal/portrait_reuse.gd").profile()','''	var snapshots:Array=load("res://formal/navigation_history.gd").recent_inputs
	var sink:=FileAccess.open(folder.path_join("pool.inputs"),FileAccess.WRITE)
	sink.store_buffer(var_to_bytes(snapshots))
	sink.close()
	data.history=snapshots.size()
	data.cache=load("res://motion/asset_io.gd").stats()''')
    t=identity(t,False,delta)
    r=run_case(tag,'bench',t.encode(),210)
    assert r['all_ages'] and r['ok'] and r['visits']['ot']['restored'] and r['history']>100
    sample=QA/'windows'/tag/'bench/pool.inputs'
    assert sample.stat().st_size<100*2**20
    save_json(sample.with_suffix('.json'),{'count':r['history'],'bytes':sample.stat().st_size,'digest':digest(sample),'pack':digest(GAME/PCK)})
    print(r['history'],sample.stat().st_size,digest(sample))
if __name__=='__main__':profile(*sys.argv[1:])
