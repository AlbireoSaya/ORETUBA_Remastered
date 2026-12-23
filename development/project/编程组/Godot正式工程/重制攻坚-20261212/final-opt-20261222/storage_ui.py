"""Exercise the real six-row UI with all 20 pages of private test data."""
from saves import *
import struct
from statistics import median
DO='''func files_ui()->void:
	var ui=game._ui
	var menu=ui.storage
	var hub=ui.system_hub
	var target:="OT:s01_10b.sob"
	if not check(await _to_chapter(target),"initial"):return
	if not check(await _advance_to(target,"line-250",.62),"anchor"):return
	if not await mark("before"):return
	var begin:=Time.get_ticks_usec()
	ui._story_action("存档")
	data.enter_us=Time.get_ticks_usec()-begin
	await wait_s(.4)
	if not check(game._overlay==game._slots and menu.is_visible_in_tree() and menu.bank==0 and menu.key_at(0)=="slot-01","menu"):return
	if not check(menu._slots[0].is_empty() and not menu._primary.disabled and not menu._slots[1].is_empty(),"vacant"):return
	var old:String=menu._slots[1].get("hash",PackedByteArray()).hex_encode()
	data.seed=[old.length(),menu._slots[1].has("texture"),menu._newest,menu._slots[1].get("preview_hidden",false)]
	if not check(old.length()==64 and menu._slots[1].has("texture") and menu._newest==1,"seed"):return
	var capture:PackedByteArray=hub._capture
	var tex:=Image.new()
	if not check(tex.load_jpg_from_buffer(capture)==OK and tex.get_width()==480,"thumb"):return
	data.jpeg=[tex.get_width(),tex.get_height(),capture.size()]
	data.pages=[]
	for page in range(1,20):
		begin=Time.get_ticks_usec()
		menu._change_page(1)
		var cost:=Time.get_ticks_usec()-begin
		data.pages.append(cost)
		await RenderingServer.frame_post_draw
		if not check(menu._page_index()==page and menu._newest==1 and menu._slots[page*6+5].has("texture") and menu._slots[page*6].hash.hex_encode()==old,"page"+str(page)):return
	menu._change_page(-19)
	if not check(menu._page_index()==0 and menu._selected==0,"back"):return
	await wait_s(.28)
	await press(menu._primary)
	if not check(game.has_node("SystemSheet"),"confirm"):return
	await press(game.get_node("SystemSheet").accept)
	await wait_s(.25)
	var record:Dictionary=game._read_slot("slot-01")
	if not check(record.get("payload",{}).has("bookmark") and menu._slots[0].sequence==1 and menu._slots[0].get("thumbnail")==capture and menu._newest==0,"saved"):return
	for bank in [1,2,0]:
		menu._switch_bank(bank)
		await wait_s(.12)
		if not check(menu.bank==bank and menu._slots[0].has("texture"),"bank"+str(bank)):return
	if not check(menu._newest==0 and menu._selected==0 and menu._slots[0].has("texture"),"newest"):return
	game._close_overlay()
	await wait_s(.39)
	await click(Vector2(644,416))
	await wait_s(.7)
	if not check(_line() and _step()!="line-250","leave"):return
	ui._story_action("读档")
	await wait_s(.45)
	if not check(game._overlay==game._slots and menu.bank==0 and menu._selected==0 and not menu._primary.disabled,"load"):return
	await press(menu._primary)
	if game.has_node("SystemSheet"):
		await press(game.get_node("SystemSheet").accept)
	if not check(await wait_until(func()->bool:return game._overlay==null and _line() and _scene()==target and _step()=="line-250",4900),"restored"):return
	await wait_s(.55)
	if not await mark("after"):return
	await home()
'''

def seed_slots(out):
    cleared(out)
    donor=QA/'windows'/'xsave02out'/'transfer'
    assert load(donor/'result.json')['ok']
    raw=(donor/PROFILE/'formal-saves-cleared'/'quick.a.save').read_bytes()
    assert len(raw)==96730
    i=raw.index(b'saved_msec\x00\x00\x02\x00\x01\x00')+16
    stamp=struct.unpack_from('<Q',raw,i)[0]
    assert i+8<=12+struct.unpack_from('<I',raw,4)[0] and stamp==1797962831496
    for n,key in enumerate(['slot-%02d'%i for i in range(2,121)]+['quick']):
        updated=raw[:i]+struct.pack('<Q',stamp-n)+raw[i+8:]
        safe_write(out/PROFILE/'formal-saves-cleared'/(key+'.a.save'),updated)

def test(name,base=False):
    code=script_for('journey')
    source=code[:code.index('\tmatch scenario:')]+'\tawait files_ui()\n\tfinish()\n\n'
    source+=code[code.index('func home('):code.index('func opening(')]
    source+=code[code.index('func _to_chapter('):code.index('func _log_jump(')]
    source=diagnose(versioned(source+DO,base))
    r=run_case(name,'manual',source.encode(),214,base=base,seed=seed_slots,extra={'STORY_MODE':'live'})
    assert r['ok'] and len(r['pages'])==19 and r['all_ages']
    a,b,_=r['cards']
    for key in ('position','kind','body','cursor','background','layers','order','audio_keys','bridge_mode'):
        assert a[key]==b[key],key
    print(name,base,r['enter_us'],int(median(r['pages'])),max(r['pages']),r['jpeg'],flush=True)
if __name__=='__main__':test(sys.argv[1],'--base' in sys.argv)
