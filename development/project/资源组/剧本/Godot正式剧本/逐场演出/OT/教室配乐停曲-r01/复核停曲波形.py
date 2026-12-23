from pathlib import Path
import json, subprocess, numpy as np, hashlib
root=Path.cwd()
ot=root/'工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OT'
lib=ot.parents[3]/'游戏资源库/五源定稿候选/统一取件-r09'
rates=8000

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
table_path=ot/'教室配乐原录-r01/教室配乐原录.json'
assert sha(table_path)=='bbad1eb1bb62c6ee608f7d5d9f15a7b8809469c4ad0dfa48614dd76ed47f8cc1'
table=read(table_path)
info=read(ot/'教室原版音效对照-r04/timeline.json')['input']
assert sha(root/info['dialogue_context_axis'])==info['dialogue_context_axis_sha256']
assert sha(root/table['movie'])==table['movie_sha256']
se_events=read(ot/'教室原版音效对照-r04/timeline.json')['events']
axis=read(root/info['dialogue_context_axis'])
rows=axis['rows']
def decode(path):
    cmd=['ffmpeg','-v','error','-nostdin','-i',str(path),'-map','0:a:0','-ar',str(rates),'-ac','2','-f','f32le','pipe:1']
    return np.frombuffer(subprocess.check_output(cmd),dtype='<f4').reshape(-1,2)
mix=decode(root/table['movie'])
stops=[]
for event in table['events']:
    args=event['operation']['args']
    if args.get('request')=='play':
        last=event
    if args.get('request')!='stop':continue
    line=event['previous_line']
    i=next(i for i,r in enumerate(rows) if r['original']['line']==line)
    anchor=rows[i]['caption']['common_clock_s']
    b=last['bgm_loop']
    if b['match']['zero_s'] is None: b=last['bgm_intro']
    origin=b['match']['zero_s']
    for repeat in b.get('subsequent_cycles_before_next_request_anchor',[]):
        origin=repeat['match']['zero_s']
    key=b['sha256']
    source_path=lib/f'objects/{key[:2]}/{key}.ogg'
    assert sha(source_path)==key
    asset=decode(source_path)
    stops.append(dict(pc=event['pc'],anchor=anchor,next=rows[i+1]['caption']['common_clock_s'] if i+1<len(rows) else info['scene_search_end_s'],fade=args['fade_ms'],b=b,origin=origin,asset=asset))


def envelope(st, width, differenced):
    a=st['anchor']; start=round((a-2)*rates); step=round(width*rates)
    times=[]; gains=[]
    for t in range(start,round((st['next']+2)*rates),step):
        indices=(np.arange(step)+t-round(st['origin']*rates))%len(st['asset'])
        asset=st['asset'][indices]; rec=mix[t:t+step]; src=asset[:,0].astype(float)-asset[:,1]; dst=rec[:,0].astype(float)-rec[:,1]
        if differenced:src=np.diff(src);dst=np.diff(dst)
        src-=np.mean(src);dst-=np.mean(dst)
        energy=np.dot(src,src)
        gain=np.dot(src,dst)/max(1e-16,energy)
        times.append((t+0.5*step)/rates);gains.append(gain if energy>1e-10 else np.nan)
    t=np.array(times);g=np.array(gains)
    baseline=np.nanmedian(g[t<a]);y=g/baseline
    # Independently measure the central slope and report the before/after shoulders.
    med=np.array([np.nanmedian(y[max(0,i-1):i+2]) for i in range(len(y))])
    # Find the persistent half-volume crossing first. Ignore unrelated earlier dips
    # in the loud passages when bracketing the same transition at 90 percent.
    def downward(i, level):
        return med[i-1]>=level and med[i]<level
    def interpolate(i,level):
        return t[i-1]+(t[i]-t[i-1])*(med[i-1]-level)/(med[i-1]-med[i])
    middle=next(i for i in range(1,len(t)) if t[i]>=a and downward(i,.5)
                and np.nanmax(med[i:i+max(3,round(.16/width))])<.5)
    high=next(i for i in range(middle,0,-1) if downward(i,.9))
    low=next(i for i in range(middle,len(t)) if downward(i,.1)
             and np.nanmax(med[i:i+max(3,round(.12/width))])<.1)
    hi,mi,lo=interpolate(high,.9),interpolate(middle,.5),interpolate(low,.1)
    return {'window_s':width,'first_difference':differenced,'baseline_gain':round(float(baseline),5),'t90':round(hi,4),'t50':round(mi,4),'t10':round(lo,4),'central_span_s':round(lo-hi,4),'gain_samples':[[round(float(x),4),round(float(z),4) if np.isfinite(z) else None] for x,z in zip(t,y)]}

def check_mono_mix(stop):
    voice = next(row["voice"] for row in rows if row["original"]["line"]=="line-156")
    sound = next(event for event in se_events if event["coordinate"]["value"]==6964)
    overlays=[]
    for digest,origin in [(voice["asset_sha256"],voice["onset_s"]),(sound["source_sha256"],sound["acoustic_onset_s"])]:
        path=lib/f"objects/{digest[:2]}/{digest}.ogg"
        assert sha(path)==digest
        overlays.append((decode(path).mean(axis=1),round(origin*rates)))
    result=[]
    for i in range(18):
        start=round(97.48*rates)+i*round(.05*rates)
        idx=np.arange(start,start+round(.05*rates))
        src=stop["asset"][(idx-round(stop["origin"]*rates))%len(stop["asset"])].mean(axis=1)
        cols=[src]
        for data,start_at in overlays:
            arr=np.zeros(len(idx)); valid=(idx>=start_at)&(idx<start_at+len(data))
            arr[valid]=data[idx[valid]-start_at];cols.append(arr)
        # The integer-sample arrival time of the voice is approximate. Include
        # adjacent samples of voice/SE as nuisance terms; leave music unshifted.
        x=np.column_stack([src,np.ones(len(src))]+[np.roll(col,shift) for col in cols[1:] for shift in [-2,-1,0,1,2]])[2:-2]
        y=mix[idx].mean(axis=1)[2:-2]
        music_gain=float(np.linalg.lstsq(x,y,rcond=1e-5)[0][0])
        result.append({"start_s":round(start/rates,4),"window_s":.05,"mid_channel_music_gain":round(music_gain,5)})
    return {"voice":voice["source_token"],"voice_sha256":voice["asset_sha256"],"voice_zero_s":voice["onset_s"],"se":sound["key"],"se_sha256":sound["source_sha256"],"se_zero_s":sound["acoustic_onset_s"],"samples":result}

import sys
report={"scene":table["scene"],"original_recording":table["movie"],"audio_sha256_container":table["movie_sha256"],"input_music_table_sha256":sha(table_path),"input_caption_axis_sha256":info["dialogue_context_axis_sha256"],"sample_rate":rates,"primary":"20ms stereo difference, before filtering","threshold_definition":"Gain relative to median of two seconds preceding the subtitle anchor; signed least squares projection onto aligned source music; each crossing interpolated after 3-window median.","stops":[]}
for st in stops:
    curves=[envelope(st,w,diff) for w,diff in [(.02,False),(.04,False),(.02,True),(.04,True)]]
    for curve in curves[1:]:del curve["gain_samples"]
    row={"pc":st["pc"],"source_fade_ms":st["fade"],"music_asset":st["b"]["file"],"music_asset_sha256":st["b"]["sha256"],"reference_cycle_start_s":st["origin"],"curves":curves}
    if st["pc"]==6828:
        row["center_channel_competing_sources"]=check_mono_mix(st)
    report["stops"].append(row)
assert len(report["stops"])==6
target=Path(__file__).resolve().parent/"六处停曲.json"
if "--write" in sys.argv:
    with target.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write("\n")
else:
    assert read(target)==report
print(len(report["stops"]),sha(target))
