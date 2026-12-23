"""Check first-title idle completion, immutable maps, domain clear, real file and mode resets."""
import shelf_test as base
from shelf_test import *

def test(tag):
    src=base.WAIT
    src=edit(src,'\tarmed=true','''	var warm=get_node_or_null("/root/WinglessBoot/WarmPortrait")
	if not check(is_instance_valid(warm),"warm"):
		finish()
		return
	for i in 90:
		if not warm.is_processing() and not warm._pending:break
		await get_tree().process_frame
	data.modules=warm._hold.keys()
	check(not warm._pending and warm._hold.size()==9,"inert scripts")
	for path:String in data.modules:
		check(ResourceLoader.has_cached(path) and is_same(load(path),warm._hold[path]),"memory "+path)
	var io=load("res://motion/asset_io.gd")
	var ids=load("res://motion/identity.gd")
	var geometry=load("res://fast/geometry.gd")
	var face=load("res://motion/faces/companion.gd")
	var profiles=load("res://fast/portraits.gd")
	var catalog:Dictionary=io._verified_catalog
	check(not catalog.is_empty() and catalog.is_read_only() and catalog.images.is_read_only(),"sealed")
	check(not ids._index.is_empty() and not geometry._directory.is_empty() and not face._pairs.is_empty() and profiles._tables.has("speech"),"actor tables")
	var prev:String=io._mode
	var cost:=[]
	data.steps=[]
	for mode:String in ["static","low","standard","high","static","standard"]:
		io.configure(mode)
		io.clear()
		data.steps.append([mode,io._mode,io._table.size(),io._lru.size(),io._header_state,io._attempted,io._used])
		check(io._table.is_empty() and io._lru.is_empty() and io._header_state==0 and not io._attempted and io._used==0,"cleared "+str(cost.size())+" "+mode)
		var t:=Time.get_ticks_usec()
		var ok:bool=io.available()
		cost.append(Time.get_ticks_usec()-t)
		data.steps.append([ok,io._mode,io._table.size(),io._header_state,io._attempted,is_same(catalog,io._table)])
		if mode=="static":
			check(not ok and io._header_state==0 and not io._attempted,"off "+str(cost.size()))
		else:
			check(ok and io._header_state==1 and io._attempted and is_same(catalog,io._table),"reverified "+str(cost.size())+" "+mode)
	io.configure(prev)
	data.cost=cost
	armed=true''')
    base.WAIT=src
    base.test(tag)
    r=load(QA/'windows'/tag/'idle/result.json')
    assert len(r['modules'])==9 and r['ok']
    print(len(r['modules']),r['cost'])
if __name__=='__main__':test(sys.argv[1])
