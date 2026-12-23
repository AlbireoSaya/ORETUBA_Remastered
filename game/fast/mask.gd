extends RefCounted
## A failed or unavailable accelerator must leave both source images intact
## so the original, deterministic GDScript compositor can run unchanged.
const RASTER := &"WinglessRaster"


static func composite(dst:Image, src:Image, rect:Rect2i, clip:Rect2i, opacity:float)->bool:
	if not ClassDB.class_exists(RASTER) or dst.get_format()!=Image.FORMAT_RGBA8 or src.get_format()!=Image.FORMAT_RGBA8 \
			or dst.has_mipmaps() or src.has_mipmaps() or clip.get_area()<4096 or (opacity==1.0 and clip.get_area()*12<dst.get_size().x*dst.get_size().y):
		return false
	var off:=clip.position-rect.position
	var shape:=PackedFloat64Array([dst.get_width(),dst.get_height(),src.get_width(),src.get_height(),
		clip.position.x,clip.position.y,off.x,off.y,clip.size.x,clip.size.y,opacity])
	var result:Variant=ClassDB.class_call_static(RASTER,&"opaque_page_over",dst.get_data(),src.get_data(),shape)
	if not result is PackedByteArray or result.size()!=dst.get_data_size():
		return false
	dst.set_data(dst.get_width(),dst.get_height(),false,Image.FORMAT_RGBA8,result)
	return true


static func apply(top: Image, under: Image, wh: Vector2i, part: Dictionary, dst: Rect2, scale: Vector2, keep: bool) -> bool:
	if not ClassDB.class_exists(RASTER) or top.get_size() != wh or under.get_size() != wh \
			or top.get_format() != Image.FORMAT_RGBA8 or under.get_format() != Image.FORMAT_RGBA8:
		return false
	var params:=_params(wh,part,dst,scale,keep)
	if params.is_empty():return false
	var color: Variant = ClassDB.class_call_static(RASTER, &"apply_mask", top.get_data(), under.get_data(), params)
	if not color is PackedByteArray or color.size() != under.get_data_size():
		return false
	under.set_data(wh.x,wh.y,false,Image.FORMAT_RGBA8,color)
	return true


static func _params(wh:Vector2i,part:Dictionary,dst:Rect2,scale:Vector2,keep:bool)->PackedFloat64Array:
	var params := PackedFloat64Array([0, wh.x, wh.y, int(keep and part.get("solid_only",false)), 0,0,0,0, scale.x, scale.y])
	var edge: bool = part.feather > 0 or part.has("bands")
	if edge:
		var bands: Array = part.get("bands",[part.feather,part.feather,part.feather,part.feather])
		for i in 4:
			params[4+i] = float(bands[i]) * (scale.x if i % 2 == 0 else scale.y)
			if params[4+i] <= 0.0:
				return PackedFloat64Array()
	for locked: Array in part.get("protect", []):
		var protect := Rect2(locked[0],locked[1],locked[2],locked[3])
		var halo := protect.grow(4.0).intersection(dst)
		if not halo.has_area():
			continue
		var lo := Vector2i(((halo.position-dst.position)*scale).floor()).max(Vector2i.ZERO)
		var hi := Vector2i(((halo.end-dst.position)*scale).ceil()).min(wh)
		var inside := Rect2((protect.position-dst.position)*scale,protect.size*scale)
		var center := Rect2i(Vector2i(inside.position.ceil()),Vector2i(inside.end.floor()-inside.position.ceil()))
		# A sub-pixel protection box may have a feather but no fully
		# covered pixel. Do not expand it to an artificial centre pixel.
		center = center.intersection(Rect2i(Vector2i.ZERO,wh)) if center.size.x>0 and center.size.y>0 else Rect2i()
		params.append_array(PackedFloat64Array([lo.x,lo.y,hi.x,hi.y,
			inside.position.x,inside.position.y,inside.end.x,inside.end.y,
			center.position.x,center.position.y,center.end.x,center.end.y]))
	params[0]=3 if keep else 2
	return params


static func compose(top:Image,region:Rect2i,under:Image,base:Rect2i,wh:Vector2i,part:Dictionary,dst:Rect2)->Image:
	if top==null or under==null or top.has_mipmaps() or under.has_mipmaps() or not dst.has_area() \
			or top.get_format()!=Image.FORMAT_RGBA8 or under.get_format()!=Image.FORMAT_RGBA8 \
			or not ClassDB.class_exists(RASTER) or not ClassDB.class_has_method(RASTER,&"compose_portrait"):
		return null
	var params:=_params(wh,part,dst,Vector2(wh)/dst.size,part.get("keep_alpha",false))
	if params.is_empty():return null
	params.append_array(PackedFloat64Array([top.get_width(),top.get_height(),region.position.x,region.position.y,region.size.x,region.size.y,
		under.get_width(),under.get_height(),base.position.x,base.position.y,base.size.x,base.size.y]))
	var bytes:Variant=ClassDB.class_call_static(RASTER,&"compose_portrait",top.get_data(),under.get_data(),params,PackedByteArray())
	if not bytes is PackedByteArray or bytes.size()!=wh.x*wh.y*4:return null
	return Image.create_from_data(wh.x,wh.y,false,Image.FORMAT_RGBA8,bytes)
