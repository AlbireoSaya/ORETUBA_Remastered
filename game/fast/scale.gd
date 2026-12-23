extends RefCounted
## Cropping and resizing can share a single allocation. This path accepts
## only the ascending, in-bounds, plain RGBA8 windows used by the compositor.
const RASTER:=&"WinglessRaster"

## Native-size CPU view of the high resolution portrait. Do not substitute
## Image.resize here. The grid uses alpha-aware sampling beyond the edges.
static func grid(source:PackedByteArray,raster:Vector2i,native:Vector2i,at:Vector2,ratio:Vector2)->PackedByteArray:
	if not ClassDB.class_exists(RASTER) or not ClassDB.class_has_method(RASTER,&"source_grid"):
		return PackedByteArray()
	var args:=PackedFloat64Array([raster.x,raster.y,native.x,native.y,at.x,at.y,ratio.x,ratio.y])
	var result:Variant=ClassDB.class_call_static(RASTER,&"source_grid",source,args,PackedByteArray())
	if result is PackedByteArray and result.size()==native.x*native.y*4:
		return result
	return PackedByteArray()

static func sample(image:Image, crop:Rect2i, extent:Vector2i)->Image:
	if not ClassDB.class_exists(RASTER) or image==null or image.has_mipmaps() or image.get_format()!=Image.FORMAT_RGBA8 \
			or crop.size.x<=0 or crop.size.y<=0 or extent.x<=0 or extent.y<=0:
		return null
	var shape:=PackedFloat64Array([image.get_width(),image.get_height(),crop.position.x,crop.position.y,crop.size.x,crop.size.y,extent.x,extent.y])
	var result:Variant=ClassDB.class_call_static(RASTER,&"scale_rgba",image.get_data(),shape,PackedByteArray())
	if not result is PackedByteArray or result.size()!=extent.x*extent.y*4:
		return null
	return Image.create_from_data(extent.x,extent.y,false,Image.FORMAT_RGBA8,result)


static func crop_to(image:Image, crop:Rect2i, extent:Vector2i)->Image:
	if crop.size!=extent and extent.x*extent.y>=4096:
		var ready:=sample(image,crop,extent)
		if ready!=null:return ready
	var local:=image.get_region(crop)
	if local==null or local.is_empty():return null
	if local.get_format()!=Image.FORMAT_RGBA8:local.convert(Image.FORMAT_RGBA8)
	if local.get_size()!=extent:local.resize(extent.x,extent.y,Image.INTERPOLATE_BILINEAR)
	return local


static func resize(image:Image, extent:Vector2i)->Image:
	if extent.x*extent.y>=4096:
		var ready:=sample(image,Rect2i(Vector2i.ZERO,image.get_size()),extent)
		if ready!=null:return ready
	image.resize(extent.x,extent.y,Image.INTERPOLATE_BILINEAR)
	return image
