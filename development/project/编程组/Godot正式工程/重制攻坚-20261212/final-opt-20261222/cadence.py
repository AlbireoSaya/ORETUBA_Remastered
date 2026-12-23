"""Observe Windows pacing at the same live portrait. Does not save settings."""
from profile_motion import *

EXTRA='''var render_start:=0
func timing_begin()->void:
	render_start=Time.get_ticks_usec()

func _pacing()->void:
	var original:=DisplayServer.window_get_vsync_mode()
	var cap:=Engine.max_fps
	data.pacing={"vsync":original,"fps":cap,"hz":DisplayServer.screen_get_refresh_rate(get_window().current_screen),"low":OS.low_processor_usage_mode,"modes":[]}
	if not check(is_safe() and _line() and _step()=="line-250","live-pose"):return
	RenderingServer.frame_pre_draw.connect(timing_begin)
	for mode:Array in [[original,cap],[DisplayServer.VSYNC_ENABLED,0],[DisplayServer.VSYNC_DISABLED,60],[DisplayServer.VSYNC_DISABLED,120],[DisplayServer.VSYNC_ENABLED,120],[original,cap]]:
		DisplayServer.window_set_vsync_mode(mode[0])
		Engine.max_fps=mode[1]
		await settle(8)
		var samples:=[]
		var tick:=Time.get_ticks_usec()
		var last:=tick
		while Time.get_ticks_usec()-tick<1650000:
			await RenderingServer.frame_post_draw
			var now:=Time.get_ticks_usec()
			samples.append([now-last,now-render_start])
			last=now
		if not is_safe() or not _line() or _step()!="line-250":
			check(false,"pacing-lost-pose")
			return
		data.pacing.modes.append({"vsync":DisplayServer.window_get_vsync_mode(),"fps":Engine.max_fps,"draws":samples,"focus":get_window().has_focus()})
		report()
	RenderingServer.frame_pre_draw.disconnect(timing_begin)
'''

def exercise(label,*args):
    script=story_source(False,False)
    script=edit(script,'\t\tif not await title_back():break','\t\tawait _pacing()\n\t\tif not await title_back():break')
    r=run_case(label,'ot',(script+'\n'+EXTRA).encode(),154,foreground='--foreground' in args)
    d=r['pacing']
    print(d['hz'],d['low'])
    for opt in d['modes']:
        times=opt['draws']
        frame=sorted(t[0]/1e3 for t in times)
        draw=sorted(t[1]/1e3 for t in times)
        print(opt['vsync'],opt['fps'],opt['focus'],'actual',round(1000/statistics.mean(frame),1),
              'P50/95',[round(frame[int(p*len(frame))],2) for p in (.5,.95)],'draw',round(statistics.median(draw),2))
    assert len(d['modes'])==6
if __name__=='__main__':exercise(*sys.argv[1:])
