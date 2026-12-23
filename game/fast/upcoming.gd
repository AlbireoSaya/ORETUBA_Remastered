extends RefCounted
## Advance only the image reads. The story cursor, requests, permissions and
## visible textures remain under the normal presentation and session owners.
const Art:=preload("res://fast/art.gd")
const Pressure:=preload("res://fast/pressure.gd")
const MIB:=1048576
var _index:RefCounted
var _read:RefCounted
var _private:RefCounted
var _key:=""
var _sites:PackedInt64Array
var _last:PackedInt64Array
var _cursor:=0
var _start:=-1
var hints:=0
var pages:=0
var started:=0
var rejected:=0
var predicted:=0
var _failure:=""
var _transfers:={}
var _standby:={}
var _bytes:=0
var _after:=0
var transfers:=0
var claimed:=0
var peak:=0
var transfer_us:=0
var worst_us:=0
var _last_frame:=-1
var borrowed:=0
var expired:=0
var _check_frame:=0

func _find(store,steps:Array,id:String)->int:
	if is_same(store._indexed_steps,steps) and store._indexed_count==steps.size():
		var found:int=store._step_positions.get(id,-1)
		if found>=0 and found<steps.size() and steps[found] is Dictionary and steps[found].get("id")==id:return found
	# Never replace the store's own index just to make a prediction.
	if _cursor>=0 and _cursor<steps.size():
		for i in range(_cursor,mini(steps.size(),_cursor+32)):
			if steps[i] is Dictionary and steps[i].get("id")==id:return i
	for i in mini(steps.size(),8192):
		if steps[i] is Dictionary and steps[i].get("id")==id:return i
	return -1


func _look(player,ref:Dictionary,steps:Array,here:int)->PackedInt64Array:
	var upcoming:=PackedInt64Array()
	for i in range(here+1,mini(here+17,steps.size())):
		if not steps[i] is Dictionary:break
		var step:Dictionary=steps[i]
		if step.get("kind") not in ["line","action"] or not step.get("id") is String:break
		if player.age_reference_locked({"source":"OT","scene":ref.scene,"step":step.id}):break
		if step.get("kind")=="line":continue
		if not step.get("command") is String:break
		var command:String=step.command
		if command.begins_with("flow.") or command.begins_with("menu.") or command.begins_with("choice."):break
		if command!="ot.stage_approx":continue
		if not step.get("origin") is Dictionary:continue
		var site:Variant=step.origin.get("site")
		if not site is Dictionary or typeof(site.get("offset")) not in [TYPE_INT,TYPE_FLOAT]:continue
		var offset:=int(site.offset)
		if offset<1 or offset!=site.offset or step.id!="ot-approx:%s:%d"%[ref.scene,offset]:continue
		upcoming.append(offset)
	return upcoming


func line(player,catalog,ref:Dictionary)->void:
	if catalog==null or not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count()<4:return
	if ref.get("source")!="OT" or not ref.get("scene") is String or not ref.get("step") is String or not ref.step.begins_with("line-"):
		if _index!=null:close()
		return
	var session=player._session
	var scene:Dictionary=session._scene
	if scene.get("source")!="OT" or scene.get("scene")!=ref.scene or not scene.get("steps") is Array:return
	var steps:Array=scene.steps
	var here:=_find(session._store,steps,ref.step)
	if here<0 or steps[here].get("kind")!="line":return
	_cursor=here
	var upcoming:=_look(player,ref,steps,here)
	var source=catalog._pictures
	if source==null:return
	var key:String=source._scene_key("OT",ref.scene)
	if _key!=key or _index!=source:
		if _index!=null:close()
		if upcoming.is_empty():return
		_index=source
		_key=key
	if upcoming!=_sites:
		_sites=upcoming
		_prune()
	if upcoming.is_empty():
		_last=PackedInt64Array()
		if _private!=null:_release()
		return
	if _failure==key or upcoming==_last:return
	hints+=1
	if _index.get("_ordered_calls").has(key):
		if _private!=null:_release()
		_submit(_index)
	elif _private!=null:
		_submit(_private.scratch)
	elif _read==null:
		_read=source.start_scene_index(ref)
		if _read!=null:
			_start=Time.get_ticks_msec()
			pages+=1


func _release()->void:
	if _private.adopted:borrowed+=1
	_index.call("finish_scene_index",_private)
	_private=null


func _prune()->void:
	for path:String in _transfers.keys():
		if _transfers[path][2] not in _sites:_transfers.erase(path)
	for path:String in _standby.keys():
		var tile:Array=_standby[path]
		if tile[3] not in _sites or not Art._resident.has(path) or Pressure.headroom()<960*MIB \
				or Art.upload_token(tile[0]).is_empty():
			_bytes-=tile[1]
			_standby.erase(path)
			expired+=1


func poll()->void:
	if _private!=null and _private.adopted:_release()
	if not _standby.is_empty() and Engine.get_process_frames()>=_check_frame:
		_check_frame=Engine.get_process_frames()+32
		_prune()
	if not _transfers.is_empty():_upload()
	if _read==null:return
	if _read.job>=0 and not WorkerThreadPool.is_task_completed(_read.job):return
	_read.call("join")
	if not _sites.is_empty() and _index.call("offer_scene_index",_read):
		_private=_read
	else:
		if _read.adopted:borrowed+=1
		elif not _sites.is_empty():_failure=_key
		_index.call("finish_scene_index",_read)
	_read=null
	if Time.get_ticks_msec()-_start>1500:return
	if _index.get("_ordered_calls").has(_key):_submit(_index)
	elif _private!=null:_submit(_private.scratch)


func _submit(source)->void:
	var lists:Array=source._ordered_calls.get(_key,[])
	if lists.is_empty() or _sites.is_empty() or _last==_sites:return
	if Pressure.headroom()<(896 if Art._capture else 480)*MIB:return
	var ordered:Array=lists[0]
	var start:=0
	var end:=ordered.size()
	var low:=_sites[0]
	var high:=low
	for n:int in _sites:
		low=mini(low,n)
		high=maxi(high,n)
	while start<end:
		var mid:=(start+end)>>1
		if ordered[mid][0]<low:start=mid+1
		else:end=mid
	var count:=0
	var amount:=0
	var blocked:=false
	for i in range(start,mini(ordered.size(),start+32)):
		var item:Array=ordered[i]
		if item[0]>high:break
		if item[0] not in _sites:continue
		var row:Dictionary=item[2]
		if row.request.get("role") not in ["portrait_set","portrait_pose","portrait_expression","background","event_cg","transition_mask"]:continue
		if not row.get("rendition") is Dictionary or not row.rendition.get("parts") is Array:continue
		for part:Dictionary in row.rendition.parts:
			var key:String=part.sha256
			if not source._parts.has(key) or part.get("bytes",0)<65536:continue
			var live:WeakRef=_index.get("_textures").get("sha256:"+key)
			if live!=null and live.get_ref()!=null:continue
			var relative:String=source._parts[key].path
			if relative!="objects/%s/%s.png"%[key.left(2),key]:continue
			var path:String=source._root.path_join(relative)
			if _standby.has(path) or _transfers.has(path) or Art._guards.has(path) or preload("res://fast/arrival.gd").staged(path):continue
			var known:=Art._running.has(path) or Art._resident.has(path)
			if known and Art._capture:continue
			var info:=Art.info(path)
			if info.is_empty() or info[8]!=0 or int(info[0])!=int(part.bytes):continue
			var cost:=int(info[1])*int(info[2])*4
			if amount+cost>(30 if Art._capture else 56)*MIB:continue
			if not known:
				predicted+=1
				if not Art.warm(path,true):
					rejected+=1
					blocked=true
					continue
				started+=1
				count+=1
				amount+=cost
			if not Art._capture and cost>=4*MIB and cost<=23*MIB and OS.get_processor_count()>=6 \
					and row.rendition.parts.size()==1 and row.request.role in ["background","portrait_set","event_cg"] \
					and _transfers.size()+_standby.size()<2 and Pressure.headroom()>1536*MIB:
				_transfers[path]=[cost,"sha256:"+key,item[0]]
				_after=maxi(_after,Time.get_ticks_msec()+18)
			if count>=(2 if Art._capture else 3):break
		if count>=(2 if Art._capture else 3):break
	if not blocked:_last=_sites


## Upload only images the ordinary verified CPU loader has finished. Until
## _single consumes the exact identity no texture is inserted in its LRU.
func _upload()->void:
	if _index==null or Art._capture or _after>Time.get_ticks_msec() or Engine.get_process_frames()<=_last_frame+1:return
	for path:String in _transfers.keys():
		if Art._running.has(path):continue
		var task:Array=_transfers[path]
		_transfers.erase(path)
		if not Art._resident.has(path) or Art._guards.has(path) or _bytes+task[0]>32*MIB:continue
		var hit:WeakRef=_index.get("_textures").get(task[1])
		if hit!=null and hit.get_ref()!=null:continue
		if Pressure.headroom()<1280*MIB:continue
		var at:=Time.get_ticks_usec()
		var image:=Art.cached_image(path)
		if image==null or image.is_empty() or image.has_mipmaps() or image.is_compressed():continue
		var texture:=ImageTexture.create_from_image(image)
		if texture==null:continue
		Art.published(texture,image,path)
		var token:=Art.upload_token(texture)
		if token.is_empty() or token[1]!=path:continue
		_standby[path]=[texture,task[0],task[1],task[2]]
		_index.set("_standby_owner",weakref(self))
		_bytes+=task[0]
		peak=maxi(_bytes,peak)
		transfers+=1
		var elapsed:=Time.get_ticks_usec()-at
		transfer_us+=elapsed
		worst_us=maxi(worst_us,elapsed)
		_last_frame=Engine.get_process_frames()
		return


func claim(store,part:Dictionary)->ImageTexture:
	var path:String=part.get("path","")
	if _index!=store or not _standby.has(path) or Art._guards.has(path):return null
	var tile:Array=_standby[path]
	if part.get("identity")!=tile[2] or tile[2]!="sha256:"+str(part.get("sha256","")):return null
	var info:=Art.info(path)
	if info.is_empty() or int(info[0])!=int(part.get("bytes",-1)):return null
	_standby.erase(path)
	_bytes-=tile[1]
	var texture:ImageTexture=tile[0]
	var token:=Art.upload_token(texture)
	if token.is_empty() or token[1]!=path or not Art._resident.has(path) or Art._resident[path][0].get_instance_id()!=token[2]:return null
	if not store._right_raster(texture.get_size(),part.get("raster_size")):return null
	claimed+=1
	return texture


func close()->void:
	if _index!=null:
		var old:WeakRef=_index.get("_standby_owner")
		if old!=null and old.get_ref()==self:_index.set("_standby_owner",null)
	_transfers.clear()
	_standby.clear()
	_bytes=0
	if _private!=null:_release()
	if _read!=null:_index.call("finish_scene_index",_read)
	_read=null
	_index=null
	_private=null
	_key=""
	_failure=""
	_sites=PackedInt64Array()
	_last=PackedInt64Array()
	_cursor=0
