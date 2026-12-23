extends RefCounted
## Byte-exact acceleration for the original OTA work areas. Request a fresh
## buffer for every operation, so failed operations can retry on their input.
const RASTER := &"WinglessRaster"
const Art := preload("res://fast/art.gd")

static func render(image:Image, mode:int, option:=0, table:=PackedByteArray(), fill:=Color.BLACK, spread:=Vector2i.ZERO)->Image:
	if not ClassDB.class_exists(RASTER) or image==null or image.has_mipmaps() or image.get_format()!=Image.FORMAT_RGBA8:
		return null
	var shape:=PackedFloat64Array([image.get_width(),image.get_height(),mode,option,0,0,0,0])
	if mode==9:
		shape[4]=spread.x
		shape[5]=spread.y
	if mode==8:
		var pixel:=Image.create_empty(1,1,false,Image.FORMAT_RGBA8)
		pixel.set_pixel(0,0,fill)
		var rgba:=pixel.get_data()
		for i in 4:shape[i+4]=rgba[i]
	var result:Variant=ClassDB.class_call_static(RASTER,&"bitmap_filter",image.get_data(),table,shape)
	if not result is PackedByteArray or result.size()!=image.get_data_size():
		return null
	return Image.create_from_data(image.get_width(),image.get_height(),false,Image.FORMAT_RGBA8,result)


static func portrait(image:Image,tone:int,blur:int,native:Vector2i)->Image:
	var spread:=Vector2i.ZERO
	if blur>0:
		spread.x=maxi(1,roundi(float(image.get_width())*blur/maxi(1,native.x)))
		spread.y=maxi(1,roundi(float(image.get_height())*blur/maxi(1,native.y)))
		if spread.x>255 or spread.y>255:return null
	return render(image,9,tone,PackedByteArray(),Color.BLACK,spread)


static func apply(image:Image, mode:int)->bool:
	if mode not in [1,2,3]:
		return false
	var result:=render(image,mode)
	if result==null:
		return false
	image.set_data(image.get_width(),image.get_height(),false,Image.FORMAT_RGBA8,result.get_data())
	return true
