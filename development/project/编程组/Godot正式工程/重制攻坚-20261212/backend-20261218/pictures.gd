
func test_part(folder, role, width, height):
	var img=Image.create(width,height,false,Image.FORMAT_RGBA8)
	img.fill(Color(0.8,0.3,0.1,1.0))
	var data=img.save_png_to_buffer()
	var digest=HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(data)
	var sha=digest.finish().hex_encode()
	var relative="objects/"+sha.left(2)+"/"+sha+".png"
	var path=folder.path_join(relative)
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	FileAccess.open(path,FileAccess.WRITE).store_buffer(data)
	return {"role":role,"path":relative,"sha256":sha,"raster_size":[width,height],"bytes":data.size()}

func check_pictures(folder):
	var store=preload("res://formal/unified_picture_store.gd").new()
	store._root=folder
	var base=test_part(folder,"base",16,16)
	var patch=test_part(folder,"patch",8,8)
	var recipe={"binding_provider":"r09","operation":"replace_rgba","parts":[base,patch],"composition":{"patch_rect":[1,1,9,9]}}
	var row={"gate_policy":{"kind":"exact_original_dispatch"},"rendition":recipe}
	var result={}
	result["first"]=store.preflight_ot_selection(row,{})
	result["warm"]=store.preflight_ot_selection(row,{}) and store._preflight_decoded.size()==1
	var wrong=row.duplicate(true)
	wrong.rendition.parts[1].raster_size=[9,8]
	result["reject_warm_shape"]=not store.preflight_ot_selection(wrong,{})
	wrong=row.duplicate(true)
	wrong.rendition.composition.patch_rect=[12,12,20,20]
	result["reject_bounds"]=not store.preflight_ot_selection(wrong,{})
	var loc=folder.path_join(patch.path)
	var bytes=FileAccess.get_file_as_bytes(loc)
	var corrupt=bytes.duplicate()
	corrupt[corrupt.size()/2]=corrupt[corrupt.size()/2]^1
	FileAccess.open(loc,FileAccess.WRITE).store_buffer(corrupt)
	result["reject_changed"]=not store.preflight_ot_selection(row,{})
	DirAccess.rename_absolute(loc,loc+".test")
	result["reject_missing"]=not store.preflight_ot_selection(row,{})
	FileAccess.open(loc,FileAccess.WRITE).store_buffer(bytes)
	result["revalidated"]=store.preflight_ot_selection(row,{})
	var single={"gate_policy":{"kind":"exact_original_dispatch"},"rendition":{"binding_provider":"r09","operation":"file","parts":[base.duplicate(true)]}}
	single.rendition.parts[0].role="main"
	result["single"]=store.preflight_ot_selection(single,{}) and store.texture_for(single)!=null
	for i in 269:
		single.rendition.target_id=str(i)
		if not store.preflight_ot_selection(single,{}):result["cold_miss"]=false
	result["bounded"]=store._preflight_decoded.size()==store.PREFLIGHT_LIMIT
	report["pictures"]=result
