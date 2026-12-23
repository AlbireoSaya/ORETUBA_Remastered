"""Lookahead hit and miss timings. Record IDs and dimensions, never dialogue."""
from profile_motion import *
SNAP=r'''
var _last_signal:=""
var _sampled:={}
func _next_images()->void:
	var host=game._presentation
	if host._catalog==null:return
	var catalog=host._catalog._pictures
	if catalog==null:return
	var job=host._upcoming
	data.scheduler=[job.hints,job.pages,job.predicted,job.started,job.rejected,job.transfers,job.claimed,job.peak,job.transfer_us,job.worst_us]
	data.loan=[job.borrowed,job.expired,job._bytes]
	var step:=_step()
	var target:Array=_location()
	if target.size()!=3 or target[0]!="OT" or target[1]!="s01_10b.sob":return
	var doc:Dictionary=game._session._scene
	if not data.has("shape"):
		data.shape=[]
		for r:Dictionary in doc.get("steps",[]):
			var site:Variant=r.get("origin",{}).get("site")
			if site is Dictionary:site=site.get("pc",site.get("offset",site.get("coordinate",-1)))
			data.shape.append([r.get("id"),r.get("kind"),r.get("command",""),site])
	var key:String=catalog._scene_key(target[0],target[1])
	if not data.has("pictures") and catalog._ordered_calls.has(key):
		data.pictures=[]
		for r:Array in catalog._ordered_calls[key][0]:
			var row:Dictionary=r[2]
			var parts:=[]
			for part:Dictionary in row.rendition.parts:
				parts.append([str(part.sha256).left(9),part.get("bytes"),part.get("raster_size")])
			data.pictures.append([r[0],row.request.get("asset_key"),row.request.get("role"),parts])
	var art=load("res://fast/art.gd")
	var held:=[]
	var working:=[]
	for path:String in art._resident:held.append(path.get_file().left(9))
	for path:String in art._running:working.append(path.get_file().left(9))
	var status:=[step,catalog._anticipate_at,catalog._ordered_calls.has(key),held,working]
	var signal_id:=str(status)
	if signal_id!=_last_signal:
		_last_signal=signal_id
		data.frames.append([Engine.get_frames_drawn(),Time.get_ticks_usec(),status])
'''
def probe(label):
    t=story_source(False,False)
    t=edit(t,'\tdata.visits={}','\tdata.visits={}\n\tdata.frames=[]')
    t=edit(t,'\tvar live:bool=game._playing and is_safe()','\tvar live:bool=game._playing and is_safe()\n\tif live:_next_images()')
    r=run_case(label,'ot',(t+'\n'+SNAP).encode(),200)
    assert r['ok'] and r['all_ages'] and r['frames'] and r['shape'] and r['pictures']
    print(label,len(r['pictures']),len(r['shape']),len(r['frames']),r['frames'][0],r['art'],r.get("scheduler"))
if __name__=='__main__':probe(*sys.argv[1:])
