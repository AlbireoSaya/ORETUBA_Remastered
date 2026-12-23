"""Separate validation, download, materialization and blend costs in the live UI."""
from profile_motion import *

def trace(tag):
    pk,h,_=pck()
    src=pk.parse((GAME/PCK).read_bytes())
    k='formal/ot_approx_transition_adapter.gd'
    s=src[k].decode()
    left=s.index('func _asset_image(')
    end=s.index('func _target_rect(',left)
    t=s[left:end]
    t=edit(t,'\tvar texture:=_asset_texture','\tvar started:=Time.get_ticks_usec()\n\tvar texture:=_asset_texture')
    t=edit(t,'\tvar img:=FastArt.pixels(texture)','''	var found:=Time.get_ticks_usec()
	var img:=FastArt.pixels(texture)
	var read:=Time.get_ticks_usec()''')
    t=edit(t,'\treturn img','''	var pair:Array=FastArt._published.get(texture.get_instance_id(),[])
	measure.append({"kind":"layer","asset":asset.get("asset_key",""),"tex":texture.get_instance_id(),"shared":pair.size()==3,
			"path":str(pair[1]).right(14) if not pair.is_empty() else "","width":img.get_width(),"height":img.get_height(),
			"open":found-started,"pixels":read-found,"copy":Time.get_ticks_usec()-read})
	return img''')
    s=s[:left]+'static var measure:=[]\n'+t+s[end:]
    s=edit(s,'\t\timg=FastArt.resize_for_page(img,rect.size)','''		var tick:=Time.get_ticks_usec()
		var reused:int=FastArt.resizes.reused
		img=FastArt.resize_for_page(img,rect.size)
		var end:=Time.get_ticks_usec()
		measure.append({"kind":"resize","elapsed":end-tick,"hit":FastArt.resizes.reused!=reused})''')
    s=edit(s,'\tif FastMask.composite(dst,img,rect,clip,opacity):','''	var before:=Time.get_ticks_usec()
	if FastMask.composite(dst,img,rect,clip,opacity):
		measure.append({"kind":"blend","elapsed":Time.get_ticks_usec()-before,"area":clip.get_area()})''')
    s=edit(s,'\tvar img:Image=selected.get_image() if selected!=null else catalog._image(path)','''	var mark:=Time.get_ticks_usec()
	var img:Image=selected.get_image() if selected!=null else catalog._image(path)
	var downloaded:=Time.get_ticks_usec()''')
    s=edit(s,'\tmask_cache[cache_key]=img','''	measure.append({"kind":"mask","read":downloaded-mark,"conversion":Time.get_ticks_usec()-downloaded,"selected":selected!=null,"known":selected!=null and FastArt._published.has(selected.get_instance_id())})
	mask_cache[cache_key]=img''')
    dest=QA/(tag+'.qa.pck')
    safe_write(dest,pk.encode(h,{k:s.encode()}))
    t=story_source(False,False)
    t=edit(t,'\tdata.baseline=false','\tif not ProjectSettings.load_resource_pack("'+dest.as_posix()+'"):\n\t\tget_tree().quit(83)\n\t\treturn\n\tdata.baseline=false')
    t=edit(t,'\tdata.motion_cache=','''	data.cost=load("res://formal/ot_approx_transition_adapter.gd").measure
	data.motion_cache=''')
    r=run_case(tag,'ot',t.encode(),198)
    assert r['ok'] and r['cost']
    explain(tag)
def explain(tag):
    r=load(QA/'windows'/tag/'ot/result.json')
    i=0
    for e in r['cost']:
        if e['kind']=='layer':
            i+=1
            print('\n',i,e['asset'].split('/')[-1],str(e['tex'])[-6:],e['shared'],'open',e['open'],'read',e['pixels'],'copy',e['copy'],end=' ')
        elif e['kind']=='mask':print('\n',e)
        else:print(e['kind'],e['elapsed'],'*'if e.get('hit') else '',end=' ')
    print()
if __name__=='__main__':trace(sys.argv[1])
