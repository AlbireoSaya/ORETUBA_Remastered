from pathlib import Path
import json,hashlib,subprocess,sys
import numpy as np
root=Path.cwd()
project=root/"工程/我们没有翅膀——格雷塔迦露德与柳木原"
ota=project/"资源组/剧本/Godot正式剧本/逐场演出/OTA"
lib=project/"资源组/游戏资源库/五源定稿候选/统一取件-r09"
sys.path.insert(0,str(lib))
from service_library import Library
catalog=Library(lib)
def read(path):return json.loads(path.read_text(encoding="utf-8-sig"))
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
movie=project/"资源组/krkr素材库/ota/movie/ota_op.mpg"
final,=Path("X:/超分视频/最终版").glob("OTA_OP*.mp4")
rec=root/"临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/ota-jp-original/natural-r02-native/recordings/2026-11-28 19-22-33.mkv"
def probe(p):
    args=["ffprobe","-v","error","-show_entries","format=duration,start_time:stream=index,codec_type,codec_name,width,height,start_time,duration,r_frame_rate,sample_rate","-of","json",str(p)]
    return json.loads(subprocess.check_output(args))
def audio(p,rate):
    args=["ffmpeg","-nostdin","-v","error","-i",str(p),"-map","0:a:0","-ac","1","-ar",str(rate),"-threads","2","-f","f32le","pipe:1"]
    return np.frombuffer(subprocess.check_output(args),dtype="<f4")

rate=8000
def locate(mix, source, offset, duration, lo, hi, rate=8000):
    i=round(offset*rate);y=source[i:i+round(duration*rate)].astype(float)
    a=max(0,round(lo*rate)+i)
    b=min(len(mix),round(hi*rate)+i+len(y))
    x=mix[a:b].astype(float)
    assert len(y)==round(duration*rate) and len(x)>=len(y)
    y-=y.mean()
    nfft=1<<(len(x)+len(y)-2).bit_length()
    dot=np.fft.irfft(np.fft.rfft(x,nfft)*np.fft.rfft(y[::-1],nfft),nfft)[len(y)-1:len(x)]
    sums=np.r_[0,np.cumsum(x)];sq=np.r_[0,np.cumsum(x*x)];n=len(y)
    var=sq[n:]-sq[:-n]-(sums[n:]-sums[:-n])**2/n
    valid=var>max(1e-7,n*1e-10)
    scores=np.full_like(dot,-1.0)
    scores[valid]=dot[valid]/np.sqrt(var[valid]*np.dot(y,y))
    ix=int(np.argmax(scores));best=float(scores[ix])
    scores[max(0,ix-round(.1*rate)):ix+round(.1*rate)+1]=-1
    return {"source_seconds":offset,"length_s":duration,"zero_s":round((a+ix-i)/rate,6),"r":round(best,6),"best_alt_outside_100ms":round(float(scores.max()),6)}

scene=read(ota/"ota-reading-r07/各场/50_1.json")
mix=audio(rec,rate)
def down4(x):
    return x[:(len(x)//4)*4].reshape(-1,4).mean(axis=1)
coarse=down4(mix)
def cluster(measurements):
    eligible=[x for x in measurements if x["r"]>=.30 and x["r"]-x["best_alt_outside_100ms"]>.03]
    groups=[[b for b in eligible if abs(b["zero_s"]-a["zero_s"])<=.004] for a in eligible]
    group=max(groups,key=lambda g:(len(g),sum(x["r"] for x in g)),default=[])
    return {"zero_s":float(np.median([v["zero_s"] for v in group])) if len(group)>=2 else None,"agree":len(group),"windows":measurements}
def resolve_audio(use):
    row=catalog.resolve(use)
    part,=row["parts"]
    assert part["sha256"]==sha(part["path"])
    return audio(part["path"],rate),{"use_id":use,"key":row["asset_key"],"sha256":part["sha256"]}
def search_first(source):
    short=len(source)<rate*3
    offsets=[.15,.75,1.23] if short else [.65,2.6,4.4]
    dur=.28 if short else .8
    rough=[locate(coarse,down4(source),s,dur,85,855,2000) for s in offsets]
    estimates=[]
    for w in rough:
        if not any(abs(w["zero_s"]-v)<.12 for v in estimates):estimates.append(w["zero_s"])
    candidates=[]
    for z in estimates:
        spans=([.12,.42,.72,1.02,1.32] if short else [.24,1.38,2.53,3.68,4.83])
        candidates.append(cluster([locate(mix,source,t,dur,z-.75,z+.75) for t in spans]))
    best=max(candidates,key=lambda g:(g["agree"],sum(w["r"] for w in g["windows"])))
    return {"coarse":rough,**best}
calls=[]
for event in scene["events"]:
    if event["operation"]!="ota.op.115":continue
    times=[p.get("signed") for p in event["parameters"]]
    row={"pc":event["site"]["offset"],"parameters":times,"files":[]}
    calls.append(row)
    members=event["resources"]
    if not members:continue
    for j,m in enumerate(members):
        wave,ref=resolve_audio(m["use_id"])
        ref["decoded_s"]=len(wave)/rate
        if j==0:ref["match"]=search_first(wave)
        elif row["files"][0]["match"]["zero_s"] is not None:
            a=row["files"][0];expect=a["match"]["zero_s"]+a["decoded_s"]
            ref["match"]=cluster([locate(mix,wave,t,.75,expect-2,expect+2) for t in [.1,1.2,2.3,3.4,4.5]])
        else:ref["match"]=search_first(wave)
        row["files"].append(ref)

# Some intros are quiet in the first few seconds. Locate later, nonoverlapping passages
# in the interval bounded by the neighboring identified tracks, without assuming a start.
for pc,low,high in [(17236,450,555),(21341,580,638)]:
    event=next(x for x in calls if x["pc"]==pc)
    intro=event["files"][0]
    wave,_=resolve_audio(intro["use_id"])
    windows=[locate(mix,wave,t,.85,low,high) for t in [4.9,6.1,7.3,8.6,10.1,11.4,12.6,14.2,16,18.7]]
    intro["later_intro_match"]=cluster(windows)
event=next(x for x in calls if x["pc"]==18322)
a,b=event["files"];wave,_=resolve_audio(a["use_id"])
z=b["match"]["zero_s"]-a["decoded_s"]
a["loop_conditioned_match"]=cluster([locate(mix,wave,t,.22,z-.9,z+.9) for t in [.1,.37,.65,.92,1.19,1.45]])

def stereo_side(p):
    cmd=["ffmpeg","-nostdin","-v","error","-i",str(p),"-map","0:a:0","-ac","2","-ar",str(rate),"-f","f32le","pipe:1"]
    arr=np.frombuffer(subprocess.check_output(cmd),dtype="<f4").reshape(-1,2)
    return arr[:,0]-arr[:,1]
smix=stereo_side(rec)
for pc,lo,hi,dur,offsets in [(17236,520,551,.75,[.3,2.4,5.2,8.4,10.1,12.6,15,17.1,19.4]),(18322,553,556,.22,[.1,.37,.65,.92,1.19,1.45]),(21341,594,625,.70,[1,3.4,6.1,7.3,9,12,14.2])]:
    a=next(x for x in calls if x['pc']==pc)['files'][0]
    source=stereo_side(catalog.resolve(a['use_id'])['parts'][0]['path'])
    a['side_channel_match']=cluster([locate(smix,source,t,dur,lo,hi) for t in offsets])

orig=audio(movie,rate)
target=audio(final,rate)
movie_probes=[1.5,8,25,48,70,91,111,121]
movie_audio={"original_to_recording":[locate(mix,orig,s,.9,800,885) for s in movie_probes],"original_to_approved":[locate(target,orig,s,.9,-1,1) for s in movie_probes],"original_decoded_length_s":len(orig)/rate}
title=[]
for use,offsets,size in [(84493,[.035,.255,.495],.17),(84494,[.5,2.5,5.5,9.5],.7)]:
    wave,ref=resolve_audio(use);ref["match"]=cluster([locate(mix,wave,s,size,963,1000) for s in offsets]);title.append(ref)

def find_end(part,origin,end,sample_width=.05):
    src=stereo_side(catalog.resolve(part["use_id"])["parts"][0]["path"])
    count=round(sample_width*rate)
    start=round((origin+1)*rate)
    rows=[]
    for pos in range(start,round(end*rate),count):
        indexes=(pos-round(origin*rate)+np.arange(count))%len(src)
        ref=src[indexes].astype(float);obs=smix[pos:pos+count].astype(float)
        obs-=obs.mean();ref-=ref.mean()
        power=np.dot(ref,ref)
        if power<=1e-7:continue
        gain=np.dot(obs,ref)/power
        rho=np.dot(obs,ref)/max(1e-12,np.linalg.norm(obs)*np.sqrt(power))
        rows.append([(pos+count*.5)/rate,float(gain),float(rho)])
    series=np.array(rows)
    level=np.median(series[series[:,2]>.8,1]);assert level>.05
    gains=series[:,1]/level
    smooth=np.array([np.median(gains[max(0,i-1):i+2]) for i in range(len(gains))])
    # Last contiguous cluster near the previous normal level; weak/near-silent
    # source passages can lack a clean tail so retain all neighboring samples.
    loud=np.flatnonzero((smooth>.6)&(series[:,2]>.50))
    last=loud[-1]
    around=series[max(0,last-24):last+38]
    return {"part":part["key"],"reference_zero_s":origin,"search_end_s":end,
            "window_s":sample_width,"median_loud_gain":round(float(level),4),
            "last_above_60_percent_center_s":round(float(series[last,0]),5),
            "neighbors":[[round(float(t),5),round(float(g/level),4),round(float(c),4)] for t,g,c in around]}

def video(path,start,seconds,fps,geometry):
    cmd=["ffmpeg","-nostdin","-v","error","-threads","2"]
    if start:cmd+=["-ss",str(start)]
    cmd+=["-i",str(path),"-map","0:v:0","-t",str(seconds),"-vf",f"fps={fps},"+geometry+",scale=80:60:flags=area,format=gray","-an","-threads","2","-f","rawvideo","pipe:1"]
    return np.frombuffer(subprocess.check_output(cmd),dtype=np.uint8).reshape(-1,60,80)

bounds={2719:(81737,174.037375),22428:(81935,638.687375),26674:(81947,718.467375),31198:(81997,857.347375)}
def chosen(part):
    return next(m["zero_s"] for k in ("side_channel_match","later_intro_match","loop_conditioned_match","match") if (m:=part.get(k)) is not None and m["zero_s"] is not None)
parts={part["use_id"]:part for c in calls for part in c["files"]}
for call in calls:
    if call["pc"] in bounds:
        use,end=bounds[call["pc"]];part=parts[use]
        call["recorded_fade_evidence"]=find_end(part,chosen(part),end)

orig_frames=video(movie,0,126,10,"null")
recorded_frames=video(rec,850,144,10,"null")
visual=[]
for t in [2,10,22,37,54,75,90,108,118,123]:
    clip=orig_frames[t*10:t*10+10].astype(float)
    distances=[float(np.abs(recorded_frames[t*10+j:t*10+j+10].astype(float)-clip).mean()) for j in range(65,85)]
    best=int(np.argmin(distances));visual.append({"original_second":t,"sample_window_s":1.0,"observed_zero_s":850+(65+best)/10,"mae_luma_255":round(distances[best],4)})
contract=read(ota.parent.parent/"影片演出/影片合同-r01.json")["entries"]["ota.op"]
assert contract["trigger"]["site"]==31482 and contract["media"]["raw_sha256"]==sha(movie)
selected=catalog.resolve(82041);assert selected["status"]=="selected_user_movie" and sha(final)==selected["parts"][0]["sha256"]==sha(selected["parts"][0]["path"])
assert sha(rec)=="f7bc585b092de12a676b9610e88237e6c4a4856fcad15841afc059f8c2ce4f28"
# Bind viewable sample frames, not the entire growing project or independent title startup.
from PIL import Image,ImageDraw
sheet=Image.new("RGB",(800,360))
frame_notes=[]
for i,(t,description) in enumerate([(855,"last scene, girl and text window"),(857,"black"),(859,"movie image"),(980,"movie end card"),(983.5,"orange logo mark on white"),(986.8,"Navel wordmark"),(988.8,"title menu with three choices"),(1006,"title menu with three choices")]):
    raw=subprocess.check_output(["ffmpeg","-v","error","-nostdin","-ss",str(t),"-i",str(rec),"-map","0:v:0","-frames:v","1","-vf","scale=200:150","-f","rawvideo","-pix_fmt","rgb24","pipe:1"])
    x=(i%4)*200;y=(i//4)*180
    sheet.paste(Image.frombytes("RGB",(200,150),raw),(x,y))
    ImageDraw.Draw(sheet).text((x+2,y+152),f"{t:.3f}s",fill="white")
    frame_notes.append({"recording_sample_s":t,"thumbnail_rgb_sha256":hashlib.sha256(raw).hexdigest(),"observed":description})
report={"scene":"OTA 50_1.tob","scene_sha256":scene["original_scene"]["source_sha256"],"recording":rec.relative_to(root).as_posix(),"recording_sha256":sha(rec),"music":calls,"movie_trigger":contract["trigger"],"movie_use_id":82041,"movie_raw_sha256":sha(movie),"approved_mp4":{"name":final.name,"sha256":sha(final),"binding":selected["status"]},"movie_source_probe":probe(movie),"approved_mp4_probe":probe(final),"movie_audio":movie_audio,"movie_picture_10hz":visual,"title_audio":title,"frame_samples":frame_notes}
folder=Path(__file__).resolve().parent;target_file=folder/"开幕原录画音.json"
if "--write" in sys.argv:
    with target_file.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False);f.write("\n")
    with (folder/"片头前后八帧.jpg").open("xb") as f:sheet.save(f,format="JPEG",quality=88)
else:
    assert read(target_file)==report
print(len(calls),sha(target_file))
