"""Read-only, bounded pairwise screening of overlapping J1 Movie Maker takes.

Python -B -X utf8 isolation.py TAKE1 TAKE2 [TAKE3 ...] --output NEW.json
Never records, changes a take, kills a recorder, or decides release acceptance.
"""
import argparse
from bisect import bisect_left
from functools import lru_cache
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np

from render import PCK, local, need, read, save, sha
from qa import FF, RATE, voice_file, correlation_at_zero
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "take"))
from media_path import capture_path

SLOT = RATE // 60
THRESHOLD = .25
MIN_OWN = .78
ACTIVE_GUARD = 5 * 60
TIMEOUT = 7
LIMIT = 3
MIN_AC_RMS = 1e-7


def window_sums(x, width):
    # Each interval uses its own suffix and the next block's prefix. A loud
    # earlier cue must never cancel the tiny remaining energy of a fading one.
    blocks = np.pad(x, (0, width - len(x) % width)).reshape(-1, width)
    suffix = np.cumsum(blocks[:, ::-1], axis=1)[:, ::-1]
    suffix[:-1, 1:] += np.cumsum(blocks[1:, :-1], axis=1)
    return suffix.ravel()[:len(x)-width+1]


def CORR(track, sample):
    track, sample = np.asarray(track, dtype=float), np.asarray(sample, dtype=float)
    n, m = len(track), len(sample)
    need(n >= m > 1 and np.std(sample) >= MIN_AC_RMS, "No usable reference audio")
    ref = sample - sample.mean()
    size = 1 << (n+m-1).bit_length()
    dot = np.fft.irfft(np.fft.rfft(track, size)*np.fft.rfft(ref[::-1], size), size)[m-1:n]
    energy = window_sums(track*track, m) - np.square(window_sums(track, m))/m
    usable = energy >= m*MIN_AC_RMS**2
    scores = np.full(len(energy), -np.inf)
    scores[usable] = dot[usable] / np.sqrt(energy[usable] * np.sum(ref*ref))
    # A zero-variance target has no defined normalized coefficient. Never
    # convert missing evidence to a passing match by clipping the FFT result.
    for _ in range(4):
        peak = int(np.argmax(scores))
        need(np.isfinite(scores[peak]), "No target audio above the numerical floor")
        actual = track[peak:peak+m]
        if np.std(actual) >= MIN_AC_RMS:
            rho = correlation_at_zero(actual, ref)
            need(np.isfinite(rho) and abs(rho)<=1+1e-10, "Unstable direct correlation")
            return peak, float(np.clip(rho, -1, 1))
        scores[peak] = -np.inf
    raise ValueError("Insufficient stable target energy")


def measure(mix, sample, expected, radius):
    lo = max(0,expected-radius)
    hi = min(len(mix),expected+radius+len(sample))
    pos,rho = CORR(mix[lo:hi],sample)
    return dict(lag_ms=round((pos+lo-expected)*1000/RATE,3),correlation=round(rho,5),
                match_at_seconds=round((pos+lo)/RATE,6))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stamp(path):
    info = path.stat()
    return dict(dev=info.st_dev,inode=info.st_ino,size=info.st_size)


def flag(argv,key):
    need(argv.count(key)==1, "Missing or ambiguous switch "+key)
    return argv[argv.index(key)+1]


def from_filetime(number):
    return number / 10_000_000 - 11644473600


class Take:
    def __init__(self, job):
        self.job = local(job)
        self.name = job.name
        self.issues = []
        self.gaps = []
        self.meta = {"take": str(job)}
        self.paths = {}
        self.ready = False
        self.live = False
        try:
            self.load()
            self.ready = True
        except Exception as error:
            self.gaps.append(str(error))
        self.meta.update(issues=self.issues, unavailable=self.gaps, ready=self.ready)

    def check(self, passed, note):
        if not passed:
            self.issues.append(note)

    def load(self):
        receipt = local(self.job/"receipt.json")
        trace = local(self.job/"trace.json")
        deskfile = local(self.job/"desktop.json")
        diag = trace.is_file()
        if diag:
            r = read(trace)
            self.master = local(self.job/"take.ogv")
            self.check(r["pck"]==PCK and r["code"]==0, "Diagnostic PCK or status mismatch")
            self.meta["summary_sha256"] = sha(trace)
        else:
            origin = receipt if receipt.exists() else local(self.job/"invocation.json")
            r = read(origin)
            self.master = capture_path(self.job,r)
            self.live = not receipt.exists()
            self.meta["summary_sha256"] = sha(origin)
            self.check(r["package"]["Wingless.pck"]==PCK, "Capture PCK mismatch")
            if not self.live:
                self.check(r["status"]=="recorded_review_pending" and r["closed"] is True,
                           "Recorder did not close successfully")
        snap = stamp(self.master)
        self.identity = (snap["dev"],snap["inode"])
        self.meta.update(live=self.live, master=str(self.master), master_stamp=snap,
                         claimed_master_sha256=r.get("movie_sha256",r.get("capture_sha256")))
        if not diag and self.master.parent!=self.job:
            self.check(not (self.job/"record.ogv").exists(),"Ambiguous X/E master")
        if not diag and not self.live:
            self.check(snap["size"]==r["capture_bytes"],"Master length differs from receipt")
        self.check(self.master.stat().st_nlink==1, "Master is linked")
        timeline = local(self.job/"timeline.jsonl")
        # Snapshot only complete JSON lines. No share-denying file locks or OGV copy.
        with timeline.open("rb") as stream:
            size = os.fstat(stream.fileno()).st_size
            raw = stream.read(size)
        if self.live and not raw.endswith(b"\n"):
            raw = raw[:raw.rfind(b"\n")+1]
        sig = digest(raw)
        self.meta.update(timeline_sha256=sig, timeline_bytes=len(raw))
        if "timeline_sha256" in r:
            self.check(sig==r["timeline_sha256"],"Timeline hash mismatch")
        rows = [json.loads(row) for row in raw.splitlines() if row.strip()]
        boot = rows[0]
        need(boot["event"] in ("boot","start"),"No startup evidence")
        self.pid = boot.get("process_id",boot.get("pid"))
        driver = boot.get("audio_driver",boot.get("driver"))
        self.check(driver=="Dummy" and boot.get("fixed_fps",r.get("fps"))==60, "Wrong device or clock")
        self.check(r.get("sample_rate",r.get("audio_sample_rate"))==48000 and
                   r.get("channels",r.get("audio_channels"))==2, "Wrong capture audio format")
        user = Path(boot["user"])
        self.check(user==self.job/"roaming/Wingless/Candidate-20261212-RC02" and user.resolve()==user,
                   "Unexpected user profile")
        desk = read(deskfile) if deskfile.exists() else None
        argv = desk["command"] if desk else r["argv"]
        host = Path(argv[0]).parent
        self.check(host==self.job/"host" and host.resolve()==host and
                   Path(flag(argv,"--main-pack"))==host/"Wingless.pck" and
                   Path(flag(argv,"--write-movie"))==self.master and
                   Path(flag(argv,"--log-file"))==self.job/"engine.log" and
                   flag(argv,"--audio-driver")=="Dummy" and flag(argv,"--fixed-fps")=="60",
                   "Host, output path, log, device or FPS mismatch")
        self.paths = dict(host=host,user=user,movie=self.master,timeline=timeline,log=self.job/"engine.log")
        self.desktop = None
        if desk:
            launch = desk["launch"]
            self.start = from_filetime(launch["creation_time"])
            self.end = desk["ended"]
            self.desktop = launch["desktop_name"]
            self.check(launch["pid"]==self.pid and launch["desktop_owned"] and launch["desktop_closed"]
                       and launch["cleanup_ok"] and launch["returncode"]==0 and desk["windows"],
                       "Desktop identity or cleanup failed")
            if "desktop_sha256" in r:
                self.check(sha(deskfile)==r["desktop_sha256"],"Desktop receipt hash mismatch")
            self.meta["desktop_evidence"] = "closed"
        else:
            need(self.live, "Missing final desktop receipt")
            import psutil
            p = psutil.Process(self.pid)
            need(Path(p.exe())==Path(argv[0]), "Cannot verify active recorder image")
            self.start = p.create_time()
            self.end = time.time()
            witness = local(self.job/"isolation.json")
            if witness.is_file():
                launch = read(witness)
                self.check(launch["pid"]==self.pid and abs(from_filetime(launch["creation_time"])-self.start)<.1
                           and launch["desktop_owned"] and launch["window_verified"],"Invalid active desktop evidence")
                self.desktop = launch["desktop_name"]
                self.meta["desktop_evidence"]="live_observer"
            else:
                self.meta["desktop_evidence"]="pending"
                self.gaps.append("Private desktop receipt pending")
        if self.desktop:
            self.check(bool(re.fullmatch(r"d77_private_[0-9a-f]{32}",self.desktop)),"Unexpected desktop identity")
        elif desk:
            self.gaps.append("Desktop ID unavailable")
        self.points = [(self.start+row["time_us"]/1e6,row["frame"]) for row in rows if "time_us" in row]
        self.last = rows[-1]["frame"] - (ACTIVE_GUARD if self.live else 0)
        need(self.last>0, "Too early to read a complete window")
        self.short = (r["start"],r["end"]) if diag else None
        self.timed = bool(self.points)
        if self.timed:
            need(all(a[0]<=b[0] and a[1]<=b[1] for a,b in zip(self.points,self.points[1:])),
                 "Nonmonotonic media/run-time mapping")
            self.end = min(self.end,self.points[-1][0])
            self.begin = self.points[0][0]
        else:
            need(diag and self.short[1]-self.short[0]<=1200,"Missing media/run-time mapping")
            self.begin = self.start
        self.voices = []
        self.paths_played = set()
        for row in rows:
            if row["event"]!="audio_start":
                continue
            uri = row.get("path","")
            self.paths_played.add(Path(uri).stem)
            if self.short and not self.short[0]<=row["frame"]<self.short[1]:
                continue
            if row["channel"]=="voice" and row["frame"]+100 < self.last:
                self.voices.append(dict(uri=uri,frame=row["frame"],step=row.get("step"),
                    wall=self.start+row["time_us"]/1e6 if self.timed else None))
        self.meta.update(pid=self.pid,desktop=self.desktop,user=str(user),host=str(host),driver=driver,
            process_created=self.start,observed_start=self.begin,observed_end=self.end,
            timed=self.timed,last_complete_frame=self.last,available_voices=len(self.voices))
        if self.live:
            self.gaps.append("Open timeline: confirm again after closure")

    def at(self,instant):
        i = bisect_left(self.points,(instant,-1))
        if not 0<i<len(self.points):
            return None
        (a,x),(b,y) = self.points[i-1:i+1]
        pos=x if b==a else round(x+(y-x)*(instant-a)/(b-a))
        if pos+150>self.last or y-x>450:
            return None
        return pos, y-x, round(b-a,3)


@lru_cache(maxsize=40)
def pcm(path,frame,nframes):
    # Input seek decodes a small interval; FFmpeg may need Vorbis preroll.
    need(0<=frame and 0<nframes<=1200,"Window outside probe limits")
    argv=[str(FF),"-hide_banner","-nostdin","-v","error","-threads","1","-filter_threads","1",
          "-ss",f"{frame/60:.9f}","-i",str(path),"-map","0:a:0","-vn","-t",f"{nframes/60:.9f}",
          "-af","asetpts=N/SR/TB,aresample=12000,highpass=f=140","-ar",str(RATE),"-ac","1","-f","f32le","-"]
    proc=subprocess.run(argv,timeout=TIMEOUT,capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW|subprocess.IDLE_PRIORITY_CLASS)
    need(proc.returncode==0 and not proc.stderr.strip(), "Incomplete or unreadable seek window")
    data=np.frombuffer(proc.stdout,dtype="<f4")
    need(len(data)>0 and np.isfinite(data).all(),"No finite audio")
    return data


def window(take,start,count):
    data=pcm(take.master,start,count)
    need(abs(len(data)-count*SLOT)<=1, "Short audio window")
    return data


def cross_check(other,track,hits,lo):
    # Different speakers or background notes can share a narrow spectral peak.
    # A sustained match must recur at the same sample offset or in a long window.
    peak=max(hits,key=lambda hit:hit["cross_rho"])
    start=round((peak["cross_at_frame"]-lo)*SLOT-peak["reference_offset"]*RATE)
    fixed=[]
    for k in (720,4080,7920,11520):
        if start+k<0 or start+k+4560>len(other) or k+4560>len(track):
            continue
        ref=track[k:k+4560].astype(float)
        target=other[start+k:start+k+4560].astype(float)
        if np.std(ref)<.005 or np.std(target)<MIN_AC_RMS:
            continue
        fixed.append(dict(source_ms=round(1000*k/RATE),rho=round(float(np.corrcoef(target,ref)[0,1]),5)))
    long=track[720:15120]
    score=None
    if len(other)>=len(long)>=9600 and np.std(long)>=.005:
        _,rho=CORR(other.astype(float),long.astype(float))
        score=round(rho,5)
    # Keep isolated peaks as unresolved review notes; do not silently count a pass.
    above=[r["source_ms"] for r in fixed if r["rho"]>=THRESHOLD]
    sustained=bool((score is not None and score>=THRESHOLD) or
                   (len(above)>=2 and max(above)-min(above)>=380))
    isolated=bool(peak["cross_rho"]>=THRESHOLD and not sustained)
    return dict(long_peak=score,long_window_ms=round(1000*len(long)/RATE),
                fixed_offset_windows=fixed,isolated_peak=isolated,flag=sustained)


def check_voice(src,dst,v,mapping):
    original=voice_file(v["uri"])
    track=pcm(original,0,84)
    start=max(v["frame"]-18,0)
    own=window(src,start,v["frame"]-start+90)
    if dst.short:
        lo,hi=dst.short
        mode="whole diagnostic cut"
    else:
        position,gap,interval=mapping
        pad=min(450,max(90,gap))
        lo=max(0,position-pad)
        hi=min(dst.last,position+pad+82)
        mode="interpolated elapsed game time"
    other=window(dst,lo,hi-lo)
    hits=[]
    for offset in (.06,.34,.66):
        k=round(offset*RATE)
        sample=track[k:k+4560]
        if len(sample)<3150 or np.std(sample)<.005:
            continue
        ownmark=measure(own,sample,(v["frame"]-start)*SLOT+k,1800)
        if ownmark["correlation"]<MIN_OWN or abs(ownmark["lag_ms"])>110:
            continue
        where,rho=CORR(other.astype(float),sample.astype(float))
        if np.std(other[where:where+len(sample)])<.0005 and rho>=THRESHOLD:
            # Keep the finding even if the strongest match is quiet.
            ownmark["quiet_cross_peak"]=True
        hits.append(dict(ownmark,reference_offset=offset,cross_rho=round(rho,5),
                         cross_at_frame=round(lo+where/SLOT,2)))
    need(hits, "Own voice below confidence threshold")
    return dict(frame=v["frame"],step=v["step"],source_sha256=original.stem,wall=v["wall"],
                own_range=[start,start+len(own)//SLOT],other_range=[lo,hi],mapping=mode,
                interpolation=mapping,source_pcm_sha256=digest(track),own_pcm_sha256=digest(own),
                other_pcm_sha256=digest(other),other_rms=round(float(np.std(other)),6),windows=hits,
                **cross_check(other,track,hits,lo))


def direction(src,dst,lo,hi):
    result=dict(source=src.name,target=dst.name,marks=[],unavailable=[])
    candidates=[]
    for v in src.voices:
        if Path(v["uri"]).stem in dst.paths_played:
            continue
        if src.timed and not lo+.3<=v["wall"]<=hi-2:
            continue
        mapping=dst.at(v["wall"]) if dst.timed and src.timed else None
        if dst.timed and not mapping:
            continue
        candidates.append((v,mapping))
    result["eligible"]=len(candidates)
    if not candidates:
        result["unavailable"].append("No distinct voiced anchor in confirmed overlap")
    if src.timed:
        candidates.sort(key=lambda pair:(pair[1][1] if pair[1] else 0,abs(pair[0]["wall"]-(lo+hi)/2)))
    seen=set()
    for v,mapping in candidates[:LIMIT]:
        if Path(v["uri"]).stem in seen:
            continue
        try:
            mark=check_voice(src,dst,v,mapping)
        except (OSError,ValueError,subprocess.SubprocessError) as err:
            result["unavailable"].append(dict(frame=v["frame"],error=str(err)))
            continue
        result["marks"].append(mark)
        seen.add(mark["source_sha256"])
        if len(result["marks"])>=2 or mark["flag"]:
            break
    result["status"]="review" if any(m["flag"] for m in result["marks"]) else (
        "isolated_peak" if any(m["isolated_peak"] for m in result["marks"]) else
        "sampled" if result["marks"] else "insufficient")
    return result


def pair(a,b):
    row=dict(takes=[a.name,b.name],status="insufficient",conflicts=[],directions=[])
    if not a.ready or not b.ready:
        return row
    lo,hi=max(a.begin,b.begin),min(a.end,b.end)
    row.update(overlap_seconds=round(max(0,hi-lo),3),start=lo,end=hi,
               timing="event-clock" if a.timed and b.timed else "process overlap and full diagnostic cut")
    if hi<=lo:
        row["status"]="not_concurrent"
        return row
    for key in a.paths:
        if a.paths[key]==b.paths[key]:
            row["conflicts"].append("shared "+key)
    if a.identity==b.identity:
        row["conflicts"].append("same media file")
    if a.desktop and a.desktop==b.desktop:
        row["conflicts"].append("same desktop")
    if a.pid==b.pid:
        row["conflicts"].append("same process")
    if row["conflicts"] or a.issues or b.issues:
        row["status"]="review"
        return row
    dirs=[direction(a,b,lo,hi),direction(b,a,lo,hi)]
    row["directions"]=dirs
    if any(d["status"]=="review" for d in dirs):
        row["status"]="review"
    elif any(d["status"]=="isolated_peak" for d in dirs):
        row["status"]="isolated_peak"
    elif all(d["status"]=="sampled" for d in dirs):
        row["status"]="provisional" if a.gaps or b.gaps else "sampled"
    return row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("takes",nargs="+",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    need(2<=len(args.takes)<=7 and len(set(args.takes))==len(args.takes), "Need 2..7 different takes")
    output=local(args.output)
    need(not output.exists() and output.suffix==".json" and output.parent.is_dir()
         and not any(output.is_relative_to(p) for p in args.takes),"Need a fresh J1 report outside the takes")
    started=time.time()
    takes=[Take(p) for p in args.takes]
    pairs=[]
    for a,b in itertools.combinations(takes,2):
        try:
            pairs.append(pair(a,b))
        except (OSError,ValueError,KeyError,IndexError,subprocess.SubprocessError) as error:
            pairs.append(dict(takes=[a.name,b.name],status="insufficient",reason=str(error)))
    for t in takes:
        if t.ready:
            try:
                current=stamp(t.master)
                initial=t.meta["master_stamp"]
                t.check(t.identity==(current["dev"],current["inode"]) and current["size"]>=initial["size"]
                        and (t.live or current==initial),"Master changed during scan")
            except OSError:
                t.gaps.append("Master disappeared during scan")
                t.ready=False
    relevant=[p for p in pairs if p["status"]!="not_concurrent"]
    conflict=any(t.issues for t in takes) or any(p["status"]=="review" for p in pairs)
    ok=(bool(relevant) and all(p["status"]=="sampled" for p in relevant)
        and all(t.ready and not t.gaps for t in takes)
        and all(any(t.name in p["takes"] for p in relevant) for t in takes))
    code=4 if conflict else 0 if ok else 3
    result=dict(schema="wingless-j1-overlap/1",script_sha256=sha(Path(__file__)),pck=PCK,start=started,
        elapsed=round(time.time()-started,3),exit_code=code,takes=[t.meta for t in takes],pairs=pairs,
        windows_read=pcm.cache_info().misses,
        limits="12 kHz mono, 140 Hz high-pass, up to two distinct cues per direction, 380 ms windows. Own rho >= .78, "
               "abs(lag) <= 110 ms. Target windows with AC RMS < 1e-7 have undefined rho. "
               "Other rho >= .25 on one short window is inconclusive. Long or "
               "two nonoverlapping fixed-offset windows >= .25 request review. Short and approximate "
               "overlap screening only. No full OGV digest, full-take guarantee or exclusion of masking.")
    save(output,result)
    print(json.dumps(dict(exit_code=code,seconds=result["elapsed"],pairs=[(p["takes"],p["status"]) for p in pairs])))
    return code


if __name__=="__main__":
    sys.exit(main())
