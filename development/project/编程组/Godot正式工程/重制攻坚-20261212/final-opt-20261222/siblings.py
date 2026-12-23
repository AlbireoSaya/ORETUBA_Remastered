"""Split shared parent reads from independent patch reads. No worker waits on a worker."""
from overlay import edit,read,add
from collections import Counter
import json

def install(new,tables):
    k='fast/art.gd'
    t=new[k].decode()
    groups=Counter(x[6]for x in tables['art'].values()if x[6])
    frequent={key:True for key,n in groups.items()if n>1}
    t=add(t,'const SIBLINGS:='+json.dumps(frequent,separators=(',',':'))+'\nstatic var _spare:=""\n')
    t=edit(t,'\tvar result := _decode(path, row)','''	if row[6]!="":
		var base:=_parent(path,row[6])
		if _running.has(base) and not _resident.has(base):
			_join(base,true)
			_stats["joined_parent"]=_stats.get("joined_parent",0)+1
	var result := _decode(path, row)''')
    t=edit(t,'class DecodeTask extends RefCounted:\n','class DecodeTask extends RefCounted:\n\tvar parent:=""\n')
    t=edit(t,'\ttask.image = _decode(task.path,task.row,task.prepared,task.demand)','''	if not task.parent.is_empty():
		# This is only the patch. Never publish an incomplete image.
		task.demand.patch=_leaf(task.path,task.row,task.demand)
		return
	task.image = _decode(task.path,task.row,task.prepared,task.demand)''')
    t=edit(t,'static func _join(path: String, use: bool) -> void:','static func _join(path:String,use:bool,background:=false)->void:')
    t=edit(t,'\tif use and _packet_workers>1:task.demand.request()','''	if use and _packet_workers>1:task.demand.request()
	if use and not task.parent.is_empty() and _running.has(task.parent):
		_join(task.parent,true)''')
    t=edit(t,'\tif use and result==OK and task.image==null and not task.demand.pending.is_empty():','''	if path==_spare:_spare=""
	if use and result==OK and not task.parent.is_empty():
		if _resident.has(task.parent) and (task.demand.patch!=null or not task.demand.pending.is_empty()):
			if background and task.demand.patch!=null and task.demand.pending.is_empty():
				# Nothing is requesting these pixels yet. Hand a private copy
				# and an already-decoded patch back to an idle worker.
				task.prepared=cached_image(task.parent)
				if task.prepared!=null:
					task.parent=""
					var merge:=WorkerThreadPool.add_task(_work.bind(task),false,"Assemble next picture")
					if merge>=0:
						task.id=merge
						_stats["offscreen"]=_stats.get("offscreen",0)+1
						return
					task.prepared=null
			task.image=_decode(task.path,task.row,null,task.demand)
			if task.image!=null:_stats["paired"]=_stats.get("paired",0)+1
	elif use and result==OK and task.image==null and not task.demand.pending.is_empty():''')
    t=edit(t,'''		if WorkerThreadPool.is_task_completed(_running[path].id):
			_join(path, true)''','''		if not _running.has(path):continue
		var task:DecodeTask=_running[path]
		if not task.parent.is_empty() and _running.has(task.parent) and not WorkerThreadPool.is_task_completed(_running[task.parent].id):continue
		if WorkerThreadPool.is_task_completed(task.id):
			_join(path,true,true)''')
    t=edit(t,'\tif _running.size() >= workers or _budget + cost > ceiling * MIB:','''	# A single extra parent is permitted on a capable local machine.
	# Capture always respects the smaller original in-flight limit.
	if _running.size() >= workers+int(not _spare.is_empty()) or _budget + cost > ceiling * MIB:''')
    t=edit(t,'''		task.prepared = cached_image(_parent(path,row[6]))
		if task.prepared!=null:
			_stats.reused_bases += 1''','''		var base:=_parent(path,row[6])
		task.prepared=cached_image(base)
		if task.prepared!=null:
			_stats.reused_bases += 1
		else:
			var extra:=not _capture and _spare.is_empty() and OS.get_processor_count()>=6
			# Keep both capture slots available to the next visible layers.
			# A stand-alone expression donor is only sampled during a join.
			# Keep its base local to the worker so it cannot evict the active face.
			var transient_donor:bool=not batch and row[8]==2 and cost>=4*MIB
			if not _capture and SIBLINGS.has(row[6]) and not transient_donor and not _running.has(base) and _budget+2*cost<=ceiling*MIB and (_running.size()+2<=workers or extra) and preload("res://fast/pressure.gd").headroom()>384*MIB:
				var prior:=info(base)
				if not prior.is_empty() and prior[6]=="" and prior[1]==row[1] and prior[2]==row[2] and prior[3]==row[3] and warm(base,batch):
					if extra:_spare=base
					_stats["parent_jobs"]=_stats.get("parent_jobs",0)+1
			if _running.has(base):task.parent=base''')
    new[k]=t.encode()
