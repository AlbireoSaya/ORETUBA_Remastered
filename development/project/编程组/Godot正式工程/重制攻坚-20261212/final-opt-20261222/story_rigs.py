"""Locate weight misses and trace portrait pixel provenance in a real reading."""
from profile_motion import *

def run(label,case='ot'):
    pk,h,_=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    body='motion/actors/body.gd'
    portrait='formal/portrait_reuse.gd'
    t=edit(full[body].decode(),'func _init(body: Dictionary) -> void:', '''static var bindings:=[]
func _init(body: Dictionary) -> void:
	var watch:=Time.get_ticks_usec()''')
    t=edit(t,'\tif Geometry.fill(self,key):','''	var success:=Geometry.fill(self,key)
	var info:=[key,success,Geometry._directory.has(key),Geometry.stats.duplicate(),_cols,0,0]
	bindings.append(info)
	info[5]=Time.get_ticks_usec()-watch
	if success:''')
    t=edit(t,'\t\t_sampler.setup(self,false)\n\t\treturn','''		_sampler.setup(self,false)
		info[6]=Time.get_ticks_usec()-watch
		return''')
    t=edit(t,'\tGeometry.remember(key,self)','''	info.append(body.duplicate(true))
	Geometry.remember(key,self)
	info[6]=Time.get_ticks_usec()-watch''')
    u=edit(full[portrait].decode(),'static var _live := {}','''static var _live := {}
static var samples:=[]''')
    u=edit(u,'\t\tvar image := FastArt.pixels(tex)','''		var at:=Time.get_ticks_usec()
		var pair:=FastArt.upload_token(tex)
		var p:String=pair[1] if not pair.is_empty() else ""
		var use:bool=FastArt._resident.has(p) and FastArt._resident[p][0].get_instance_id()==pair[2]
		var sample:=[str(tex.get_size()),str(tex.get_class()),p.get_file(),use,tex.get_meta("_fast_sentinel","") if tex.has_meta("_fast_sentinel") else "",0,0]
		samples.append(sample)
		var image := FastArt.pixels(tex)
		sample[5]=Time.get_ticks_usec()-at''')
    u=edit(u,'\t\tpixels[tex] = image','\t\tpixels[tex] = image\n\t\tsample[6]=Time.get_ticks_usec()-at')
    pack=QA/(label+'.focus.pck')
    safe_write(pack,pk.encode(h,{body:t.encode(),portrait:u.encode()}))
    probe=read_old('after01')
    probe=identity(probe,False,pack)
    probe=edit(probe,sha(full[portrait]),sha(u.encode()))
    probe=edit(probe,'\tdata.perf=preload("res://formal/portrait_reuse.gd").profile()', '''	data.backings=load("res://formal/portrait_reuse.gd").samples
	var refs:Array=load("res://motion/actors/body.gd").bindings
	data.bindings=[]
	var unmatched:={}
	for ref:Array in refs:
		data.bindings.append(ref.slice(0,7))
		if ref.size()>7:unmatched[ref[0]]=ref[7]
	if not unmatched.is_empty():
		var f:=FileAccess.open(folder.path_join("unbound.bin"),FileAccess.WRITE)
		f.store_buffer(var_to_bytes(unmatched))
		f.close()''')
    r=run_case(label,case,probe.encode(),230)
    assert r['ok'] and r['all_ages'] and r['visits']['ot']['restored']
    print([(k[:8],s,a,c,h,u)for k,s,a,_,c,h,u in r['bindings']][:23])
    print([(z,x[:12],p[:10],use,a,c)for z,x,p,use,_,a,c in r['backings']][:20])
if __name__=='__main__':run(*sys.argv[1:])
