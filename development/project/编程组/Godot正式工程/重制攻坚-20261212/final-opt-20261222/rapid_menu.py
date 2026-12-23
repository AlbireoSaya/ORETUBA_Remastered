"""Cold and re-entry tests for the real early title, no menu actions synthesized."""
from landing import *
EARLY=r'''
# Sample the first visible admission before reading the optional UI fields.
func drive()->void:
	get_tree().process_frame.connect(elapsed)
	data.stalls=_times
	if not check(await wait_until(func()->bool:return is_instance_valid(base_title) and base_title.is_node_ready(),14000),"title"):
		finish()
		return
	await RenderingServer.frame_post_draw
	data.drawn=Time.get_ticks_usec()
	var early:Button=base_title._artwork.get_node("Products" if scenario=="intro" else "Menu/Button5")
	if not check(early.is_visible_in_tree() and not early.disabled,"clickable"):
		finish()
		return
	early.pressed.connect(func()->void:data.hit=Time.get_ticks_usec(),CONNECT_ONE_SHOT)
	await click(early.get_global_rect().get_center())
	if not check(data.has("hit"),"pressed"):
		finish()
		return
	if scenario=="intro":
		if not check(await wait_until(func()->bool:return is_instance_valid(base_title) and base_title._title._buttons.has("prelude-intake")),"early products"):
			finish()
			return
		await RenderingServer.frame_post_draw
		var first:Button=base_title._title._buttons["prelude-intake"]
		data.card=Time.get_ticks_usec()
		first.pressed.connect(func()->void:data.pressed=Time.get_ticks_usec())
		await click(first.get_global_rect().get_center())
		if not check(data.has("pressed"),"choose prelude"):
			finish()
			return
	if not check(await wait_until(func()->bool:return is_instance_valid(game) and game.is_node_ready() and game._available and game._title_data_initialized,32000),"ready"):
		finish()
		return
	data.admitted=Time.get_ticks_usec()
	data.all_ages=game.all_ages_enabled()
	if not check(data.all_ages,"age"):
		finish()
		return
	if scenario=="intro":
		if not check(await wait_until(func()->bool:return game._playing and game._prelude_active(),18000),"prelude"):
			finish()
			return
		await RenderingServer.frame_post_draw
		data.opened=Time.get_ticks_usec()
		check(game.get_node_or_null("Gallery")==null and game._ui._album==null and not game._ui.is_gallery(null) and not game._motion_bridge._in_gallery(),"unrelated title path")
		check(game._prelude_opening.get_script().resource_path=="res://formal/prelude_opening.gd" and game._prelude_opening.get_parent()==game and game._title_has_prelude and game._prelude_entry_ready,"script")
		await wait_s(1.1)
		check(game._playing and game._prelude_active(),"retained")
		await home()
	else:
		data.album=[]
		var owner:=0
		for visit in 2:
			if visit:
				await click(game._ui.artwork.get_node("Menu/Button5").get_global_rect().get_center())
			if not check(await wait_until(func()->bool:return game._overlay!=null and game._overlay.name=="Gallery" and game._overlay.is_visible_in_tree(),12900),"shown "+str(visit)):
				finish()
				return
			await RenderingServer.frame_post_draw
			var gallery:Control=game._overlay
			var local:=Time.get_ticks_usec()
			data.album.append([local,gallery.get_index(),game._ui.capture.get_index(),gallery._items.size()])
			if not visit:
				data.opened=local
				owner=gallery.get_instance_id()
			if not check(owner==gallery.get_instance_id() and game.get_node("Gallery")==gallery and gallery==game._ui.gallery and gallery.get_index()+1==game._ui.capture.get_index() and gallery._host==game and gallery._all_ages and game._motion_bridge._in_gallery(),"gallery "+str(visit)):
				finish()
				return
			await wait_s(.36)
			game._close_overlay()
			await wait_s(.34)
			if not check(game._overlay==null and not game._playing and not gallery.visible and not game._motion_bridge._in_gallery() and game._ui.artwork.is_visible_in_tree(),"back "+str(visit)):
				finish()
				return
	var shelf=load("res://fast/shelf.gd")
	if shelf.has_method("obtain"):
		for key:String in shelf._classes:
			check(shelf._classes[key].resource_path==key and not shelf._issued.has(key) and not shelf._pending.has(key),"once "+key)
	finish()
'''
def run(label,case='gallery'):
    assert case in ('gallery','intro')
    t=code_for()
    t=t[:t.index('func drive()')]+EARLY+'\n'+t[t.index('func home('):]
    r=run_case(label,case,t.encode(),104,extra={'STORY_MODE':'live','WFO_MOUNT':'1'})
    assert r['all_ages'] and r['opened']>r['drawn'] and r['hit'] and (r.get('pressed') if case=='intro' else len(r['album'])==2)
    print(label,{k:round(val/1000) for k,val in r.items() if type(val)==int},r.get('album'),[[int(a/1000),int(b/1000)]for a,b in r['stalls']if b>115000])
if __name__=='__main__':run(*sys.argv[1:])
