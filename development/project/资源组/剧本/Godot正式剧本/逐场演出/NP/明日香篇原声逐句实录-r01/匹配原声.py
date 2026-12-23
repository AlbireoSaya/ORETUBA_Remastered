"""对源片 N02-2 检索 v1.01 明日香篇全部有原文件的普通语音。默认输出 JSON。"""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = next(path for path in HERE.parents if (path / "Galgame.md").is_file())
RESOURCES = next(path for path in HERE.parents if path.name == "资源组")
CATALOG = RESOURCES / "游戏资源库/五源定稿候选/统一取件-r08"
SOURCE = HERE.parent / "np-r02"
CLIP = ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/np-v101-original/natural-02/recordings/2026-11-28 16-58-51.mkv"
RATE = 8000
FACTOR = 4
BEGIN = 650
END = 1400
LENGTH = 0.22

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line]

def audio(args, rate=RATE):
    result = subprocess.run(["ffmpeg", "-v", "error", *args, "-vn", "-ac", "1", "-ar", str(rate),
                             "-f", "f32le", "pipe:1"], capture_output=True, check=True)
    return np.frombuffer(result.stdout, "<f4")

def down(signal):
    n = len(signal) // FACTOR
    return signal[:n*FACTOR].reshape(n, FACTOR).mean(axis=1, dtype="d")

def norm(signal, length):
    total = np.r_[0., signal.cumsum(dtype="d")]
    sq = np.r_[0., (signal.astype("d")**2).cumsum()]
    return np.sqrt(np.maximum(1e-12,sq[length:]-sq[:-length]-(total[length:]-total[:-length])**2/length))

def centered(query):
    result = query.astype("d") - query.mean(dtype="d")
    return result / max(np.linalg.norm(result), 1e-12)

def clip_probes(source):
    length = round(LENGTH * RATE)
    limit = min(len(source), 3*RATE)
    # Each interval owns disjoint reference samples, including for the shortest voice.
    parts = 3 if limit >= 1.35*RATE else 2
    edges = np.linspace(0, limit, parts+1, dtype=int)
    probes = []
    for left, right in zip(edges, edges[1:]):
        starts = range(left, right-length+1, RATE//100)
        best = max(starts, key=lambda s: float(np.var(source[s:s+length])))
        probes.append((best, source[best:best+length]))
    return probes

def fine_match(mix, predicted, query):
    lo = max(0, predicted-round(.045*RATE))
    hi = min(len(mix),predicted+len(query)+round(.045*RATE))
    piece = mix[lo:hi].astype("d")
    if len(piece)<len(query):
        return None
    scores = np.correlate(piece,centered(query),mode="valid")/norm(piece,len(query))
    index = int(scores.argmax())
    return lo+index,float(scores[index])

def local_high_band(mix):
    # A first difference attenuates the long pitched notes in the accompaniment.
    return np.diff(mix.astype("d"),prepend=float(mix[0]))

def bounded_probes(mix, source, left, right):
    signal = local_high_band(mix[max(0,round((left-BEGIN)*RATE)):round((right-BEGIN)*RATE)])
    reference = local_high_band(source)
    block = RATE//100
    rms = np.sqrt((reference[:len(reference)//block*block].reshape(-1,block)**2).mean(axis=1))
    strong = np.flatnonzero(rms > rms.max()*.10)
    if not len(strong):
        return []
    first = strong[0]*block
    last = min((strong[-1]+1)*block, first+3*RATE)
    rows = []
    for lo,hi in zip(np.linspace(first,last,4,dtype=int)[:-1],np.linspace(first,last,4,dtype=int)[1:]):
        n = min(round(.35*RATE),hi-lo)
        if n < round(.075*RATE):
            continue
        offsets = range(lo,hi-n+1,block)
        start = max(offsets,key=lambda s:float(reference[s:s+n]@reference[s:s+n]))
        q = centered(reference[start:start+n])
        size = 1<<int(len(signal)+n-2).bit_length()
        cross = np.fft.irfft(np.fft.rfft(signal,size)*np.fft.rfft(q[::-1],size),size)
        scores = cross[n-1:len(signal)]/norm(signal,n)
        peak = int(scores.argmax())
        radius = round(.25*RATE)
        alt = max(np.max(scores[:max(0,peak-radius)],initial=-1),np.max(scores[peak+radius:],initial=-1))
        rows.append({"ref_s":start/RATE,"length_s":n/RATE,"peak_s":round(left+(peak-start)/RATE,6),
                     "score":round(float(scores[peak]),6),"alternate":round(float(alt),6)})
    return rows

def band_probes(mix, source, left, rate):
    def filtered(signal, band):
        coeff = np.fft.rfft(signal)
        freq = np.fft.rfftfreq(len(signal),1/rate)
        coeff[(freq<band[0]) | (freq>band[1])] = 0
        return np.fft.irfft(coeff,len(signal))

    probes = []
    for band in [(200,1500),(1500,5000),(5000,10500)]:
        s = filtered(source[:3*rate],band)
        x = filtered(mix,band)
        n = len(s)
        size = 1<<(len(x)+n-2).bit_length()
        cross = np.fft.irfft(np.fft.rfft(x,size)*np.fft.rfft(centered(s)[::-1],size),size)
        scores = cross[n-1:len(x)]/norm(x,n)
        peak = int(scores.argmax())
        radius = round(.25*rate)
        rival = max(np.max(scores[:max(0,peak-radius)],initial=-1),np.max(scores[peak+radius:],initial=-1))
        probes.append({"band_hz":band,"source_s":[0,n/rate],"peak_s":round(left+peak/rate,6),
                      "score":round(float(scores[peak]),6),"alternate":round(float(rival),6)})
    return probes

def agree(probes, score, separation):
    eligible = [w for w in probes if w["score"]>=score and w["score"]-w["alternate"]>=separation]
    return max(([b for b in eligible if abs(a["peak_s"]-b["peak_s"])<=.002] for a in eligible),
               key=lambda g:(len(g),sum(w["score"] for w in g)),default=[])

def revisit(mix, results, files):
    # Bracket each unconfirmed call by already found neighbors in original CODE order.
    first_pass = [row["video_s"] for row in results]
    for i,row in enumerate(results):
        if row["video_s"] is not None:
            continue
        left = int(next((t for t in reversed(first_pass[:i]) if t is not None),BEGIN))
        right = int(np.ceil(next((t for t in first_pass[i+1:] if t is not None),END)))
        path = files[row["use_id"]]
        signal = audio(["-i",str(path)])
        time_windows = bounded_probes(mix,signal,left,right)
        rate = 24000
        original = audio(["-i",str(path)],rate)
        recording = audio(["-ss",str(left),"-i",str(CLIP),"-t",str(right-left)],rate)
        bands = band_probes(recording,original,left,rate)
        row["bounded_search_s"] = [left,right]
        row["separate_time_probes"] = time_windows
        row["separate_band_probes"] = bands
        for tag,group in [("bounded_disjoint_time_probes",agree(time_windows,.60,.10)),
                          ("bounded_disjoint_bands",agree(bands,.30,.08))]:
            if len(group)>=2:
                row["state"] = tag
                row["video_s"] = round(float(np.median([w["peak_s"] for w in group])),6)
                break
        if row["video_s"] is None:
            weak = agree(bands,.12,.035)
            if len(weak)>=2:
                row["candidate_s"] = round(float(np.median([w["peak_s"] for w in weak])),6)
                row["state"] = "weaker_band_agreement_only"

def locate_window(signal, query, rate):
    n = len(query)
    size = 1 << int(len(signal)+n-2).bit_length()
    cross = np.fft.irfft(np.fft.rfft(signal,size)*np.fft.rfft(centered(query)[::-1],size),size)
    scores = cross[n-1:len(signal)]/norm(signal,n)
    peak = int(scores.argmax())
    radius = round(.25*rate)
    rival = max(np.max(scores[:max(0,peak-radius)],initial=-1),np.max(scores[peak+radius:],initial=-1))
    return peak,round(float(scores[peak]),6),round(float(rival),6)

def separate_music(results, files):
    rate = 16000
    bgm_rows = [r for r in records(SOURCE/"原位素材用点.jsonl") if r["role"]=="bgm_secondary"]
    def score_track(signal,track,at):
        source = centered(track)
        return round(float(centered(signal[at:at+len(track)]) @ source),6)
    with sqlite3.connect((CATALOG/"catalog.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
        for row in results:
            if row["video_s"] is not None or not row.get("candidate_s"):
                continue
            preceding = [r for r in bgm_rows if r["scene"].split(":")[-1]==row["scene"] and r["site"]["CODE"]<row["voice_code"]]
            bg = max(preceding,key=lambda r:r["site"]["CODE"])
            filename,sha = db.execute("""select relative_path,byte_sha256 from asset_call join asset_part using(canonical_id)
                join media_object using(object_id) where source='NP' and use_id=? and part='main'""",(bg["use_id"],)).fetchone()
            assert digest(CATALOG/filename)==sha
            music = audio(["-i",str(CATALOG/filename)],rate).astype("d")
            left = int(row["candidate_s"])-2
            voice = audio(["-i",str(files[row["use_id"]])],rate).astype("d")
            span = max(7,int(np.ceil(row["candidate_s"]-left+len(voice)/rate+.5)))
            mix = audio(["-ss",str(left),"-i",str(CLIP),"-t",str(span)],rate).astype("d")
            width = round(.55*rate)
            offsets = [.20,1.20,4.10]
            if span>7:
                offsets.append(span-.65)
            phases = []
            for off in offsets:
                k = round(off*rate)
                phase,score,_ = locate_window(music,mix[k:k+width],rate)
                phases.append({"clip_s":left+off,"window_s":.55,"phase_at_search_start":int(phase-k),"score":score})
            origin = phases[0]["phase_at_search_start"]
            if min(w["score"] for w in phases)<.95 or any(abs(w["phase_at_search_start"]-origin)>rate*.001 for w in phases):
                continue
            track = music[(np.arange(len(mix))+origin)%len(music)]
            gains = []
            for off in offsets:
                k=round(off*rate)
                sl=track[k:k+width]
                gains.append(float(sl @ mix[k:k+width]/(sl @ sl)))
            gain = float(np.median(gains))
            residual = mix-gain*track
            energy = np.cumsum(voice**2)
            first,last = np.searchsorted(energy,energy[-1]*np.array([.002,.998]))
            edges = (np.linspace(0,len(voice),4,dtype=int) if len(voice)>2.4*rate
                     else np.linspace(first,last,3,dtype=int))
            checks = []
            for a,b in zip(edges[:-1],edges[1:]):
                q=voice[a:b]
                at,score,rival=locate_window(residual,q,rate)
                checks.append({"source_s":[a/rate,b/rate],"peak_s":round(left+(at-a)/rate,6),
                               "score":score,"alternate":rival,"raw_mix_at_same_peak":score_track(mix,q,at)})
            row["music_separation"]={"bgm_call":bg["use_id"],"bgm_code":bg["site"]["CODE"],"bgm":bg["name"],
                "ogg_sha256":sha,"rate_hz":rate,"phase_unit":"samples at rate_hz","check_windows":phases,
                "mix_gain_per_window":[round(v,6) for v in gains],"subtracted_gain":round(gain,6),
                "search_clip_s":[left,left+span],"voice_windows":checks}
            group=agree(checks,.65,.10)
            if len(group)>=2 and all(w["source_s"][1]-w["source_s"][0]>=.075 for w in group):
                row["video_s"]=round(float(np.median([w["peak_s"] for w in group])),6)
                row["state"]="two_disjoint_probes_after_subtracting_verified_bgm"

def main():
    voice_path = SOURCE / "原语音用点.jsonl"
    print_path = SOURCE / "原正文核对.jsonl"
    voices = records(voice_path)
    printed = records(print_path)
    source_by_print = {(row["scene"],row["following_print"]["site"]["CODE"]):row for row in voices if row["following_print"]}
    print_ids = {(row["scene"],row["site"]["CODE"]) for row in printed}
    assert len(print_ids)==len(printed) and len(source_by_print)==641 and source_by_print.keys()<=print_ids
    clip_hash = digest(CLIP)
    assert clip_hash=="361afaaab7a2f6e20bcad4c6136401736b458cb5197d3581cbf2298b43c662df"
    mix = audio(["-ss",str(BEGIN),"-i",str(CLIP),"-t",str(END-BEGIN)])
    small = down(mix)
    width = round(LENGTH*RATE)//FACTOR
    fft_size = 1 << (len(small)+width-2).bit_length()
    spectrum = np.fft.rfft(small,fft_size)
    scale = norm(small,width)
    results = []
    files = {}
    with sqlite3.connect((CATALOG/"catalog.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
        for row in (r for r in voices if r["original_asset_key"]):
            name, rel, original_hash = db.execute("""select c.canonical_id,m.relative_path,m.byte_sha256 from asset_call c
                join asset_part p using(canonical_id) join media_object m using(object_id)
                where c.source='NP' and c.use_id=? and p.part='main'""",(row["use_id"],)).fetchone()
            path = CATALOG/rel
            files[row["use_id"]] = path
            assert digest(path)==row["offline_playability"]["ogg_sha256"]==original_hash
            source = audio(["-i",str(path)])
            probes = clip_probes(source)
            observations = []
            for offset,query in probes:
                q = centered(down(query))
                cross = np.fft.irfft(spectrum*np.fft.rfft(q[::-1],fft_size),fft_size)
                scores = cross[width-1:len(small)] / scale
                peak = int(scores.argmax())
                radius = round(.3*RATE/FACTOR)
                rival = max(np.max(scores[:max(0,peak-radius)],initial=-1),
                            np.max(scores[peak+radius:],initial=-1))
                exact = fine_match(mix,peak*FACTOR,query)
                at,score = exact
                observations.append({"ref_s":offset/RATE,"length_s":LENGTH,"peak_s":round(BEGIN+(at-offset)/RATE,6),
                    "score":round(score,6),"coarse_peak":round(float(scores[peak]),6),"coarse_alternate":round(float(rival),6)})
            # Require independent global searches to find the same source clock.
            accepted=[x for x in observations if x["score"]>=.68 and x["coarse_peak"]-x["coarse_alternate"]>=.10]
            groups=[[b for b in accepted if abs(b["peak_s"]-a["peak_s"])<=.012] for a in accepted]
            group=max(groups,key=lambda g:(len(g),sum(x["score"] for x in g)),default=[])
            pts=round(float(np.median([g["peak_s"] for g in group])),6) if len(group)>=2 else None
            results.append({"scene":row["following_print"]["line_ref"]["script"],"body_seq":row["following_print"]["line_ref"]["seq"],
               "voice_code":row["site"]["CODE"],"voice_file":row["site"]["FILE"],"print_code":row["following_print"]["site"]["CODE"],
               "use_id":row["use_id"],"requested_name":row["requested_name"],"canonical_id":name,"ogg_sha256":original_hash,
               "state":"two_or_more_disjoint_probes" if pts is not None else "unconfirmed","video_s":pts,"probes":observations})
    assert len(results)==68
    revisit(mix,results,files)
    separate_music(results,files)
    for r in results:
        r["print_identity"] = {"scene":r["scene"],"CODE":r["print_code"]}
        r["formal_seq_alias_is_unique_in_scene"] = sum(p["body_scene"]=="np_"+r["scene"] and p["body_seq"]==r["body_seq"] for p in printed)==1
    missing=[r for r in voices if not r["original_asset_key"]]
    print(json.dumps({"version":"r01","recording":CLIP.relative_to(ROOT).as_posix(),"recording_sha256":clip_hash,
        "interval_s":[BEGIN,END],"analysis_hz":RATE,"source_voice_sha256":digest(voice_path),"source_print_sha256":digest(print_path),
        "print_sites":len(print_ids),"print_sites_without_paired_new_story_voice":len(print_ids-source_by_print.keys()),
        "story_voice_requests":len(source_by_print),"missing_story_requests":sum(x["request_kind"]=="story_voice" for x in missing),
        "missing_ending_requests":sum(x["request_kind"]=="ending_voice" for x in missing),
        "distinct_missing_names":len({r["requested_name"] for r in missing}),"present_requests":len(results),
        "matched_in_clip":sum(r["video_s"] is not None for r in results),"calls":results},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
