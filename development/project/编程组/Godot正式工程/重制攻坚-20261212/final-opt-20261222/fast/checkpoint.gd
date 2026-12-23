extends RefCounted
## Private checkpoint restore hint. A saved name must match a known object
## in the active library. Only CPU decodes can be requested here. The normal
## scene, site, source and geometry admission and the live file hash still run.
const Store:=preload("res://formal/unified_picture_store.gd")
const Art:=preload("res://fast/art.gd")
const Reuse:=preload("res://formal/portrait_reuse.gd")
var plan:Store.RestoreHints


func begin(store:RefCounted,index_sha:String,checkpoint:Dictionary)->void:
	close()
	if not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count()<4:return
	var free:=int(OS.get_memory_info().get("available",-1))
	if free>=0 and free<384*Art.MIB:return
	if not store is Store or store.status()!="active" or index_sha.is_empty():return
	var stage:Variant=checkpoint.get("stage")
	if not stage is Dictionary:return
	var pages:Variant=stage.get("pages")
	var front:Variant=stage.get("front")
	if not pages is Array or pages.size()!=2 or front not in [0,1]:return
	plan=Store.RestoreHints.new()
	for i in 2:
		if not pages[i] is Dictionary:continue
		var actors:Variant=pages[i].get("actors")
		if not actors is Dictionary or actors.size()>16:continue
		for layer:Variant in actors.values():
			_offer(store,layer,index_sha)
		# The original front-background worker has its own validated job.
		if i!=int(front):_offer(store,pages[i].get("background"),index_sha)
	if plan.paths.is_empty():
		plan=null
		return
	for path:String in plan.paths:
		Art._guards[path]=Art._guards.get(path,0)+1
	plan.start()
	Art._stats["prelude_plans"]=Art._stats.get("prelude_plans",0)+1
	Art._stats["prelude_parts"]=Art._stats.get("prelude_parts",0)+plan.owned.size()


func _offer(store:Store,layer:Variant,index_sha:String)->void:
	if not layer is Dictionary or layer.has("solid"):return
	var saved:Variant=layer.get("source")
	if not saved is Dictionary or saved.get("admission_index_sha256")!=index_sha:return
	var request:Variant=saved.get("request")
	var parts:Variant=saved.get("parts")
	if not request is Dictionary or request.get("source")!="Prelude" or not request.get("scene") is String \
			or not request.get("role") is String or not request.get("asset_key") is String or not request.get("site") is Dictionary \
			or not parts is Dictionary or parts.size() not in [1,2]:return
	if not Reuse.ticket(request).is_empty():
		for donor:Dictionary in Reuse.SPECS[request.asset_key].parts:
			_add(store,donor.sha256,donor.get("packed",false))
			if donor.has("patch"):_add(store,donor.patch.get("sha256"),false)
	for part:Variant in parts.values():
		if part is Dictionary:_add(store,part.get("sha256"),false)


func _add(store:Store,key:Variant,embedded:bool)->void:
	if not key is String or key.length()!=64 or plan.paths.size()>=10:return
	var path:String
	if embedded:
		path=Reuse.donor_path(store._root,key)
	else:
		var row:Dictionary=store._parts.get(key,{})
		if row.get("path")!="objects/%s/%s.png"%[key.left(2),key]:return
		path=store._root.path_join(row.path)
	if Art._resident.has(path) or Art._running.has(path) or plan.paths.has(path):return
	var entry:=Art.info(path)
	if entry.is_empty() or int(entry[4])<24576 and entry[6]=="":return
	if int(entry[1])*int(entry[2])*4>(32 if Art._capture else 84)*Art.MIB:return
	var existing:WeakRef=store._textures.get("sha256:"+key)
	if existing!=null and existing.get_ref()!=null:return
	plan.paths[path]=true


func pump()->void:
	if plan!=null:plan.pump()


func close()->void:
	if plan==null:return
	for path:String in plan.paths:
		var owners:=int(Art._guards.get(path,0))
		if owners>1:Art._guards[path]=owners-1
		else:Art._guards.erase(path)
	plan.finish()
	plan=null
