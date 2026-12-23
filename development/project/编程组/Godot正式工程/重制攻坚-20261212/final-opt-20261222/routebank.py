"""Validated step permutation and inserted cues. No gameplay state in the bank."""
from paths import *
from overlay import read,edit,add
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
import re

BANK=QA/'instructions'
SUPPORT=['formal/'+n+'.gd' for n in ('session_cues','ot_whole_owner_plan','manuscript','manuscript_pin','session_cue_packs')]
def bake(label):
    check_root()
    lower_priority()
    source=QA/'runs'/label
    report=json.loads((source/'result.json').read_bytes())
    assert report['ok'] and report['release'] and report['version']==digest(GAME/PCK)
    pk,_,_=pck();runtime=pk.parse((GAME/PCK).read_bytes())
    support={k:sha(runtime[k])for k in SUPPORT}
    r=report['instructions']
    meta=json.loads((source/'instructions.json').read_bytes())
    assert meta['catalog']==digest(SRC/'formal_data/session-cue-catalog-r01.bin')
    assert meta['manuscript']==digest(SRC/'formal_data/manuscript-r01/supplement.json')
    assert not r['errors'] and r['count']==len(meta['rows'])==453 and r['steps']==156660
    payload=(source/'instructions.dat').read_bytes()
    buf=bytearray(b'WFO-projection1\0')
    book={};proof={}
    def tighten(entry):
        key,v=entry
        pin,addon,steps,offset,n,z,sig,ref=v
        old=payload[offset:offset+n]
        raw=zstd.decompress(old)
        assert len(raw)==z<=67108864 and sha(raw)==sig
        frame=min(old,zstd.compress(raw,level=15),key=len)
        assert zstd.decompress(frame)==raw
        return key,[pin,addon,steps],frame,z,ref
    with ThreadPoolExecutor(4)as pool:
        for k,root,frame,decoded,expected in pool.map(tighten,sorted(meta.pop('rows').items()),buffersize=8):
            book[k]=root+[len(buf),len(frame),decoded,sha(frame)]
            proof[k]=expected
            buf.extend(frame)
    index=json.dumps(book,ensure_ascii=False,separators=(',',':')).encode()
    data=zstd.compress(index,level=14)
    meta.update(base=PIN,version=report['version'],sha=sha(buf),index=[len(data),sha(data),len(index),len(book)],support=support)
    safe_write(BANK/'projection.dat',buf)
    safe_write(BANK/'scenes.idx',data)
    save_json(BANK/'results.json',proof)
    save_json(BANK/'header.json',meta)
    print(len(buf),len(data),sha(buf))

def install(old,new):
    meta=json.loads((BANK/'header.json').read_bytes())
    direct=old|new
    rows=(BANK/'scenes.idx').read_bytes()
    catalog=(BANK/'projection.dat').read_bytes()
    assert meta['base']==PIN and meta['sha']==sha(catalog) and meta['index'][1]==sha(rows)
    assert all(sha(direct[k])==v for k,v in meta['support'].items())
    script=read('fast/route.gd')
    for mark,field in [('PIN','index'),('ABI','abi'),('CUES','catalog'),('PREVIOUS','predecessors'),('PLANS','plans'),('SUPPLEMENT','manuscript')]:
        script=edit(script,'@'+mark+'@',json.dumps(meta[field],separators=(',',':')))
    new['fast/route.gd']=script.encode()
    new['fast/projection.dat']=catalog
    new['fast/scenes.idx']=rows
    key='formal/session.gd'
    text=add(direct[key].decode(),'const FastRoute:=preload("res://fast/route.gd")\n')
    text=edit(text,'\tvar projection := _cues.apply(scene, whole, addition)','''	var projection:Dictionary={}
	if ref.source in ["OT","OTR"]:
		var known:Dictionary=_store._scene_files.get(ref.source,{}).get(ref.scene,{})
		projection=FastRoute.lookup(_cues,scene,known.get("sha256",""),whole,addition)
	if projection.is_empty():
		projection=_cues.apply(scene,whole,addition)
	else:
		_cues.last_error=""''')
    text=edit(text,'\tfor scene: String in OPTIONAL_INITIAL_TAIL_TARGETS:\n\t\tvar route: Dictionary = _cues.whole_plan.scene_pin(scene).get("initial_source_route", {})','''	var current:=FastRoute.version(_cues)
	for scene: String in OPTIONAL_INITIAL_TAIL_TARGETS:
		if current and FastRoute.PREDECESSORS.has(scene):
			if FastRoute.PREDECESSORS[scene]==_reference.scene:
				targets.append(scene)
			continue
		var route: Dictionary = _cues.whole_plan.scene_pin(scene).get("initial_source_route", {})''')
    new[key]=text.encode()
if __name__=='__main__':bake(sys.argv[1])
