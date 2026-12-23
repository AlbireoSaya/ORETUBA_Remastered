"""N02-2 日和子两场的配乐请求、原录时钟与停曲混音。写 JSON 到标准输出。"""
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess

import numpy as np

HERE = Path(__file__).resolve().parent
VOICE = HERE.parent / "明日香篇原声逐句实录-r01"
spec = importlib.util.spec_from_file_location("np_voice_match", VOICE / "匹配原声.py")
audio_tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audio_tools)
RATE = 4000
ZERO = 615
END = 1405

# These are phase origins in the sealed recording. An origin after a repeated audio
# buffer describes the recovered clock and is not a new play instruction.
CLOCKS = {
    "BGM06A": [(626.78225, [627.8,636,647.5])],
    "BGM06B": [(651.977, [653,661,687,697])],
    "BGM22A": [(703.04225,[704.5,707.5]),(703.34225,[711.3,722,725])],
    "BGM11A": [(757.22225,[758.7,778,806])],
    "BGM11B": [(817.18725,[824,832]),(826.68725,[852,880,898]),(922.68725,[924,965,1017,1020,1080])],
    "BGM32A": [(1096.22225,[1097.5,1101,1106])],
    "BGM32B": [(1109.444,[1113,1153,1203,1217])],
    "BGM21A": [(1234.29225,[1236,1241,1245])],
    "BGM82": [(1251.26225,[1252,1269,1310,1348,1352])],
    "BGM81A": [(1369.91225,[1372,1375,1376.25,1382,1383.25])],
}
FADES = [
    ("a03_a0",6500,"BGM22A",703.34225,727.8,730.0),
    ("a03_a0",47128,"BGM32B",1109.444,1227.9,1229.2),
    ("a03_a0",48400,"BGM21A",1234.29225,1245.4,1246.3),
    ("a03_b0",6732,"BGM82",1251.26225,1356.25,1357.4),
    ("a03_b0",8940,"BGM81A",1369.91225,1388.0,1391.6),
]
def find_asset(db, use_id):
    path,sha,canonical = db.execute("""select relative_path,byte_sha256,c.canonical_id
        from asset_call c join asset_part p using(canonical_id) join media_object using(object_id)
        where c.source='NP' and use_id=? and p.part='main'""",(use_id,)).fetchone()
    assert audio_tools.digest(audio_tools.CATALOG/path)==sha
    return audio_tools.CATALOG/path,sha,canonical

def phase_fit(mix,source,t,origin,wrap,span=.55):
    n = round(span*RATE)
    start = round((t-ZERO)*RATE)
    window = mix[start:start+n]
    middle = round((t-origin)*RATE)
    pad = round(.004*RATE)
    if not wrap:
        assert middle-pad>=0 and middle+n+pad<=len(source)
    local = source[np.arange(middle-pad,middle+n+pad)%len(source)]
    scores = np.correlate(local,audio_tools.centered(window),mode="valid")/audio_tools.norm(local,n)
    at = int(scores.argmax())
    ref = local[at:at+n]
    ref = ref-ref.mean()
    gain = float((window-window.mean())@ref / max(1e-14,ref@ref))
    return {"time_s":round(float(t),6),"length_s":span,"phase_s":((middle-pad+at)%len(source))/RATE,
            "correlation":round(float(scores[at]),6),"gain":round(gain,6),
            "mix_rms":round(float(np.sqrt(np.mean(window**2))),8)}

def compare_stop(db):
    rate = 16000
    start = 1093.
    mix = audio_tools.audio(["-ss",str(start),"-i",str(audio_tools.CLIP),"-t","4"],rate).astype("d")
    bg_path,bg_sha,_ = find_asset(db,725230)
    se_path,se_sha,_ = find_asset(db,725298)
    bg = audio_tools.audio(["-i",str(bg_path)],rate).astype("d")
    se = audio_tools.audio(["-i",str(se_path)],rate).astype("d")
    phase,score,_ = audio_tools.locate_window(bg,mix[:rate],rate)
    reference_checks=[]
    for off in [0,.10,.45,.70]:
        i = round(off*rate)
        at,peak,alt = audio_tools.locate_window(mix,se[i:i+round(.24*rate)],rate)
        reference_checks.append({"source_s":off,"origin_sample":at-i,"score":peak,"alternate":alt})
    origins = {v["origin_sample"] for v in reference_checks}
    assert len(origins)==1 and min(w["score"] for w in reference_checks)>.90
    onset = origins.pop()
    bg_track = bg[(phase+np.arange(len(mix)))%len(bg)]
    effect = np.zeros(len(mix))
    length = min(len(se),len(mix)-onset)
    effect[onset:onset+length]=se[:length]
    gains=[]
    for i in range(77,126):
        k=round(.02*i*rate)
        sl=slice(k,k+round(.02*rate))
        x=np.column_stack((bg_track[sl],effect[sl]))
        y=mix[sl]
        pair=np.linalg.lstsq(x-x.mean(axis=0),y-y.mean(),rcond=None)[0]
        gains.append({"time_s":round(start+k/rate,3),"length_s":.02,
                      "bgm_gain":round(float(pair[0]),6),"se_gain":round(float(pair[1]),6)})
    return {"scene":"a03_a0","stop_code":37112,"bgm_use":725230,"bgm_sha256":bg_sha,"bg_phase_s_at_1093":phase/rate,
            "bg_pre_stop_correlation":score,"se_code":37064,"se_use":725298,"se_sha256":se_sha,
            "rate_hz":rate,"se_origin_s":start+onset/rate,"se_origin_checks":reference_checks,"joint_fit":gains}

def frame_proofs():
    # Read the unmodified RGB image to bind the observed text to a reproducible frame.
    visible=[(728.5,"a03_a0",54),(728.8,"a03_a0",55),(729.3,"a03_a0",55),
             (836.5,"a03_a0",94),(849.0,"a03_a0",95),(1095.2,"a03_a0",145),(1097.4,"a03_a0",146),(1389.5,"a03_b0",53)]
    result=[]
    prints=audio_tools.records(audio_tools.SOURCE/"原正文核对.jsonl")
    for t,scene,seq in visible:
        match=[w for w in prints if w["body_scene"]=="np_"+scene and w["body_seq"]==seq]
        assert len(match)==1
        raw=subprocess.check_output(["ffmpeg","-v","error","-ss",str(t),"-i",str(audio_tools.CLIP),
            "-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
        result.append({"time_s":t,"scene":scene,"body_seq":seq,"original_print":match[0]["site"],
                       "text_cp932_sha256":match[0]["original_text_cp932_sha256"],
                       "rgb24_sha256":hashlib.sha256(raw).hexdigest()})
    return result

def main():
    receipt=json.loads((VOICE/"实录声轨对位.json").read_text(encoding="utf8"))
    assert audio_tools.digest(audio_tools.CLIP)==receipt["recording_sha256"]
    assets={r["use_id"]:r for r in audio_tools.records(audio_tools.SOURCE/"原位素材用点.jsonl")}
    calls=[]
    names={}
    with sqlite3.connect((audio_tools.CATALOG/"catalog.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
        for scene in ("a03_a0","a03_b0"):
            path=audio_tools.SOURCE/"各场"/(scene+".json")
            sites=json.loads(path.read_text(encoding="utf8"))["sites"]
            for i,site in enumerate(sites):
                if "BGM" not in site["operation"]:
                    continue
                before=next((x["site"] for x in reversed(sites[:i]) if x.get("line_ref")),None)
                after=next((x["site"] for x in sites[i+1:] if x.get("line_ref")),None)
                bindings=[]
                for use_id in site["resource_use_ids"]:
                    f,sha,entity=find_asset(db,use_id)
                    name=assets[use_id]["name"].upper()
                    names[name]=f
                    bindings.append({"use_id":use_id,"name":name,"canonical_id":entity,"sha256":sha})
                calls.append({"scene":scene,"site":site["site"],"operation":site["operation"],"args":site["encoded_push_order"],
                              "previous_print":before,"next_print":after,"assets":bindings,"source_scene_sha256":audio_tools.digest(path)})
        stop=compare_stop(db)
    mix=audio_tools.audio(["-ss",str(ZERO),"-i",str(audio_tools.CLIP),"-t",str(END-ZERO)],RATE).astype("d")
    waves={k:audio_tools.audio(["-i",str(f)],RATE).astype("d") for k,f in names.items()}
    clocks={}
    def probe(name,t,origin,length):
        return phase_fit(mix,waves[name],t,origin,name.endswith("B") or name=="BGM82",length)
    for name,sessions in CLOCKS.items():
        clocks[name]=[{"origin_s":origin,"probes":[probe(name,t,origin,.55) for t in times]} for origin,times in sessions]
    fades=[]
    for scene,code,name,origin,a,b in FADES:
        fades.append({"scene":scene,"code":code,"track":name,"probes":[probe(name,t,origin,.1)
            for t in np.arange(a,b+.0001,.1)]})
    repeats=[]
    for name,a,b,old,new in [("BGM22A",708.6,711.1,703.04225,703.34225),("BGM11B",836.6,850.,817.18725,826.68725)]:
        obs=[]
        for t in np.arange(a,b+.0001,.10):
            k=round((t-ZERO)*RATE)
            n=round(.10*RATE)
            lag=RATE//2
            corr=float(audio_tools.centered(mix[k:k+n])@audio_tools.centered(mix[k-lag:k-lag+n]))
            obs.append({"time_s":round(float(t),2),"same_as_500ms_earlier":round(corr,6),
                        "old_phase":probe(name,t,old,.10)["correlation"],"later_phase":probe(name,t,new,.10)["correlation"]})
        repeats.append({"track":name,"clock_before":old,"clock_after":new,"windows":obs})
    ambiguity=[{"time_s":t,"a":probe("BGM81A",t,1369.91225,.65),"similar_b":probe("BGM81B",t,1369.9095,.65)}
               for t in [1370.8,1372,1375,1376.25,1382,1383.25]]
    result={"schema":"np-two-scenes-original-bgm/1","recording":receipt["recording"],"clip_sha256":receipt["recording_sha256"],
            "phase_measurement_rate":RATE,"source_calls":calls,"natural_reference_lengths_s":{k:len(v)/RATE for k,v in waves.items()},
            "observed_clocks":clocks,"fade_windows":fades,"music_and_effect_at_stop":stop,"audio_buffer_repetitions":repeats,
            "similar_81_intro_loop":ambiguity,"frames_read_against_original_line":frame_proofs()}
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
