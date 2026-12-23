"""Compare both canvas commands at the same live pose, visual materials and draw."""
from profile_motion import *

def test(tag,chapter='ot'):
    assert chapter in ('ot','extra','bench')
    pk,h,_=pck()
    probe=QA/(tag+'.canvas.pck')
    safe_write(probe,pk.encode(h,{'fast/actor_mesh.gd':(HERE/'fast/actor_mesh.gd').read_bytes()}))
    t=story_source(False,False)
    t=edit(t,'\tdata.visits={}','''	if not check(ProjectSettings.load_resource_pack("'''+probe.as_posix()+'''"),"mount mesh"):return
	data.mesh=[]
	data.visits={}''')
    t=edit(t,'\t\tif not await title_back():break','''		if row[0] in ["ot","extra"]:
			await mesh_compare(row[0],57)
		if not await title_back():break''')
    t=t+'\n'+(HERE/'mesh_trial.gdpart').read_text('utf8')
    r=run_case(tag,chapter,t.encode(),240)
    assert len(r['mesh'])==(2 if chapter=='bench' else 1)
    for case in r['mesh']:
        print(case['label'],case['count'],case['positions'],case['compared'],case['diffs'],case['raster'][0],statistics.median(case['old']),case['new'],case['write_us']/max(1,case['updated']))

if __name__=='__main__':test(*sys.argv[1:])
