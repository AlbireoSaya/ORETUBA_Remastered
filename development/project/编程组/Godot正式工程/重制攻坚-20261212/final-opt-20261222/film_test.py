"""Exercise the installed live FFmpeg player at the capture clock on a private desktop."""
from runtime import *
from collections import defaultdict
from fractions import Fraction
import math,subprocess
NAME='caaec10bbfa7877aa8a0bbccd651f5ee1a1d916f7bf8d6bb1fa5df39169d0e76.mp4'
PROBE=r'''extends Node

var done:Dictionary
var results:=[]
var out:=OS.get_environment("WFO_OUT")


func _ready()->void:
	_go.call_deferred()


func _go()->void:
	var setup:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(out.path_join("test.json")))
	await get_tree().process_frame
	var cls=load("res://formal/presentation_movie.gd")
	if setup.managed:Engine.set_meta(&"wingless_movie_recording",true)
	for spec:Dictionary in setup.cases:
		var node=cls.new()
		add_child(node)
		node.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		done={}
		node.finished.connect(func(value:Dictionary)->void:done=value)
		var start:=Time.get_ticks_usec()
		node.play_file(spec.path,{},{"raster_size":spec.size})
		if setup.prime:
			var v:VideoStreamPlayer=node._video
			v.set_process_internal(false)
			v.notification(NOTIFICATION_INTERNAL_PROCESS)
			v.speed_scale=0.00012
			while node._frame_submissions<1 and Time.get_ticks_usec()-start<500000:
				v.notification(NOTIFICATION_INTERNAL_PROCESS)
				v.speed_scale=0.0
				if node._frame_submissions==0:OS.delay_usec(1000)
			if setup.prime>1:
				OS.delay_msec(int(setup.prime))
				v.notification(NOTIFICATION_INTERNAL_PROCESS)
			v.speed_scale=1.0
			RenderingServer.frame_post_draw.connect(func()->void:v.set_process_internal(true),CONNECT_ONE_SHOT)
		var elapsed:=Time.get_ticks_usec()-start
		if spec.lag>0:OS.delay_msec(int(spec.lag))
		var curve:=[]
		var count:=-1
		for tick in int(spec.ticks):
			if spec.interval>0:OS.delay_usec(int(spec.interval))
			await get_tree().process_frame
			if not node.active():break
			var current:int=node._frame_submissions
			if current!=count:
				curve.append([tick,node._video.stream_position,current,Time.get_ticks_usec()-start])
				count=current
		var sample:={"path":spec.path,"delay":spec.lag,"count":count,"curve":curve,"call_us":elapsed,
			"position":node._video.stream_position,"ticks":spec.ticks,"rate":spec.rate}
		if node.active():node._request_player_skip()
		for tick in 12:
			if not done.is_empty():break
			await get_tree().process_frame
		sample.receipt=done
		node.queue_free()
		await get_tree().process_frame
		results.append(sample)
		var f:=FileAccess.open(out.path_join("result.json"),FileAccess.WRITE)
		f.store_string(JSON.stringify(results,"",true,true))
		f.close()
	get_tree().quit(0)
'''
def run(label,cycles=6,mode='baseline',ticks=124,interval=0,override=-1,prime=0,which=''):
    assert re.fullmatch('[a-z0-9_-]+',label) and mode in ('baseline','managed','all','full')
    folder=QA/'windows'/label
    env=environment(folder)
    env.pop('WINGLESS_FORMAL_TEST_PROFILE',None)
    samples=[]
    for f in sorted((GAME/'formal_data/media').rglob('*.mp4')):
        if which:
            if not f.name.startswith(str(which)):continue
        elif mode!='all' and f.name!=NAME:continue
        v=json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-select_streams','v','-show_entries','stream=r_frame_rate,width,height,nb_frames,duration,start_time',str(f)]))['streams'][0]
        assert abs(float(v['start_time']))<.05
        for lag in ([override] if override>=0 else [0,8,20,40,80] if mode=='baseline' else [0]):
            samples.append(dict(path=f.as_posix(),size=[v['width'],v['height']],rate=v['r_frame_rate'],lag=lag,ticks=ticks if mode!='full' else int(float(v['duration'])*60)+30,n=int(v['nb_frames']),interval=interval))
    assert samples
    cases=samples*cycles
    save_json(folder/'test.json',dict(pck=digest(GAME/PCK),cases=cases,managed=mode!='baseline',prime=prime))
    safe_write(folder/'test.gd',PROBE.encode())
    cmd=[str(GAME/'Wingless.exe'),'--rendering-driver','opengl3','--audio-driver','Dummy','--log-file',(folder/'engine.log').as_posix(),
         '--disable-vsync','--fixed-fps','60','--resolution','1440x1080']
    with seat(),observe_boot(PROBE.encode(),mount='offline'):ok=private(cmd,folder,env,timeout=270)
    problems=errors(folder)
    if not ok or problems:print(ok,problems,(folder/'engine.log').read_text('utf8',errors='replace')[-480:])
    data=json.loads((folder/'result.json').read_bytes())
    counts=defaultdict(list)
    for s,j in zip(data,cases):
        expected=min(j['n'],math.floor(s['position']*float(Fraction(s['rate']))+.000001)+1-(1 if Path(s['path']).name.startswith(('06d1','cb19')) and s['position']>=1/30 else 0))
        if mode=='full':expected=j['n']
        delta=s['count']-expected
        counts[(Path(s['path']).name[:4],int(s['delay']))].append([int(delta),s['curve'][1][0] if len(s['curve'])>1 else None,s['count'],s['receipt'].get('texture_submissions')])
    save_json(folder/'analysis.json',{str(k):v for k,v in counts.items()})
    for k,v in counts.items():print(k,v[:12])
    assert ok and not problems and len(data)==len(cases)
    if mode!='baseline':assert all(s['receipt'].get('did_start') and s['receipt']['state'] in ('ended','cancelled') for s in data)
    if mode=='full':assert all(j['n']==s['receipt']['texture_submissions'] and s['receipt']['state']=='ended' for s,j in zip(data,cases))
def full_catalog(label):
    """Exercise each full-length asset independently, even if an earlier one fails."""
    import film_clock,traceback
    release=digest(GAME/PCK)
    paths=sorted((GAME/'formal_data/media').rglob('*.mp4'))
    assert len(paths)==13 and len({p.stem[:8] for p in paths})==len(paths)
    report={'pack':release,'complete':[],'errors':[]}
    for f in paths:
        assert digest(GAME/PCK)==release
        name=label+'_'+f.stem[:8]
        root=QA/'windows'/name
        try:
            if not root.exists():run(name,1,'full',240,0,-1,0,f.stem)
            if not (root/'cadence.json').exists():film_clock.check(name)
            receipt=json.loads((root/'cadence.json').read_bytes())
            one,=receipt['films']
            assert receipt['pack']==release and one['complete'] and one['source']==digest(f)==f.stem
            report['complete'].append(one)
        except Exception:
            traceback.print_exc()
            report['errors'].append(name)
    report['frames']=sum(t['frames'] for t in report['complete'])
    save_json(QA/'windows'/(label+'_full.json'),report)
    print(len(paths),report['frames'],report['errors'],flush=True)
    assert not report['errors']

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[2]=='catalog':full_catalog(sys.argv[1])
    else:run(sys.argv[1],int(sys.argv[2]),sys.argv[3],*map(int,sys.argv[4:7]),*sys.argv[7:])
