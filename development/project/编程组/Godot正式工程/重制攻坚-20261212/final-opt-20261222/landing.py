"""Exercise the first title frame and player handoff with actual window input."""
from routes import *
from profile_motion import identity
from launchbench import patch

DRIVE='''var base_title:Node
var _times:=[]
var _tick:=0

func elapsed()->void:
	var now:=Time.get_ticks_usec()
	if _tick>0 and now-_tick>65000:
		_times.append([_tick,now-_tick])
	_tick=now

func drive()->void:
	var win:=get_tree().root
	get_tree().process_frame.connect(elapsed)
	data.stalls=_times
	if not check(await wait_until(func()->bool:return is_instance_valid(base_title) and base_title.is_node_ready(),17000),"title"):
		finish()
		return
	data.title=Time.get_ticks_usec()
	await RenderingServer.frame_post_draw
	data.drawn=Time.get_ticks_usec()
	var tip:Button=base_title._artwork.get_node("Menu/Button1")
	if not check(tip.is_visible_in_tree() and not tip.disabled,"menu"):
		finish()
		return
	tip.pressed.connect(func()->void:data.pressed=Time.get_ticks_usec())
	data.intent=Time.get_ticks_usec()
	await click(tip.get_global_rect().get_center())
	data.clicked=Time.get_ticks_usec()
	if not check(data.has("pressed"),"begin"):
		finish()
		return
	if scenario=="cancel":
		for pressed:bool in [true,false]:
			var key:=InputEventKey.new()
			key.keycode=KEY_ESCAPE
			key.physical_keycode=KEY_ESCAPE
			key.pressed=pressed
			win.push_input(key)
			await get_tree().process_frame
		data.cancelled=Time.get_ticks_usec()
	var cutoff:=Time.get_ticks_msec()+64000
	var skip_at:=0
	while Time.get_ticks_msec()<cutoff:
		if is_instance_valid(base_title):
			var early=base_title._opening
			if early.active() and not data.has("early"):data.early=Time.get_ticks_usec()
			if early.first_opening_media_ready() and not data.has("first_media"):
				data.first_media=Time.get_ticks_usec()
				skip_at=Time.get_ticks_msec()+610
			if skip_at>0 and Time.get_ticks_msec()>=skip_at and early.active() and not early.ready_to_handoff():
				await click(Vector2(642,413),MOUSE_BUTTON_RIGHT)
				skip_at=Time.get_ticks_msec()+800
				data.skip=Time.get_ticks_usec()
			if is_instance_valid(base_title) and early.ready_to_handoff() and not data.has("handoff"):
				data.handoff=Time.get_ticks_usec()
		if is_instance_valid(game) and game.is_node_ready():
			if not data.has("ready"):data.ready=Time.get_ticks_usec()
			if game._title_data_initialized and not data.has("admitted"):data.admitted=Time.get_ticks_usec()
			if game._title_data_initialized and game._available:
				armed=true
				if scenario=="cancel":
					await wait_s(.65)
					check(game.all_ages_enabled() and not game._playing and game._overlay==null and game._ui.artwork.is_visible_in_tree(),"cancelled")
					finish()
					return
			if game._playing:
				if game._h12_chapter.visible:
					game._h12_chapter.release()
				elif game._presentation.movie_active():
					if not data.has("player_movie"):
						data.player_movie=Time.get_ticks_usec()
						skip_at=Time.get_ticks_msec()+580
					elif Time.get_ticks_msec()>=skip_at:
						await click(Vector2(642,413),MOUSE_BUTTON_RIGHT)
						skip_at=Time.get_ticks_msec()+780
				elif _line():
					await RenderingServer.frame_post_draw
					data.first=Time.get_ticks_usec()
					data.all_ages=game.all_ages_enabled()
					if check(data.all_ages and _location()==["OT","s01_01a.sob","line-13"],"first") and await mark("start"):
						await wait_s(.46)
						check(_line() and game._title_data_initialized and game._available,"steady")
						await home()
					finish()
					return
		await get_tree().process_frame
	check(false,"limit")
	finish()
'''
def code_for(base=False,helper=None):
    t=script_for('journey')
    t=t[:t.index('func drive()->void:')]+DRIVE+'\n\n'+t[t.index('func home('):t.index('func opening(')]
    t=edit(t,'if n.scene_file_path=="res://formal/player.tscn":game=n)',
     'if n.scene_file_path=="res://formal/title_startup.tscn":base_title=n\n\t\tif n.scene_file_path=="res://formal/player.tscn":game=n)')
    t=edit(t,'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    return identity(diagnose(t),base,helper)
def run(label,*options):
    base='--base' in options
    mode='cancel' if '--cancel' in options else 'enter'
    flags=[q for q in options if not q.startswith('--')]
    prior=next((v.split('=',1)[1] for v in options if v.startswith('--prior=')),None)
    def seed(out):
        from cold import warm_from
        assert re.fullmatch('[a-zA-Z0-9_-]+',prior)
        warm_from(out,QA/'windows'/prior/'enter')
    helper=patch(label,flags) if flags else None
    assert not base or not helper
    render=next((v.split('=',1)[1] for v in options if v.startswith('--render=')),'opengl3')
    r=run_case(label,mode,code_for(base,helper).encode(),98,seed=seed if prior else None,base=base,render=render,extra={'STORY_MODE':'live','WFO_MOUNT':'1'})
    print(label,{k:round(val/1000) for k,val in r.items() if type(val)==int},'stalls',[[int(a/1000),int(b/1000)] for a,b in r['stalls'] if b>120000])
    if mode=='enter':
        assert r['all_ages'] and r['checks']['steady'] and r['checks']['home'] and (r.get('first_media') or r.get('player_movie'))
        assert r['cards'][0]['audio_keys'].get('voice') and r['cards'][0]['audio_keys'].get('bgm')
if __name__=='__main__':run(*sys.argv[1:])
