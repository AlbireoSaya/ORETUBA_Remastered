"""Inspect all-age chapter availability and enter offered chapters in the Windows player.
A fresh private user folder is used per batch. No screenshots, story text or saves exported.
"""
from routes import *
from collections import Counter
import argparse,statistics

ROUTE='''var observation:={}

func _step_event(state:Dictionary)->void:
	if not observation.is_empty():
		observation.procedures.append([Time.get_ticks_usec()-observation.began,state.get("kind",""),_location()])

func _receipt_event(receipt:Dictionary)->void:
	if not observation.is_empty():
		observation.completions.append([Time.get_ticks_usec()-observation.began,receipt.get("kind",""),_location()])

func _audit_entries()->void:
	game.state_changed.connect(_step_event)
	game.presentation_completed.connect(_receipt_event)
	var settle:=clampi(int(OS.get_environment("STORY_SETTLE")),1200,60000)
	var rows:Array=game.progress_chapters()
	data.catalog={}
	data.entries=[]
	data.reject=[]
	var options:=OS.get_environment("STORY_OPTIONS")
	var select:=options.split(",")
	var first:=int(OS.get_environment("STORY_FIRST"))
	var limit:=int(OS.get_environment("STORY_LIMIT"))
	var permitted:=[]
	for item:Dictionary in rows:
		if not item.has("id"):continue
		var id:String=item.id
		if data.catalog.has(id):continue
		var valid:bool=not game.age_chapter_locked(id) and item.get("available",false)
		var row:={"kind":item.get("kind","?"),"available":item.get("available",false),"allowed":valid}
		if valid:
			var offer:Dictionary=game.chapter_offer(id)
			var picked:Dictionary=game._session.cleared_chapter_selection(id,"cleared")
			row.resolved=offer.get("available",false) and picked.get("available",false)
			if picked.get("kind")=="bookmark" and row.resolved:
				var ticket:Dictionary=picked.bookmark
				var reference:Dictionary=ticket.runtime.reference
				row.stage_safe=_allowed(ticket.presentation.get("stage",{})) and not game.age_reference_locked(reference) and not game._age_rating.scene_locked(reference)
				row.valid=game._valid_bookmark(ticket)
				row.step=reference.get("step","")
			if row.resolved and row.get("stage_safe",true) and (options=="" or id in select or id.get_slice(":",0) in select):
				permitted.append(id)
		data.catalog[id]=row
	data.permitted=permitted.size()
	if not check(data.catalog.size()>20 and game.all_ages_enabled(),"listed"):return
	if limit<=0:return
	var until:=mini(first+limit,permitted.size())
	for ordinal:int in range(first,until):
		var id:String=permitted[ordinal]
		if not await _title_ready():check(false,"release-"+str(ordinal));return
		if not check(game.all_ages_enabled() and not game.age_chapter_locked(id),"eligible-"+str(ordinal)):return
		var item:={"id":id,"n":ordinal,"kind":data.catalog[id].kind}
		data.entries.append(item)
		game._open_title_flow("common")
		await get_tree().process_frame
		if game._overlay!=game._navigation or not game._navigation.cleared_catalog_available():
			check(false,"navigation-"+str(ordinal))
			return
		var nav=game._navigation
		nav.set_cleared_catalog_expanded(true)
		var card:Dictionary=nav._catalog_slot(id)
		nav._choose_slot(card)
		if not nav.has_confirmation() or nav._pending_chapter!=id:
			item.reason="chapter confirmation absent or points to another entry"
			data.reject.append(id)
			nav.cancel_confirmation()
			report()
			continue
		nav._begin_restore()
		item.procedures=[]
		item.completions=[]
		item.began=Time.get_ticks_usec()
		observation=item
		var begin:=Time.get_ticks_usec()
		var result:Dictionary=await game.chapter_requested(id)
		if game._overlay==nav and nav.visible:nav.finish_restore(result.ok)
		item.us=Time.get_ticks_usec()-begin
		item.entered=result.get("ok",false)
		if not item.entered:
			item.reason=str(result.get("message","")).left(130)
			data.reject.append(id)
		elif game._playing:
			var tick:=Time.get_ticks_msec()
			while Time.get_ticks_msec()-tick<settle:
				if game._h12_chapter.visible:game._h12_chapter.release()
				if _line() or game._state.get("kind") in ["choice","age_intermission"] or game._presentation.movie_active():break
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			await RenderingServer.frame_post_draw
			item.after=Time.get_ticks_usec()-begin
			item.visible=_location()
			item.state=game._state.get("kind","")
			item.movie=game._presentation.movie_active()
			item.special=game._prelude_active()
			item.overlay=str(game._overlay.name) if is_instance_valid(game._overlay) else ""
			item.line=_line()
			item.blocked=game._status.is_visible_in_tree()
			if item.line:
				var stage:Dictionary=game._presentation._stage.snapshot()
				if not _allowed(stage):check(false,"protected-"+str(ordinal));return
				item.body=str(game._ui.reader.pages.full()).sha256_text()
				item.cursor=game._ui.reader.pages.cursor()
				item.bg=_asset(stage.get("background",{}))
				item.layers={}
				for slot:String in stage.layers:item.layers[slot]=_asset(stage.layers[slot])
		else:
			item.state="returned"
		item.static_mem=OS.get_static_memory_usage()
		observation={}
		if not game.all_ages_enabled():check(false,"changed-mode");return
		report()
	if not check(await _title_ready(),"home"):return
	check(data.entries.size()==until-first,"visited")

func _title_ready()->bool:
	if game._playing:game._show_title()
	for i in 24:
		await get_tree().process_frame
		if game._overlay==game._navigation:game._close_overlay()
		if not game._playing and game._overlay==null and game._ui.artwork.is_visible_in_tree() and not game._confirm.visible:
			await get_tree().process_frame
			return true
	return false
'''
def script(base):
    t=script_for('journey')
    t=t[:t.index('\tmatch scenario:')]+'\tawait _audit_entries()\n\tfinish()\n\n'+ROUTE
    return diagnose(versioned(t,base))
def summary(res):
    entries=res['entries']
    cat=res['catalog']
    print('catalog',len(cat), 'allowed',sum(bool(v.get('allowed')) for v in cat.values()),
          'available',sum(bool(v.get('available')) for v in cat.values()),
          'unset',dict(Counter(k for v in cat.values() for k in ['resolved','valid','stage_safe'] if v.get(k)==False)))
    print('series',dict(Counter(i.split(':')[0] for i,v in cat.items() if v.get('allowed'))),
          'kinds',dict(Counter(v['kind'] for v in cat.values() if v.get('allowed'))))
    if entries:
        timing=sorted(round(i['us']/1000,1) for i in entries if i.get('entered'))
        print('visited',len(entries),'candidates',res['permitted'],'rejected',res['reject'][:20],
             'states',dict(Counter(i.get('state','?') for i in entries)),
             'ms',([timing[int((len(timing)-1)*p)] for p in [.5,.95,1]] if timing else []),flush=True)
def run(tag,base=False,select='',first=0,limit=0,settle=1200):
    assert 0<=first<=1500 and 0<=limit<=500
    params={'STORY_MODE':'live','STORY_FIRST':str(first),'STORY_LIMIT':str(limit),'STORY_OPTIONS':select,'STORY_SETTLE':str(settle)}
    r=run_case(tag,'entries',script(base).encode(),818,base=base,extra=params)
    assert r['baseline']==base and r['all_ages']
    summary(r)
    return r
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tag')
    p.add_argument('--base',action='store_true')
    p.add_argument('--select',default='')
    p.add_argument('--first',type=int,default=0)
    p.add_argument('--limit',type=int,default=0)
    p.add_argument('--settle',type=int,default=1200)
    run(**vars(p.parse_args()))
