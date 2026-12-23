"""Record one all-ages scene. Pass A or B and a new absolute J1 directory."""
import argparse,contextlib,hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
from runtime_host import (command,digest,heavy,isolated,launcher,media,output_path,pck,
                          pin,require,save,sdk,src,stage_host)
parser=argparse.ArgumentParser()
parser.add_argument('take',choices=['A','B'])
parser.add_argument('output',type=Path)
args=parser.parse_args()
out=output_path(args.output)
require(not out.exists() and shutil.disk_usage(media).free>536870912,'Existing job or low disk space')
out.mkdir(parents=True)
game=stage_host(out,src/'record.gd','J1Recorder')
shutil.copyfile(__file__,out/'executed.py')
env=isolated(out)
env.update(J1_TAKE=args.take)
m=launcher(out,game)
movie=out/'take.ogv'
cmd=command(game,movie)
ws=[]
def watch(s):
    require(s['desktop_name'].startswith('d77_private_'),'Not a private desktop')
    visible=[w for w in m['owned_windows'](s['desktop_handle'],s['pid']) if w['visible'] and tuple(w['client'])==(1280,960)]
    if visible and not ws:ws.append(visible)
    if movie.exists() and (movie.stat().st_size>134217728 or shutil.disk_usage(out).free<268435456):(out/'STOP').touch()
managed=os.getenv('WINGLESS_CAPTURE_MANAGED')=='1'
with (contextlib.nullcontext() if managed else heavy()):
    started=time.time()
    launch=m['LAUNCH']['run_private_observed'](cmd,game,env,timeout=165,observer=watch,poll_interval=.15)
    ended=time.time()
save(out/'desktop.json',dict(started=started,ended=ended,launch=launch,managed=managed,windows=ws,command=cmd))
require(launch['returncode']==0 and launch['desktop_owned'] and launch['cleanup_ok'] and launch['desktop_closed'] and not any(launch[k] for k in ['timed_out','observer_errors','launch_error']) and ws,'Private capture failed')
trace=json.loads((out/'terminal.json').read_bytes())
start,end=trace['start'],trace['end']
require(trace['code']==0 and trace['all_ages'] and trace['take']==args.take and start>=0 and end-start==690,'Invalid scene cut')
def tool(command):
    return subprocess.check_output(command,creationflags=subprocess.CREATE_NO_WINDOW,timeout=60)
data=json.loads(tool(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))
v,a=[next(s for s in data['streams'] if s['codec_type']==k) for k in ('video','audio')]
require((v['width'],v['height'],v['r_frame_rate'],a['sample_rate'],a['channels'])==(1280,960,'60/1','48000',2) and all(float(s['duration'])*60>=end for s in [v,a]),'Invalid stream properties')
audio=tool(['ffmpeg','-v','error','-i',str(movie),'-map','0:a:0','-af',f'atrim=start_sample={start*800}:end_sample={end*800}','-f','s16le','-'])
require(len(audio)==(end-start)*3200 and any(audio),'Silent or missing audio')
scene=trace['chapter'].split(':')[1].split('.')[0]
sheet=media/'formal_data/manuscript-r01/scenes/ot'/(scene+'.json')
steps=json.loads(sheet.read_bytes())['steps']
for line in trace['lines']:
    entry=steps[line['step']]
    line.update(voice_hint=entry.get('voice_hint',''),source_id=entry.get('id',''),site=entry.get('site',''))
voices=[r for r in trace['tracks'] if r['channel']=='voice' and r['end']>start and r['start']<end]
require(voices and all(r['end']<end for r in voices),'Missing or clipped speech')
for row in trace['tracks']:
    relative=row['path'].removeprefix('res://')
    if relative.startswith('media/'):
        source=media/'formal_data'/relative
        require(source.resolve().is_relative_to((media/'formal_data/media').resolve()),'Unexpected media path')
        if source.is_file():
            row['source_sha256']=digest(source)
for row in voices:
    row['voice_hint']=steps.get(row['step'],{}).get('voice_hint','')
require(not any(x in (out/'engine.log').read_text('utf8',errors='replace') for x in ['SCRIPT ERROR:','ERROR:']),'Godot errors')
require(digest(game/pck.name)==pin,'Changed package')
trace.update(runtime_sha256=digest(out/'runtime_host.py'),pck=pin,source='OT',scene=scene+'.sob',source_sha256=digest(sheet),sample_rate=48000,channels=2,size=[1280,960],movie_sha256=digest(movie),audio_sha256=hashlib.sha256(audio).hexdigest(),desktop_sha256=digest(out/'desktop.json'),probe_sha256=digest(game/'record.gd'),launcher_sha256=digest(out/'executed.py'),engine_sha256=digest(sdk),timeline_sha256=digest(out/'timeline.jsonl'),duration=(end-start)/60,frame_interval='zero-based [start,end)',sample_start=start*800,sample_end=end*800)
save(out/'trace.json',trace)
print(args.take,trace['chapter'],start,end,trace['movie_sha256'],flush=True)
