from pathlib import Path
import re
Q=Path(__file__).resolve().parent
s=(Q/'longot.gdpart').read_text('utf8')
s=re.sub(r'for n:int in \[.+?\]:', 'for n:int in [1,2]:',s)
s=re.sub(r'var max_lines:int=.+','var max_lines:int=12 if n==1 else 3',s)
s=s.replace('var _mask_steps:=[]','''var _mask_steps:=[]
var _normal_calls:=0
var _leaked:=0
var _tests:={}
const _Recipes:=preload("res://formal/gallery_recall.gd")
func _guard_copy(loc:Dictionary,cmd:Dictionary)->void:
	var p=game._presentation
	if cmd.get("command")=="stage.background" and not _tests.has("legacy"):
		var row:Dictionary=p._catalog.find(loc,cmd.media,"image",false)
		var old:Dictionary=p._catalog.descriptor(row)
		var applied:Dictionary=_Recipes.recover_background(loc,cmd,row,p._catalog,old)
		if not applied.has("image_selection_request"):return
		var changed:=cmd.duplicate(true)
		changed.erase("ot_recall_visit")
		var bad:=cmd.duplicate(true)
		bad.ot_recall_visit.epoch="wrong"
		var retired:=row.duplicate(true)
		retired.files.main="res://media/ab/invalid.jpg"
		_tests.legacy={
			"no_ticket":_Recipes.recover_background(loc,changed,row,p._catalog,old)==old,
			"wrong_epoch":_Recipes.recover_background(loc,bad,row,p._catalog,old)==old,
			"wrong_asset":_Recipes.recover_background(loc,cmd,retired,p._catalog,old)==old,
			"accepted_key":applied.image_selection_request.asset_key}
	if cmd.get("command")=="ot.stage_approx" and not _tests.has("prefix"):
		var bad:=cmd.duplicate(true)
		bad.ot_recall_visit.prefix="wrong"
		var source:=cmd.duplicate(true)
		source.ot_recall_visit.source_sha256="wrong"
		var wrong_visit:=loc.duplicate(true)
		wrong_visit.visit_id="wrong"
		_tests.prefix={
			"wrong_ticket":_Recipes.resolve_body(loc,bad,p._catalog,p._ot_approx_program,p._gallery_prefix).get("reason")=="recall_body_unproved",
			"wrong_source":_Recipes.resolve_body(loc,source,p._catalog,p._ot_approx_program,p._gallery_prefix).get("reason")=="recall_body_unproved",
			"wrong_visit":_Recipes.resolve_body(wrong_visit,cmd,p._catalog,p._ot_approx_program,p._gallery_prefix).get("reason")=="recall_body_unproved"}
''')
s=s.replace('if not _mask_enabled or not game._gallery_recall.active():return','''if not game._gallery_recall.active() and state.get("kind")=="action":
		_normal_calls+=1
		if state.action.has("ot_recall_visit"):_leaked+=1
	if not _mask_enabled or not game._gallery_recall.active():return''')
s=s.replace('var claim:Dictionary=cmd.ot_recall_visit','_guard_copy(game._reference(state),cmd)\n\t\tvar claim:Dictionary=cmd.ot_recall_visit')
s+="""
	data.negatives=_tests
	if not check(_tests.has("legacy") and _tests.has("prefix"),"both-tickets"):return
	var blocked_id:String=ids[1]
	album.cancel()
	if not check(await wait_until(func()->bool:return game._overlay==null and not game._playing),"album-closed"):return
	await press(game._ui.artwork.get_node("Menu/Button4"))
	var nav=game._navigation
	var flow=nav._flow_screen
	if not check(await wait_until(func()->bool:return game._overlay==nav and flow.is_open(),8500),"map-open"):return
	flow._confirm_domain()
	if not check(await wait_until(func()->bool:return not game._progress_modes.busy and nav._history.progress_mode=="personal",23000),"switch-to-personal"):return
	await wait_s(.45)
	await press(flow.get_node("ReturnButton"))
	if not check(await wait_until(func()->bool:return game._overlay==null and not game._playing),"back-personal"):return
	await press(game._ui.artwork.get_node("Menu/Button5"))
	if not check(await wait_until(func()->bool:return game._overlay==album and album.visible),"personal-album"):return
	if not check(album.recall_entry(blocked_id).is_empty(),"locked-card"):return
	game._start_gallery_recall(blocked_id)
	if not check(not game._playing and not game._gallery_recall.active(),"locked-no-replay"):return
	album.cancel()
	if not check(await wait_until(func()->bool:return game._overlay==null and not game._playing),"personal-home"):return
	if not check(game.request_age_mode(true) and game.age_recall_locked(blocked_id),"all-ages-denied"):return
	# Restore the ordinary renderer only after real age and personal locks are checked.
	pr._catalog=original
	pr._np_r10._media._catalog=original
	_normal_calls=0
	await press(game._ui.artwork.get_node("Menu/Button1"))
	var until:=Time.get_ticks_msec()+32000
	while (not _line() or game._h12_chapter.visible) and Time.get_ticks_msec()<until:
		if game._presentation.movie_active():
			await wait_s(.5)
			if game._presentation.movie_active():await click(Vector2(640,421),MOUSE_BUTTON_RIGHT)
		elif game._h12_chapter.visible:await click(Vector2(640,421))
		await wait_s(.2)
	data.ordinary={"scene":_scene(),"step":_step(),"calls":_normal_calls,"leaked":_leaked,"age":game.all_ages_enabled()}
	if not check(_line() and _scene()=="OT:s01_01a.sob" and _normal_calls>0 and _leaked==0 and not game._replay_projection_active(),"normal-new-game"):return
	game._show_title()
	if not check(await wait_until(func()->bool:return not game._playing and not game._gallery_recall.active()),"normal-home"):return
"""
(Q/'denial.gdpart').write_text(s,encoding='utf8',newline='\n')

