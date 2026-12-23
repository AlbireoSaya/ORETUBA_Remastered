"""Reuse only the exact painted background of an active CPU transition."""
from overlay import add,edit,read

def install(new):
    new['fast/backdrop.gd']=read('fast/backdrop.gd').encode()
    k='formal/ot_approx_transition_adapter.gd'
    t=add(new[k].decode(),'var _backdrop:=preload("res://fast/backdrop.gd").new()\n')
    t=edit(t,'\tvar texture:=_asset_texture(asset,catalog)\n\tif texture is MappedPortrait:',
           '\treturn _source_pixels(_asset_texture(asset,catalog))\n\nfunc _source_pixels(texture:Texture2D)->Image:\n\tif texture is MappedPortrait:')
    t=edit(t,'\t\timg=FastArt.resize_for_page(img,rect.size)','''		if ClassDB.class_exists(&"WinglessRaster"):
			# This path has an identity-keyed painted backdrop. Rehashing
			# an entire RGBA plane per layer costs more than scaling it.
			img=preload("res://fast/scale.gd").resize(img,rect.size)
		else:
			img=FastArt.resize_for_page(img,rect.size)''')
    t=edit(t,'''	var out:=Image.create_empty(raster.x,raster.y,false,Image.FORMAT_RGBA8)
	out.fill(Color.BLACK)
	var bg:Dictionary=frame.get("background",{})
	if not bg.is_empty():
		var im:=_asset_image(bg.get("asset",{}),catalog)
		if im==null or not _paint(out,im,_target_rect(bg.get("args",{}),Vector2(im.get_size()),true)):return null''',
    '''	var out:Image
	var bg:Dictionary=frame.get("background",{})
	if bg.is_empty():
		out=Image.create_empty(raster.x,raster.y,false,Image.FORMAT_RGBA8)
		out.fill(Color.BLACK)
	else:
		var base:=_asset_texture(bg.get("asset",{}),catalog)
		if base==null:return null
		var placement:=_target_rect(bg.get("args",{}),base.get_size(),true)
		out=_backdrop.restore(base,raster,placement)
		if out==null:
			var im:=_source_pixels(base)
			if im==null:return null
			var size:=im.get_size()
			placement=_target_rect(bg.get("args",{}),Vector2(size),true)
			out=Image.create_empty(raster.x,raster.y,false,Image.FORMAT_RGBA8)
			out.fill(Color.BLACK)
			if not _paint(out,im,placement):return null
			_backdrop.remember(base,out,size,placement)''')
    t=edit(t,'\tvar img:Image=selected.get_image() if selected!=null else catalog._image(path)',
           '\tvar img:Image=FastArt.pixels(selected) if selected!=null else catalog._image(path)')
    t=edit(t,'\tcache.clear();cache_order.clear()', '\t_backdrop.clear()\n\tcache.clear();cache_order.clear()')
    new[k]=t.encode()
