"""Pack the exact steps recovered by the production catalog, without option decisions."""
from paths import *
from overlay import read,edit,add
from compression import zstd

def install(src,new):
    folder=QA/'runs/menubase02'
    meta=json.loads((folder/'result.json').read_bytes())
    assert meta['ok'] and meta['release'] and meta['menus']['selected']==44
    assert meta['version']=='5e470357d34227d05870edaaea0ba2169c37b5cca5af51dca26f69510b68f5d0'
    raw=(folder/'rows.bin').read_bytes()
    assert sha(raw)==meta['menus']['pins']=='c484a84c913dd9b7672b44830f11db7d4dc5858557b0b9c3008c938ac8b8dc03'
    blob=zstd.compress(raw,level=13)
    assert zstd.decompress(blob)==raw
    pin=[len(blob),sha(blob),len(raw),sha(raw),44]
    new['fast/menu.bin']=blob
    new['fast/menus.gd']=edit(read('fast/menus.gd'),'@PIN@',json.dumps(pin,separators=(',',':'))).encode()
    k='formal/flow_route_choices.gd'
    s=add(new.get(k,src[k]).decode().replace('\r\n','\n'),'const StepIndex := preload("res://fast/menus.gd")\n')
    for source,name,old in [('OT','name','scene'),('OTA','scene','doc')]:
        original='\tvar '+old+' := store.load_scene("'+source+'", '+name+')\n\tvar step := store.step_at('+old+', site.step)'
        s=edit(s,original,'\tvar step:=StepIndex.find(store,"'+source+'",'+name+',site.step)\n\tif step.is_empty():\n\t\tvar '+old+' := store.load_scene("'+source+'", '+name+')\n\t\tstep=store.step_at('+old+', site.step)')
    new[k]=s.encode()
