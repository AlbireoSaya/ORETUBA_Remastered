"""Dispatch a bounded set of fresh part reads within a real preflight only."""
from overlay import read,edit,add

def install(new):
    new['fast/checks.gd']=read('fast/checks.gd').encode()
    k='formal/unified_picture_store.gd'
    t=add(new[k].decode(),'const FastChecks:=preload("res://fast/checks.gd")\n')
    t=edit(t,'\tvar batch: RestoreHints','\tvar batch: RestoreHints\n\tvar fresh: FastChecks')
    t=edit(t,'\tfunc close() -> void:\n\t\tif batch!=null:', '''	func close() -> void:
		if fresh!=null:
			fresh.close()
			fresh=null
		if batch!=null:''')
    t=edit(t,'func preflight_ot_selection(row: Dictionary, verified_paths: Dictionary, window: RasterWindow = null) -> bool:',
            '''func start_verification(scene:String,window:RasterWindow,checked:Dictionary)->void:
	if not window._leased() or window.fresh!=null:return
	var rows:Array=_ordered_calls.get(_scene_key("OT",scene),[])
	if rows.size()!=2:return
	window.fresh=FastChecks.new()
	window.fresh.begin(_root,rows[0],checked,window.workers)


func preflight_ot_selection(row: Dictionary, verified_paths: Dictionary, window: RasterWindow = null, fresh:FastChecks=null) -> bool:''')
    t=edit(t,'\t\tvar located := _locate_object(part, verified_paths)','\t\tvar located := _locate_object(part, verified_paths,fresh)')
    for head in ('func _locate_object(part: Dictionary, ','func _verified(path: String, sha: String, byte_count: Variant, raster: Variant, '):
        t=edit(t,head+'checked: Variant = null) -> Dictionary:',head+'checked: Variant = null, fresh:FastChecks=null) -> Dictionary:')
    t=edit(t,'\treturn _verified(_root.path_join(relative), sha, byte_count, raster, checked)',
             '\treturn _verified(_root.path_join(relative), sha, byte_count, raster, checked,fresh)')
    t=edit(t,'\t\t\tif not FastArt.verified(path,encoded,true):return {}','''			if fresh!=null:
				if not fresh.verified(path,encoded,checked):return {}
			elif not FastArt.verified(path,encoded,true):return {}''')
    new[k]=t.encode()
    k='formal/presentation_catalog.gd'
    t=edit(new[k].decode(),'''	if scope == null or scope.scene != request.get("scene") or scope.window.workers == 0 or UnifiedPictures.Paint.covered(selected):
		return _pictures.preflight_ot_selection(selected, verified_paths)''','''	if scope == null or scope.scene != request.get("scene") or scope.window.workers == 0:
		return _pictures.preflight_ot_selection(selected, verified_paths)
	# A platform view or a solid fill cannot consume a queued raster or
	# a restore hint. Do not start a parallel decode batch on its behalf.
	var raster:Dictionary=selected.get("rendition",{})
	if selected.get("gate_policy",{}).get("kind")!="exact_original_dispatch" or raster.get("binding_provider") not in ["r09","exact-source-art-gap-r01"] \\
			or raster.get("operation") not in ["file","replace_rgba"] or selected.has("platform_native_view") or selected.has("cross_name_native_view") or selected.has("solid_source_view"):
		return _pictures.preflight_ot_selection(selected,verified_paths)
	if UnifiedPictures.Paint.covered(selected):
		if scope.window.fresh==null:_pictures.start_verification(scope.scene,scope.window,verified_paths)
		return _pictures.preflight_ot_selection(selected,verified_paths,null,scope.window.fresh)''')
    new[k]=t.encode()
    _misaki(new)


def _misaki(new):
    k='formal/unified_picture_store.gd'
    t=edit(new[k].decode(),'func selection_files_available(selection_row: Dictionary) -> bool:', '''func begin_part_checks(requests:Array) -> FastChecks:
	var batch:=FastChecks.new()
	var workers:=preflight_workers()
	if workers<=0 or requests.size()<4:return batch
	var candidates:=[]
	for query:Array in requests:
		var row:Dictionary=query[1]
		if row.is_empty():continue
		var parts:Variant=row.get("rendition",{}).get("parts")
		if not parts is Array or parts.is_empty():continue
		candidates.append_array(parts)
		if OTVView.has_local_parts(row) and OTVView.local_rects(row).size()>=2:
			candidates.append_array(OTVView.local_parts(row))
	batch.begin_parts(_root,candidates,_verified_files,workers)
	return batch


func selection_files_available(selection_row: Dictionary, batch:FastChecks=null) -> bool:''')
    t=edit(t,'not part is Dictionary or _locate_object(part).is_empty()', 'not part is Dictionary or _locate_object(part,null,batch).is_empty()')
    t=edit(t,'if _locate_object(local).is_empty()', 'if _locate_object(local,null,batch).is_empty()')
    t=edit(t,'\t\t\tif not FastArt.verified(path, encoded):','''			if fresh!=null:
				if not fresh.verified(path,encoded,_verified_files,false):return {}
			elif not FastArt.verified(path, encoded):''')
    new[k]=t.encode()
    k='formal/presentation_catalog.gd'
    new[k]=edit(new[k].decode(),'''func picture_selection_available(selection: Dictionary) -> bool:
	return _pictures.selection_files_available(selection)''','''func start_part_checks(requests:Array) -> RefCounted:
	return _pictures.begin_part_checks(requests)


func picture_selection_available(selection: Dictionary, batch=null) -> bool:
	return _pictures.selection_files_available(selection,batch)''').encode()
    k='formal/otv_full_stage_host.gd'
    t=edit(new[k].decode(),' var missing:Array=[];var unsupported:Array=[];var seen:Dictionary={}',
           ' var pending:=[]\n var missing:Array=[];var unsupported:Array=[];var seen:Dictionary={}')
    t=edit(t,'    if not _catalog.picture_selection_available(pick):missing.append({"asset":b.asset_key,"rendition":key})',
           '    pending.append([b.asset_key,pick,key])')
    t=edit(t,'''    var disk:String=_catalog.physical_path(p.path)
    if disk.is_empty() or not FastArt.exists(disk) or FastArt.source_sha(disk)!=p.sha256:missing.append({"asset":b.asset_key,"path":p.path,"sha256":p.sha256,"bytes":p.bytes})''',
           '''    pending.append([b.asset_key,{},p])
 # The order is still the order of first use, including native fallbacks.
 var batch=_catalog.start_part_checks(pending)
 for query:Array in pending:
  if not query[1].is_empty():
   if not _catalog.picture_selection_available(query[1],batch):missing.append({"asset":query[0],"rendition":query[2]})
  else:
   var part:Dictionary=query[2]
   var disk:String=_catalog.physical_path(part.path)
   if disk.is_empty() or not FastArt.exists(disk) or FastArt.source_sha(disk)!=part.sha256:missing.append({"asset":query[0],"path":part.path,"sha256":part.sha256,"bytes":part.bytes})
 batch.close()''')
    new[k]=t.encode()
