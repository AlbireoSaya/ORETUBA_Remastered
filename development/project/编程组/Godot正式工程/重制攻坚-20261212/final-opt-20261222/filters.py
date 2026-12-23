"""Apply the fast OTA bitmap paths without changing source VM control flow."""
from overlay import add,edit,read
NAMES=('ota_actor_ambient','ota_actor_style','ota_stage_background_blur','ota_stage_work_image')

def install(src,new):
    key='fast/filters.gd'
    new[key]=read(key).encode()
    for leaf in NAMES:
        k='formal/'+leaf+'.gd'
        t=add(new.get(k,src[k]).decode(),'const Bitmap:=preload("res://fast/filters.gd")\n')
        if leaf=='ota_actor_ambient':
            t=edit(t,'backing.get_image()','Bitmap.Art.pixels(backing)')
            t=edit(t,'\tvar factors := Vector3i(','''	var accelerated:=Bitmap.render(source,5 if tone==5 else 6)
	if accelerated!=null:return accelerated
	var factors := Vector3i(''')
        if leaf=='ota_actor_style':
            t=edit(t,'approved.get_image()','Bitmap.Art.pixels(approved)')
            t=edit(t,'source.get_image()','Bitmap.Art.pixels(source)')
            t=edit(t,'static func blur_rgba8(source: Image, radius: int) -> Image:\n','''static func blur_rgba8(source: Image, radius: int) -> Image:
	if radius>=0 and radius<=4:
		var accelerated:=Bitmap.render(source,7,radius)
		if accelerated!=null:return accelerated
''')
        if leaf=='ota_stage_background_blur':
            t=edit(t,'source.get_image()','Bitmap.Art.pixels(source)')
            t=edit(t,'\tvar width := source.get_width()','''	var accelerated:=Bitmap.render(source,7,radius)
	if accelerated!=null:return accelerated
	var width := source.get_width()''')
        if leaf=='ota_stage_work_image':
            t=edit(t,'background.texture.get_image()','Bitmap.Art.pixels(background.texture)')
            t=edit(t,'\t\tif entry[0] != 0:', '''		if entry[0] != 0 and not (entry[0] is int and Bitmap.apply(image,entry[0])):''')
            t=edit(t,'\tvar output := source.duplicate() as Image','''	var accelerated:=Bitmap.render(source,8,int(horizontal),data,fill)
	if accelerated!=null:return accelerated
	var output := source.duplicate() as Image''')
        new[k]=t.encode()
    k='formal/ot_portrait_effects.gd'
    t=add(new.get(k,src[k]).decode(),'const FastBitmap:=preload("res://fast/filters.gd")\nconst Fit:=preload("res://fast/scale.gd")\n')
    t=edit(t,' var tone:=word&65535\n if tone!=0:', ''' var tone:=word&65535
 if word!=0:
  var processed:=FastBitmap.portrait(image,tone,high,native_size)
  if processed!=null:
   return Fit.resize(processed,original_raster) if processed.get_size()!=original_raster else processed
 if tone!=0:''')
    new[k]=t.encode()
    k='formal/presentation_catalog.gd'
    t=edit(new[k].decode(),'OtPortraitEffects.raster(result.get_image(),','OtPortraitEffects.raster(FastArt.pixels(result),')
    new[k]=t.encode()
    k='formal/otr_aya06_runtime.gd'
    t=add(new.get(k,src[k]).decode(),'const FastTint:=preload("res://fast/filters.gd")\n')
    t=edit(t,'\tvar image := tex.get_image()','\tvar image := FastTint.Art.pixels(tex)')
    t=edit(t,'\tif mode in [1,3]:\n\t\tvar bytes := im.get_data()', '''	var mapped:Image
	if mode in [1,3]:mapped=FastTint.render(im,10 if mode==1 else 3)
	if mapped!=null:
		im=mapped
	elif mode in [1,3]:
		var bytes := im.get_data()''')
    new[k]=t.encode()
