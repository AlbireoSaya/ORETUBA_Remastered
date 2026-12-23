"""Measure the first presentation after boot, and separate Draw from main-thread time."""
from profile_motion import *
import re
from take_evidence import PROFILE
def warm_from(out,prior):
    before=prior/PROFILE/'shader_cache'
    target=out/PROFILE/'shader_cache'
    assert before.resolve(True)==before and before.is_relative_to(QA) and target.is_relative_to(QA) and not target.exists()
    total=0
    for name in before.rglob('*.cache'):
        assert name.resolve(True)==name and name.stat().st_nlink==1
        data=name.read_bytes()
        total+=len(data)
        assert total<90*2**20
        safe_write(target/name.relative_to(before),data)
    assert total>0
def single(label,base=False,uncap=False,prior=None,helper=None,mode='ot',heat=False,early=False):
    t=story_source(base,False)
    t+='\n\n'+(HERE/'shader_warm.gdpart').read_text('utf8').replace('@PRESENT@','true' if heat else 'false')
    t=edit(t,'\tdrive.call_deferred()','\tRenderingServer.frame_post_draw.connect(_frame_timing)\n\tdrive.call_deferred()')
    t=edit(t,'\tawait wait_s(.65)','\tdata.ready=Time.get_ticks_usec()\n\tdata.longest=_longest\n\tawait wait_s(.65)')
    if early:t=edit(t,'\t\t_schedule_heat.call_deferred()','\t\t_schedule_heat.call_deferred()\n\t\tif get_tree().root.get_child(-1).has_method("_request_player"):get_tree().root.get_child(-1)._request_player.call_deferred()')
    if helper:
        t=edit(t,'\tdata.baseline=false','\tif not ProjectSettings.load_resource_pack("'+helper.as_posix()+'"):\n\t\tget_tree().quit(83)\n\t\treturn\n\tdata.baseline=false')
    t=edit(t,'func trace()->void:', '''var pre_clock:=0
func before_draw()->void:
	pre_clock=Time.get_ticks_usec()

func trace()->void:''')
    t=edit(t,'current.changes.size(),changed])','current.changes.size(),changed,now-pre_clock])')
    t=edit(t,'\tdata.visits={}','''	RenderingServer.frame_pre_draw.connect(before_draw)
	data.vsync=[DisplayServer.window_get_vsync_mode(),Engine.max_fps]
	%s
	data.visits={}'''%('DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)\n\tEngine.max_fps=120'if uncap else 'pass'))
    def seed(out):
        cleared(out)
        if prior:warm_from(out,QA/'windows'/prior/mode)
    result=run_case(label,mode,t.encode(),210,seed=seed,base=base)
    visit=result['visits'][mode]
    frames=visit['draws']
    def ms(v):return round(v/1000,1)
    stats={'vsync':result['vsync'],'n':len(frames),'duration':ms(visit['end']-visit['entry']),
        'boot':[ms(result.get(k,0)) for k in ('first_draw','before_warm','warm_ready','after_warm','ready','longest')],
        'entry':ms(visit['opened']['us']-visit['entry']),'restore':ms(visit.get('restore_return',0)-visit.get('restore_start',0)),
        'median':ms(statistics.median(row[2] for row in frames)),
        'draw_median':ms(statistics.median(row[6] for row in frames)),
        'max_draw':ms(max(row[6] for row in frames)),
        'spikes':[[row[3],ms(row[2]),ms(row[6])]for row in sorted(frames,key=lambda r:-r[2])[:7]],'art':result.get('art')}
    print(label,stats,flush=True)
    save_json(QA/'windows'/label/'summary.json',stats)
    return result
if __name__=='__main__':
    single(sys.argv[1],base='--base' in sys.argv,uncap='--uncap' in sys.argv,prior=sys.argv[sys.argv.index('--prior')+1] if '--prior' in sys.argv else None)
