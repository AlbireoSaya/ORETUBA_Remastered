"""Break down unchanged track costs without recording actual pictures or dialog."""
from meter import *
PICK='OTR:s03c_12c.tob,OTR:s03c_11c.tob,OTR:s03c_06c.tob,Prelude:02_03g4.sob,Prelude:03_03c1.sob,OT:s01_02a.sob'
def profile(tag,select=PICK):
    pk,h,orig=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    k='formal/presentation_catalog.gd'
    old=full[k].decode()
    s=edit(old,'\tvar target: Image = OtPortraitEffects.raster(FastArt.pixels(result),','''	var a:=Time.get_ticks_usec()
	var src:=FastArt.pixels(result)
	var b:=Time.get_ticks_usec()
	var target: Image = OtPortraitEffects.raster(src,''')
    s=edit(s,'\tvar filtered := ImageTexture.create_from_image(target)','''	var c:=Time.get_ticks_usec()
	var filtered := ImageTexture.create_from_image(target)
	print("FX ",[src.get_width(),src.get_height(),int(size[0]),int(size[1]),int(asset["ot_portrait_effect_word"]),b-a,c-b,Time.get_ticks_usec()-c])''')
    s=edit(s,'func _picture_input(asset: Dictionary, picture_context: Dictionary, expected: String) -> Texture2D:',
     '''func _picture_input(asset: Dictionary, picture_context: Dictionary, expected: String) -> Texture2D:
	var clock:=Time.get_ticks_usec()
	var loaded:=_measure_input(asset,picture_context,expected)
	var ms:=Time.get_ticks_usec()-clock
	if ms>3000:print("READ ",[ms,asset.get("operation","file"),asset.get("ot_portrait_effect_word",0),loaded.get_size() if loaded else ""])
	return loaded
func _measure_input(asset: Dictionary, picture_context: Dictionary, expected: String) -> Texture2D:''')
    s=edit(s,'\t\t\t\tvar standard := _pc_portraits.ordinary_texture','\t\t\t\tvar start:=Time.get_ticks_usec()\n\t\t\t\t\tvar standard := _pc_portraits.ordinary_texture')
    s=edit(s,'\t\t\t\tif standard != null:', '''				print("MAP ",[str(parts[0].sha256).left(12),has_tone,original_pixels,five,canvas_tone,Time.get_ticks_usec()-start])
					start=Time.get_ticks_usec()
					if standard != null:''')
    s=edit(s,'\t\t\t\t\t\treturn Reuse.display(_pictures,request,standard)','''						var made:=Reuse.display(_pictures,request,standard)
							print("REUSE ",[Time.get_ticks_usec()-start,made==standard])
							return made''')
    s=edit(s,'\t\t\t\t\tresult = standard._original()','''					result = standard._original()
						print("ORIGINAL ",[Time.get_ticks_usec()-start])''')
    s=edit(s,'\t\t\tresult = _pictures.texture_for(selected)','''			var start:=Time.get_ticks_usec()
				result = _pictures.texture_for(selected)
				print("SEL ",[Time.get_ticks_usec()-start])''')
    s=edit(s,'\tvar restore_role: String = asset.get("image_restore_role", "")','''	var clock_detail:=Time.get_ticks_usec()
	var restore_role: String = asset.get("image_restore_role", "")''')
    s=edit(s,'\tif result == null or not asset.has("ot_portrait_effect_word"):','''	if Time.get_ticks_usec()-clock_detail>3000:print("LEGACY ",[uri.get_file().left(12),Time.get_ticks_usec()-clock_detail])
	if result == null or not asset.has("ot_portrait_effect_word"):''')
    p='formal/unified_picture_store.gd'
    u=edit(full[p].decode(),'\treturn FastArt.decode(path)\n\n\nfunc _existing','''	var tick:=Time.get_ticks_usec()
	var pixels:=FastArt.decode(path)
	var cost:=Time.get_ticks_usec()-tick
	if cost>3000:print("FILE ",[path.get_file().left(12),FastArt.info(path).size(),cost,pixels.get_size() if pixels else ""])
	return pixels


func _existing''')
    sample=QA/(tag+'.paint.pck')
    safe_write(sample,pk.encode(h,{k:s.encode(),p:u.encode()}))
    t=script_for('journey')
    t=t[:t.index('\tmatch scenario:')]+'\tawait _audit_entries()\n\tfinish()\n\n'+ROUTE
    t=edit(diagnose(t),'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    t=identity(t,False,sample)
    t=edit(t,sha(full[p]),sha(u.encode()))
    t=edit(t,'\t\tvar begin:=Time.get_ticks_usec()','\t\tprint("SITE ",item["id"])\n\t\tvar begin:=Time.get_ticks_usec()')
    r=run_case(tag,'entries',t.encode(),235,extra={'WFO_MOUNT':'1','STORY_FIRST':'0','STORY_OPTIONS':select,'STORY_LIMIT':str(len(select.split(',')))})
    print([(e['id'],round(e['us']/1000))for e in r['entries']])
    for line in (QA/'windows'/tag/'entries/engine.log').read_text('utf8').splitlines():
        if line.startswith(('SITE ','FX ','READ ','FILE ','MAP ','REUSE ','ORIGINAL ','SEL ','LEGACY ')):print(line)
if __name__=='__main__':profile(*sys.argv[1:])
