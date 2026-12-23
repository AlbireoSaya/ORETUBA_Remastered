"""Check finished programme timing independently. Pixels only for the approved portrait-only 18 s film."""
from audio_check import *

SHOW = T/"speech/release/show01"
S18 = "a8b96efc450f90688fcbf338bb8abb78a8ccfe2c2af5d9caf09ca49ad915dc80"
S39 = "70a65b59793a7dad8c86a64be3f149eb7cb75d52d7b73305cd78c50ad864d287"
D18 = [("hiy",0,420),("ban",420,900),("bok",900,1080)]
D39 = [("asu",0,750),("ai",750,1200),("hiy",1200,1620)]


def best_lag(x,y):
    n=1<<(2*len(x)-1).bit_length()
    lags=np.arange(-4410,4411)
    series=np.fft.irfft(np.fft.rfft(y,n)*np.conj(np.fft.rfft(x,n)),n)
    return int(lags[np.argmax(series[lags%n])])


def probe(movie,frames):
    cols="codec_type,start_time,duration,sample_rate,avg_frame_rate,nb_frames,channels,width,height,codec_name"
    info=json.loads(sp.check_output(["ffprobe","-v","error","-protocol_whitelist","file,pipe",
              "-show_entries","stream="+cols,"-of","json",str(movie)],creationflags=sp.CREATE_NO_WINDOW))
    video,audio=info["streams"]
    check(int(video["nb_frames"])==frames and video["avg_frame_rate"]=="60/1" and
          [video["width"],video["height"]]==[1440,1080],"video metadata")
    check(int(audio["sample_rate"])==RATE and audio["channels"]==1,"audio metadata")
    check(all(float(s["start_time"])==0 and float(s["duration"])==frames/60 for s in (video,audio)),"duration")
    return info


def check_program(movie,directory,digest,short):
    info=read(directory/"movie-check.json")
    encoding=read(directory/"encoding.json")
    check(sha(movie)==digest==info["sha256"],str(movie))
    data=read(directory/"probe.json")["details"]
    trace=data["film"]["trace"] if short else data["movie"]["data"]
    plan=D18 if short else D39
    mi,vi,ti=(7,4,6) if short else (6,7,8)
    frames=1080 if short else 2340
    check(len(trace)==frames and Counter(r[1] for r in trace)==info["ids"],"frames or IDs")
    check(all(r[0]==i for i,r in enumerate(trace)),"trace continuity")
    cuts=[i for i in range(1,frames) if trace[i][1]!=trace[i-1][1]]
    check(cuts==info["cuts"],"cuts")
    stream=probe(movie,frames)
    z=decode(movie)
    check(frames*STEP<=len(z)<frames*STEP+1024 and peak(z[frames*STEP:])==0,"decode padding")
    signal_stats=signal(z[:frames*STEP])
    check(signal_stats["full_scale_samples"]==0,"clipping")
    audio=read(A/"voices/index.json")
    catalog=read(A/"catalog/index.json")
    actors={r["id"]:r["actor_id"] for r in catalog["portraits"]}
    cg={r["id"] for r in catalog["cg"]}
    segments={}
    for index,(k,lo,hi) in enumerate(plan):
        meta=audio[k]
        voice=local(meta["audio"])
        x=decode(voice)
        start=lo*STEP
        target=z[start:start+len(x)]
        ref=info["source_correlations"][index]
        check(ref["samples"]==len(x) and ref["source"]==encoding["sources"][index]==sha(voice) and
              ref["offset"]==start and len(x)<=STEP*(hi-lo),k+" source")
        segment=trace[lo:hi]
        check(all(actors[r[1]]==k and r[vi]==meta["voice_id"] for r in segment),k+" portrait or voice")
        t=np.arange(hi-lo)/60
        terr=peak(np.array([r[ti] for r in segment])-t)
        check(terr<1e-6,k+" elapsed")
        curve=read(local(meta["curve"]))
        expected=np.interp(t*100,np.arange(len(curve)),curve)
        mouth=np.asarray([row[mi] for row in segment])
        err=peak(mouth-expected)
        check(err<=1e-5,k+" mouth interpolation "+str(err))
        fit=corr(x,target)
        lag=best_lag(x,target)
        check(fit>.999 and lag==0,k+" AAC alignment")
        gap=z[start+len(x):hi*STEP]
        check(peak(gap)<.001,k+" trailing sound")
        segments[k]=dict(voice=meta["voice_id"],portrait_ids=dict(Counter(r[1] for r in segment)),
                         frames_open_end=[lo,hi],source_sha256=sha(voice),source_samples=len(x),
                         at_sample=start,correlation=fit,best_lag_samples=lag,
                         audio_tail_to_cut_samples=len(gap),tail_peak=peak(gap),audio_peak=peak(target),
                         elapsed_max_error_s=terr,mouth_max_error=err,open_frames=int((mouth>.01).sum()))
        if short:
            check(all(r[2]==i and r[5]==(i/60<meta["duration"]) for i,r in enumerate(segment)),k+" active")
    silent=trace[plan[-1][-1]:]
    check(all(r[1] in cg and r[mi]==0 and r[vi]=="" for r in silent) and
          peak(z[plan[-1][-1]*STEP:])==0,"silent CG tail")
    return dict(movie_path=movie.relative_to(ROOT).as_posix(),movie_sha256=digest,
                source_files={p.relative_to(ROOT).as_posix():sha(p) for p in
                              [directory/s for s in ("probe.json","encoding.json","movie-check.json")]},
                streams=stream["streams"],cuts=cuts,decoded_samples=len(z),zero_padding=len(z)-frames*STEP,
                sound=signal_stats,segments=segments,
                silent_cg_frames=dict(Counter(r[1] for r in silent)),decoded_cg_pixels=0)


def pixel_check_18():
    # No other clip or directory is accepted by this function.
    movie=SHOW/"preview.mp4"
    check(sha(movie)==S18,"approved portrait-only clip required")
    trace=read(SHOW/"probe.json")["details"]["film"]["trace"]
    face_info=SHOW.parent/"second01/probe.json"
    anchors=read(face_info)["records"]
    check(Counter(row[1] for row in trace)=={"portrait:hiy07c":420,"portrait:ban01":480,"portrait:bok01":180},"scope")
    raw=sp.check_output([*FF,"-i",str(movie),"-an","-vf","crop=160:130:620:284","-threads","1",
                         "-pix_fmt","rgb24","-f","rawvideo","pipe:1"],creationflags=sp.CREATE_NO_WINDOW)
    images=np.frombuffer(raw,dtype="u1").reshape(1080,130,160,3)
    out={}
    for k,i,j in D18:
        key=trace[i][1][9:]
        center=[round(t*4/3) for t in anchors[key+"-full-art"]["center"]]
        x,y=center[0]-620,center[1]-284
        region=images[i:j,y-18:y+18,x-24:x+24,1]
        check(region.shape==(j-i,36,48),k+" crop")
        aperture=np.array([v[7] for v in trace[i:j]])
        inverse_green=255-region.mean(axis=(1,2))
        shifts={s:corr(inverse_green[6+s:j-i-6+s],aperture[6:-6]) for s in range(-6,7)}
        best=max(shifts,key=shifts.get)
        check(best==0 and shifts[best]>.75,k+" pixel timing")
        out[k]=dict(portrait=key,center_1440x1080=center,region_wh=[48,36],
                    inverse_green_corr_whole_cut=corr(inverse_green,aperture),
                    lag_correlations=shifts,best_lag_frames=best)
    quiet=trace[921:992]
    check(all(r[5] and r[7]==0 and r[8]>.99 for r in quiet),"BOK pause gate")
    clip=decode(movie)
    return dict(anchors_sha256=sha(face_info),frames=1080,portraits=out,
                bok_pause=dict(frames_open_end=[921,992],source_active=True,mouth_zero_frames=len(quiet),
                               audio_rms_dbfs=db(rms(clip[921*STEP:992*STEP])),audio_peak=peak(clip[921*STEP:992*STEP])))


def main():
    result={"original39":check_program(E/"全量试演.mp4",T/"release/film02",S39,False),
            "speech18":check_program(SHOW/"preview.mp4",SHOW,S18,True),
            "pixels18":pixel_check_18()}
    save("screenings.json",result)
    print("Verified",[(k,v.get("movie_sha256",v.get("frames"))) for k,v in result.items()])


if __name__=="__main__":
    main()
