"""Quantify selected voices; video tests read only the sound stream and pinned frame traces."""
from inputs import *
import subprocess as sp
import numpy as np

RATE=44100
STEP=735
FF=["ffmpeg","-nostdin","-hide_banner","-v","error","-xerror","-protocol_whitelist","file,pipe","-threads","1"]


def decode(path,rate=RATE):
    raw=sp.check_output([*FF,"-i",str(path),"-map","0:a:0","-vn","-ac","1","-ar",str(rate),
                         "-f","f32le","pipe:1"],creationflags=sp.CREATE_NO_WINDOW)
    a=np.frombuffer(raw,dtype="<f4").astype(np.float64)
    check(np.isfinite(a).all() and len(a)>0,path)
    return a


def db(x):
    return round(20*np.log10(max(float(x),1e-9)),4)


def rms(x):
    return float(np.sqrt(np.mean(x*x))) if len(x) else 0.


def corr(x,y):
    return round(float(np.corrcoef(x,y)[0,1]),7)


def peak(x):
    return round(float(np.max(np.abs(x))),8) if len(x) else 0.


def signal(x):
    level=np.sqrt(np.mean(np.pad(x,(0,-len(x)%441)).reshape(-1,441)**2,axis=1))
    speech=np.flatnonzero(level > 10**(-45/20))
    above=np.abs(x)>=1
    high=np.abs(np.diff(x))
    return dict(frames=len(x),duration_s=round(len(x)/RATE,6),peak=peak(x),rms_dbfs=db(rms(x)),
                active_rms_dbfs=db(rms(level[speech])),full_scale_samples=int(np.count_nonzero(above)),
                first_sample=round(float(x[0]),7),last_sample=round(float(x[-1]),7),
                head_5ms_dbfs=db(rms(x[:220])),tail_5ms_dbfs=db(rms(x[-220:])),
                nonquiet_10ms_s=[round(int(speech[0])*.01,3),round(min((int(speech[-1])+1)*.01,len(x)/RATE),4)],
                peak_at_s=round(float(np.abs(x).argmax()/RATE),5),
                largest_step=peak(high),step_at_s=round(float(high.argmax()/RATE),5))


def voices():
    evidence=read(P/"voices/provenance.json")
    selected=read(P/"voices/selection.json")
    actors=read(A/"voices/index.json")
    metrics=read(V/"metrics.json")
    st=read(V/"times.json")
    bands=read(V/"bands.json")
    pins=pinned()
    check(sha(A/"voices/index.json")==metrics["index_sha256"]==st["index_sha256"],"voice index changed")
    check(sha(P/"voices/provenance.json")==metrics["provenance_sha256"]==st["provenance_sha256"],"provenance")
    check(sha(V/"metrics.json")==bands["metrics_sha256"] and sha(V/"times.json")==bands["times_sha256"],"bands")
    check(set(actors)==set(selected)==set(metrics["actors"])==set(st["actors"])==set(bands["actors"]),"coverage")
    check(set(actors)==set(evidence)-{"y0301"} and evidence["y0301"]["mode"]=="silent","silent")
    check(len(actors)==len(set(v["voice_id"] for v in actors.values()))==34,"actor count")
    names={}
    for r in read(A/"catalog/index.json")["portraits"]:
        check(names.setdefault(r["actor_id"],r["actor"])==r["actor"],r["id"])
    result={}
    for k,info in actors.items():
        original=evidence[k]; choice=selected[k]; metric=metrics["actors"][k]
        src=ROOT/original["file"]; audio=local(info["audio"]); curve=local(info["curve"])
        check(src.resolve().is_relative_to(S.parents[2]),src)
        check(original["actor"]==names[k] and all(original[q]==choice[q] for q in choice),k+" person")
        check(sha(src)==original["original_sha256"],k+" original")
        check(sha(audio)==pins[audio]==metric["audio_sha256"]==original["runtime_sha256"],k+" runtime")
        check(sha(curve)==pins[curve]==metric["curve_sha256"]==original["curve_sha256"],k+" curve")
        check(sha(P/"project"/info["curve"][6:])==sha(curve),k+" overlay curve")
        if k!="asu":
            check(sha(P/"project"/info["audio"][6:])==sha(audio),k+" overlay take")
        check(metric["voice_id"]==original["voice"]==info["voice_id"],k+" id")
        check(metric["envelope_recomputed"] and metric["pcm_quiet_core_nonzero_points"]==0,k+" quiet core")
        x=decode(audio); q=read(curve)
        check(abs(len(x)/RATE-info["duration"])<=1/RATE and len(q)==original["curve_points"] and
              len(x)==metric["decoded_44100_frames"] and q[0]==q[-1]==0 and info["hz"]==100,k+" timing")
        transfer={"method":"byte_equal"}
        if k in ("kan","asu"):
            srcpcm=decode(src)
            check(len(srcpcm)==original["frames"],k+" take length")
            gain=.98/peak_raw(srcpcm) if k=="kan" else 1.
            pads=(32634,88453) if k=="asu" else (0,0)
            full=np.pad(np.rint(srcpcm*gain*32768),pads)
            check(np.array_equal(full,x*32768),k+" whole waveform")
            transfer=dict(method="all_source_pcm_frames_verified",pad_frames=list(pads),
                          gain=round(gain,8),original_peak=peak(srcpcm),original_frames=len(srcpcm))
        else:
            check(sha(src)==sha(audio),k+" unsupported conversion")
        sig=signal(x)
        result[k]=dict(actor=names[k],voice=info["voice_id"],scene=choice["scene"],seq=choice["seq"],
                       display=choice["speaker_jp"],source=original["source"],sample_rate=original["rate"],
                       audio_sha256=sha(audio),curve_sha256=sha(curve),transfer=transfer,
                       voice_curve_lag_ms=metric["lag"]["best_ms"],voice_curve_correlation=metric["lag"]["correlation"],
                       weak_open_on_strong_fraction=metric["strong_fraction_below_20"],**sig)
    return dict(source_table_pins={p.relative_to(ROOT).as_posix():sha(p) for p in [
        P/"voices/provenance.json",P/"voices/selection.json",A/"voices/index.json",
        V/"metrics.json",V/"times.json",V/"bands.json"]},speakers=len(result),silent_actor="y0301",
        actors=result,full_scale_samples=sum(r["full_scale_samples"] for r in result.values()),
        original_duration_s=round(sum(r["duration_s"] for r in result.values()),5),
        unique_runtime_audio=len(set(r["audio_sha256"] for r in result.values())))


def peak_raw(x):
    return float(np.abs(x).max())


if __name__=="__main__":
    data=voices()
    save("audio.json",data)
    print(data["speakers"],data["full_scale_samples"],data["original_duration_s"])
