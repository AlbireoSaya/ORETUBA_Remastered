"""Use the validated restore order for parallel composition input reads."""
from overlay import edit,read

def install(src,new):
    k='formal/unified_picture_store.gd'
    t=new[k].decode()
    t=edit(t,'class RasterWindow extends RefCounted:\n','class RasterWindow extends RefCounted:\n\tvar batch: RestoreHints\n\tvar planned:=false\n')
    t=edit(t,'\tfunc close() -> void:\n\t\tworkers = 0','''	func close() -> void:
		if batch!=null:
			batch.finish()
			batch=null
		workers = 0''')
    t=edit(t,'func _locate_object(part: Dictionary) -> Dictionary:','func _locate_object(part: Dictionary, checked: Variant = null) -> Dictionary:')
    t=edit(t,'\treturn _verified(_root.path_join(relative), sha, byte_count, raster)','\treturn _verified(_root.path_join(relative), sha, byte_count, raster, checked)')
    t=edit(t,'func _verified(path: String, sha: String, byte_count: Variant, raster: Variant) -> Dictionary:',
             'func _verified(path: String, sha: String, byte_count: Variant, raster: Variant, checked: Variant = null) -> Dictionary:')
    t=edit(t,'''		if not _verified_files.has(path):
			if not FastArt.verified(path, encoded):''','''		if checked is Dictionary and not checked.has(path):
			# One fresh read verifies both the encoded part and its base.
			# A running prefetch or previous texture can never satisfy it.
			if not FastArt.verified(path,encoded,true):return {}
			checked[path]=sha
			_verified_files[path]={"sha256":sha,"bytes":int(encoded[0])}
		elif not _verified_files.has(path):
			if not FastArt.verified(path, encoded):''')
    first=t.index('func preflight_ot_selection(')
    last=t.index('func texture_for(',first)
    section=edit(t[first:last],'\t\tvar located := _locate_object(part)\n','\t\tvar located := _locate_object(part, verified_paths)\n')
    section=edit(section,'\tif texture_for(row) == null:', '''	# While checking a complete scene use the approved restore order.
	# Do not also speculate along the interactive reading cursor.
	var texture:=_texture_for(row) if row.get("request",{}).get("source")=="OT" else texture_for(row)
	if texture == null:''')
    t=t[:first]+section+t[last:]+'\n\n'+read('prefetch.gdpart')
    new[k]=t.encode()

    k='formal/presentation_catalog.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'func preflight_inherited(program: RefCounted, scene: String, pin: Dictionary, flags: Dictionary) -> Dictionary:', '''func preflight_inherited(program: RefCounted, scene: String, pin: Dictionary, flags: Dictionary) -> Dictionary:
	return _check_batch(program,scene,pin,flags,false)


func preflight_whole(program: RefCounted, scene: String, pin: Dictionary, flags: Dictionary) -> Dictionary:
	return _check_batch(program,scene,pin,flags,true)


func _check_batch(program:RefCounted,scene:String,pin:Dictionary,flags:Dictionary,whole:bool)->Dictionary:''')
    t=edit(t,'_preflight_owned.bind(program, scene, pin, flags)', '_preflight_owned.bind(program, scene, pin, flags, whole)')
    t=edit(t,'\t\tpin: Dictionary, flags: Dictionary) -> Dictionary:\n\tvar previous := _active_batch','\t\tpin: Dictionary, flags: Dictionary, whole: bool) -> Dictionary:\n\tvar previous := _active_batch')
    t=edit(t,'= program.preflight_inherited(scene, pin, flags, self)','= program.preflight_whole(scene,pin,flags,self) if whole else program.preflight_inherited(scene, pin, flags, self)',2)
    t=edit(t,'\tvar hint := _pictures.preflight_job(selected)','''	if not scope.window.planned and scope.window.queue.is_empty() and _pictures.status()=="active":
		scope.window.planned=true
		var planned:=UnifiedPictures.RestoreHints.new()
		_batch_order(scope,planned)
		if not planned.paths.is_empty():
			scope.window.batch=planned
			planned.start()
	if scope.window.batch!=null:
		var eligible:=_pictures.preflight_ot_selection(selected,verified_paths)
		if eligible:
			_pictures._note_parts(selected,scope.window.batch,true)
			scope.window.batch.pump()
		return eligible
	var hint := _pictures.preflight_job(selected)''')
    t=edit(t,'func _batch_order(scope: PictureBatch) -> Array:', 'func _batch_order(scope: PictureBatch, plan:UnifiedPictures.RestoreHints=null) -> Array:')
    t=edit(t,'''						or np_original_expression.owns_old_file(desc):
					return jobs.values()''','''						or np_original_expression.owns_old_file(desc):
					if plan!=null:continue
					return jobs.values()''')
    t=edit(t,'\t\t\t\tvar job := _pictures.preflight_job(selected)','''				if plan!=null:
					_pictures._note_parts(selected,plan,false)
					continue
				var job := _pictures.preflight_job(selected)''')
    new[k]=t.encode()
    k='formal/presentation.gd'
    t=new[k].decode()
    for node,scene,pin,old in (('_whole_upgrade_program','marker.scene','pin','_whole_upgrade_program.preflight_whole(marker.scene,pin,flags,_catalog)'),
                               ('program','line.scene','route.pin','program.preflight_whole(line.scene, route.pin, flags, _catalog)')):
        t=edit(t,old,'(_catalog.preflight_whole('+node+','+scene+','+pin+',flags) if _catalog is Catalog else '+old+')')
    new[k]=t.encode()
