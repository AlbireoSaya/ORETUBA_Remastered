"""Walk every unlocked all-ages album variant using the release viewer."""
from win_probe import *
from statistics import median, quantiles
SWEEP = '''func run_case()->void:
	var seq:=[]
	var n:=0
	var dynamic:=[]
	for group:Dictionary in album._items:
		for v:int in group.variants.size():
			var row:Dictionary=group.variants[v]
			seq.append([group.open_index,v,row.id,row.id in group.motion])
			if row.id in group.motion:dynamic.append(row.id)
	dynamic.sort()
	if not check(dynamic==DYNAMIC and seq.size()==940,"inventory"):return
	album._select(0)
	await settle(6)
	if not check(guarded_view(),"opening"):return
	var viewer=album._viewer
	if viewer._bar.visible:await key(KEY_H)
	data.observed=[]
	data.unchanged=[]
	for slot:Array in seq:
		var start:=Time.get_ticks_usec()
		var id:String=slot[2]
		var live:bool=slot[3]
		viewer._show(slot[0],slot[1])
		var bound:=Time.get_ticks_usec()
		await RenderingServer.frame_post_draw
		var drawn:=Time.get_ticks_usec()
		await settle(3)
		n+=1
		if not guarded_view() or selected().id!=id or viewer._percent.text!="100%" or viewer._capable!=live:
			check(false,"selection-"+str(n))
			return
		var pic:TextureRect=viewer._picture
		var row:=selected()
		if pic.texture.get_size()!=Vector2(row.image.size[0],row.image.size[1]) or viewer._zoom!=1.0 or viewer._pan!=Vector2.ZERO:
			check(false,"size-"+str(n))
			return
		var program:=""
		if live:
			var service=bridge.get_node("events")
			var m:int=pic.get_instance_id()
			var layer=pic.get_node_or_null("MotionEvent")
			if viewer._motion_mode()!="playing" or service._live.size()!=1 or not service._live.has(m) or not service._same(service._live[m].entry,service._links.gallery[id]) or not is_instance_valid(layer) or not layer._mesh.is_visible_in_tree() or layer._mesh.texture!=pic.texture:
				check(false,"binding-"+str(n)+"-"+viewer._motion_mode())
				return
			program=layer._mat.shader.resource_path
			var a:=snap("")
			await wait_s(.17)
			await settle(2)
			if a=="" or not guarded_view() or viewer._motion_mode()!="playing":
				check(false,"motion-"+str(n))
				return
			if snap("")==a:
				var varied:=false
				for sample:int in 18:
					await wait_s(.29)
					var sample_sha:=snap("")
					if not sample_sha.is_empty() and sample_sha!=a:
						varied=true
						break
				if not varied:data.unchanged.append(id)
		elif viewer._motion_mode()!="still" or not quiet():
			check(false,"residue-"+str(n))
			return
		data.observed.append([id,live,bound-start,drawn-start,program])
		if n%35==0:
			data.art=preload("res://fast/art.gd")._stats.duplicate()
			report()
	if not check(data.observed.size()==940,"all-visited"):return
	await key(KEY_ESCAPE)
	if not check(quiet(),"unbound"):return
	check(await home(),"return")
'''
def summarise(data):
    for category in (False,True):
        seen=[r for r in data['observed'] if r[1]==category]
        if not seen:continue
        def timings(i):
            ms=sorted(r[i]/1000 for r in seen)
            return [round(ms[int(len(ms)*q)-1],3) for q in (.5,.95,.99,1)]
        print(len(seen),'dynamic' if category else 'still','bind',timings(2),'first draw',timings(3))
    print('frame checks pending',len(data['unchanged']),data.get('art'))
def sweep(label,first=False,base=False):
    script=original_gallery().split('func run_case()->void:',1)[0]+SWEEP
    if base:
        from profile_motion import identity
        script=script.split('func check_static(',1)[0]+SWEEP
        script=script.replace('preload("res://fast/art.gd")._stats.duplicate()','{}')
        assert 'preload(' not in script and 'fast/' not in script
        script=identity(script,True)
    if first:
        script=edit(script,'for slot:Array in seq:','for slot:Array in seq.slice(0,3):')
        script=edit(script,'data.observed.size()==940','data.observed.size()==3')
    r=run_case(label,'all',script.encode(),805,base=base)
    summarise(r)
    if not first:
        assert len(r['observed'])==940 and sum(row[1] for row in r['observed'])==206
        assert not r['unchanged']
if __name__=='__main__':sweep(sys.argv[1],'--first' in sys.argv,'--base' in sys.argv)
