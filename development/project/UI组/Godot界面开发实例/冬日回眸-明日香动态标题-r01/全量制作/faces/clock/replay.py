"""Read local traces only. Replay the exact, fingerprint-pinned clock functions with a mocked device.
No Godot process, playback hardware, input events or project file writes. Print a report to stdout.
"""
from pathlib import Path
from hashlib import sha256
from math import floor
import json
import re
import wave
import numpy as np

F=Path(__file__).resolve().parent.parent
P=F.parent
S=P.parent
R=P.parents[5]/"临时/Wingless-FullMotion-20261219/release"
OLD=F/"history/r1k/voice.gd"
NEW=P/"project/motion/faces/voice.gd"
CURVE=P/"project/motion/voices/asu.json"
SOURCE=S/"project/actor/voice/asuka.wav"
OLD_HASH="a8a3d19901eed7b570e6e3a73eb23cc6588f63b5dca98eacec834595847b1bc0"
NEW_HASH="44fdc325bb1fadbccad9b8f256ecd7df8a44dc7b4bc18ae8be149daee61eae33"
def sha(path):
    return sha256(path.read_bytes()).hexdigest()
def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
LEVELS=np.asarray(read(CURVE),np.float32)
with wave.open(str(SOURCE),"rb") as src:
    assert src.getnchannels()==1 and src.getsampwidth()==2 and src.getframerate()==44100
    PCM=np.frombuffer(src.readframes(src.getnframes()),dtype="<i2").astype(float)/32768
RATE=44100
assert len(PCM)==551250 and len(LEVELS)==1251
def db(v):
    return round(float(20*np.log10(max(v,1e-12))),4)
def rms(x):
    return (float(np.mean(x**2))**.5) if len(x) else 0.

class Player:
    """Each positive delta comes from consecutive captured voice_time readings.
    Simulated seeks are ideal instantaneous source repositioning, not codec or hardware measurements.
    """
    def __init__(self):
        self.playing=False
        self.pos=0.
        self.age=0.
        self.at=0.
        self.seeks=[]
        self.starts=[]
        self.stops=0
    def play(self,t):
        self.playing=True
        self.pos=t
        self.starts.append(t)
    def stop(self):
        self.playing=False
        self.stops+=1
    def seek(self,t):
        a,b=int(round(self.pos*RATE)),int(round(t*RATE))
        section=PCM[a:b] if b>a else PCM[b:a]
        self.seeks.append(dict(action_s=self.at,from_s=self.pos,to_s=t,jump_ms=(t-self.pos)*1000,
                               section_rms_dbfs=db(rms(section)), peak_pcm=float(np.max(abs(section))) if len(section) else 0.))
        self.pos=t
    def get_playback_position(self):
        return self.pos
    def get_time_since_last_mix(self):
        return self.age

def load_clock(path,live=True,ms=20):
    # Extract a few simple statements, only from these two author-controlled, frozen sources.
    # Python equivalents of GDScript syntax and scalar math are the only substitutions.
    if not __debug__ or path not in (OLD,NEW):
        raise RuntimeError("Use Python without optimization and a frozen script.")
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=(OLD_HASH if path==OLD else NEW_HASH):
        raise ValueError("Unrecognized voice.gd")
    source=raw.decode("utf-8")
    def function(name):
        pat=r"(?ms)^func "+name+r"\([^)]*\)\s*->\s*\w+:\n(.*?)(?=^func |^static func |\Z)"
        body=re.search(pat,source).group(1).rstrip().replace("\t","    ")
        body=body.replace("var ","").replace(":=","=").replace("_voice.is_empty()","(not _voice)")
        body=body.replace("_levels.size()","len(_levels)").replace("_levels[i]","float(_levels[i])")
        body=body.replace("_levels[i + 1]","float(_levels[i + 1])")
        args="delta, paused" if name=="tick" else ""
        return "def "+name+"("+args+"):\n    global _started, _elapsed, _mouth, _check_at\n"+body+"\n"
    player=Player()
    env={"__builtins__":{},"len":len,"float":float,"floori":floor,"minf":min,"maxf":max,
         "lerpf":lambda a,b,f:a+(b-a)*f,"absf":abs,"clampf":lambda x,a,b:min(max(x,a),b),
         "is_instance_valid":lambda obj:obj is not None,"AudioServer":player,"_player":player,
         "_voice":"ASU1159","_enabled":True,"_started":False,"_elapsed":0.,"_duration":12.5,
         "_levels":LEVELS,"_hz":100.,"_check_at":0.,"_mouth":0.,"_latency":ms/1000.,"_live":live,
         "true":True,"false":False}
    for key in ("MAX_DRIFT","CHECK_INTERVAL"):
        v=re.search(r"(?m)^const "+key+r" := ([0-9.]+)",source)
        if v: env[key]=float(v.group(1))
    code="\n".join(function(n) for n in ("_silence","_active","_sample","tick"))
    exec(compile(code,str(path)+"-pinned-fragment","exec"),env)
    return env,player

def array(tr):
    return np.asarray([[r["t"],r["us"]/1e6,r["audio"]["voice_time"],r["mix_frames"]/RATE] for r in tr])
def ages(tr,method):
    # No since_mix in daily*. Estimate from the interval between the last visible
    # old head and first new head. Also bracket the initial uncertainty.
    a=array(tr)
    if method=="recorded":
        return np.array([r["since_mix"] for r in tr])
    if method=="zero":
        return np.zeros(len(a))
    if method=="one_block":
        return np.full(len(a),4096./RATE)
    assert method=="midpoint"
    heads=np.rint(a[:,2]*RATE).astype(int)
    onset=np.where(np.r_[True,heads[1:]!=heads[:-1]],np.arange(len(a)),0)
    idx=np.maximum.accumulate(onset)
    return np.maximum(0,a[:,1]-(a[idx,1]+a[np.maximum(0,idx-1),1])/2)
def replay(path,tr,live,ms,method):
    runner,p=load_clock(path,live,ms)
    tick=runner["tick"]
    # replay starts with command("replay") -> _sample(0) before the first trace frame.
    tick(0.,False)
    prior=0.
    prevpos=0.
    dt=ages(tr,method)
    elapsed=[]
    mouths=[]
    for r,age in zip(tr,dt):
        x=r["t"]
        v=r["audio"]["voice_time"]
        p.pos+=v-prevpos
        p.age=float(age)
        p.at=x
        mouths.append(tick(x-prior,False))
        elapsed.append(runner["_elapsed"])
        prior=x
        prevpos=v
    elapsed=np.array(elapsed)
    mouths=np.array(mouths)
    head=array(tr)[:,2]
    target=np.maximum.accumulate(np.minimum(12.5,np.maximum(0,head-np.maximum(0,ms/1000-dt))))
    expected=np.interp(target*100,np.arange(len(LEVELS)),LEVELS)
    if not live:
        target=np.array([r["audio"]["elapsed"] for r in tr]); expected=np.array([r["audio"]["mouth"] for r in tr])
    out={"live":live,"latency_ms":ms,"age":method,"play_calls":p.starts,"stop_calls":p.stops,
        "seeks":len(p.seeks),"forward_sum_ms":sum(max(0,x["jump_ms"]) for x in p.seeks),
        "reverse_sum_ms":-sum(min(0,x["jump_ms"]) for x in p.seeks),
        "source_sections_above_minus40dBFS":sum(1 for x in p.seeks if x["jump_ms"]>0 and x["section_rms_dbfs"]>-40),
        "mouth_cursor_end_s":float(elapsed[-1]),"head_end_s":p.pos,
        "end_open":float(mouths[-1]),"monotone":bool(np.all(np.diff(elapsed)>=0))}
    if path==NEW or not live:
        out.update(max_expected_cursor_error_ms=float(abs(elapsed-target).max()*1000),
                   max_expected_mouth_error=float(abs(mouths-expected).max()))
        assert out["max_expected_cursor_error_ms"]<.00001 and out["max_expected_mouth_error"]<=1.1e-6
        assert not p.seeks and p.starts==[0.] and p.stops==0
    if ms==20 and method in ("recorded","midpoint"):
        out["seek_details"]=p.seeks
    return out

def load_probe(folder,pinned):
    p=R/folder
    config=read(p/"combined.json")
    assert config["inputs"]["motion/faces/voice.gd"]==pinned
    probe=read(p/"probe.json")
    assert not probe["errors"]
    return probe["details"],{k:sha(p/k) for k in ("actual.json","combined.json","helpers.json","probe.json","master.f32") if (p/k).is_file()}

def describe_trace(z):
    tr=z["trace"]; a=array(tr)
    action,wall,head,mix=a.T
    # Centered slope and intercept remove startup phase; neither is an audio quality metric.
    final=a[-1]
    exposure=[]
    for t0,t1 in [(0,1.8),(1.8,3.8),(3.8,6.4),(6.4,8.7)]:
        mask=(action>=t0)&(action<t1)
        exposure.append(dict(action_range=[t0,t1],n=int(mask.sum()),avg_head_minus_t_ms=1000*float((head-action)[mask].mean())))
    out=dict(rows=len(tr),action_s=final[0],wall_s=final[1],head_s=final[2],
        mix_s=final[3] if final[3] else None,
        action_minus_head_ms=float((action[-1]-head[-1])*1000),
        action_minus_wall_ms=float((action[-1]-wall[-1])*1000),
        launched_head_s=float(a[0,2]),discarded=z["dropped"],early_and_late=exposure,
        slope_head_per_wall=float(np.polyfit(wall,head,1)[0]),
        stage_matches_audio=all(r["mouth"]==r["audio"]["mouth"] for r in tr),
        action_matches_audio=all(r["t"]==r["audio"]["elapsed"] for r in tr),
        same_stream=all(r["audio"]["playing"] and r["audio"]["voice_id"]=="ASU1159" for r in tr),
        max_wall_frame_ms=float(np.diff(wall).max()*1000),max_action_frame_ms=float(np.diff(action).max()*1000))
    assert out["same_stream"] and out["stage_matches_audio"] and out["action_matches_audio"] and not out["discarded"]
    if final[3]:
        out["action_minus_mix_ms"]=float((action[-1]-mix[-1])*1000)
        out["mix_blocks_4096"]=float(final[3]*RATE/4096)
        out["max_abs_head_minus_mix_ms"]=float(abs(head-mix).max()*1000)
    return out

def read_pcm(case):
    return np.fromfile(R/case/"master.f32",dtype="<f4").reshape(-1,2)
def inspect_master():
    four,five,six,clock=[read_pcm(x) for x in ("daily04","daily05","daily06","clock01")]
    assert np.array_equal(four,six)
    changes=np.flatnonzero((five!=six[:len(five)]).any(axis=1))
    assert changes[-1]==511
    assert np.array_equal(five[512:],six[512:len(five)])
    assert np.array_equal(clock[:len(four)],four)
    expected=np.rint(PCM*32768).astype(np.int16)
    observed=np.rint(clock*32767).astype(np.int16)
    lag=int(np.flatnonzero(observed[:,0])[0]-np.flatnonzero(expected)[0])
    errors=np.count_nonzero(observed[lag:lag+len(expected)]!=expected[:,None],axis=0)
    assert np.all(errors==0) and np.count_nonzero(clock[:lag])==np.count_nonzero(clock[lag+len(expected):])==0
    return dict(master04_06_identical=True,master05_frames=len(five),master06_frames=len(six),
        first_diff_05_06=int(changes[0]),last_diff_05_06=int(changes[-1]),diff_stereo_frames=len(changes),
        initial05_512_peak=float(abs(five[:512]).max()),initial05_512_peak_dbfs=db(abs(five[:512]).max()),
        master05_byte_identical_from_frame512_to_end=True,clock01_includes_full_06=True,
        samples_per_channel=len(expected),clock01_master_frames=len(clock),clock01_fixed_offset=lag,
        errors_per_channel=errors.tolist(),outside_nonzero=0)
def controls():
    out={}
    for live in (True,False):
        env,p=load_clock(NEW,live,20)
        tick=env["tick"]; tick(0.,False)
        p.pos=1.82; p.age=.008
        tick(1.808,False)
        assert abs(env["_elapsed"]-1.808)<1e-9
        tick(0.,True); frozen=env["_elapsed"]
        assert not p.playing
        tick(0.,True)
        assert frozen==env["_elapsed"]
        tick(1./60,True)
        stepped=env["_elapsed"]
        assert not p.playing and abs(stepped-frozen-1/60)<1e-8
        tick(0.,False)
        assert p.playing and p.starts==[0.,stepped]
        if live:
            p.pos=5.0
            tick(15.,False)
            assert p.playing and env["_active"]()
            p.pos=12.5; p.age=.05
            tick(.03,False)
            assert p.playing and env["_active"]()
            p.playing=False
            tick(.04,False)
        else:
            tick(15.,False)
        assert not env["_active"]() and not p.playing and not env["_mouth"] and not p.seeks
        for guard in [dict(_voice=""),dict(_enabled=False),dict(_duration=0.)]:
            muted,mp=load_clock(NEW,live,20)
            muted.update(guard)
            assert not muted["tick"](.25,False) and not mp.playing and not muted["_active"]()
        out["live" if live else "dummy"]=dict(frozen_s=frozen,step_s=stepped,starts_s=p.starts,
            seeks=len(p.seeks),silent_guards_checked=3,end_active=env["_active"](),end_mouth=env["_mouth"])
    return out

def actual_clock(z):
    rows=z["trace"]
    assert z["driver"]=="Dummy" and z["live"] is True and z["latency"]==.02 and z["dropped"]==0
    assert sha(R/"clock01/master.f32")==z["sha256"]
    active=np.array([r["audio"]["playing"] for r in rows])
    elapsed=np.array([r["audio"]["elapsed"] for r in rows])
    cursor=np.array([r["audio"]["voice_time"] for r in rows])[active]
    mouths=np.array([r["mouth"] for r in rows])
    targets=np.interp(elapsed*100,np.arange(len(LEVELS)),LEVELS)
    endframe=int(np.flatnonzero(~active)[0])
    assert np.all(~active[endframe:]) and all(r["mouth"]==r["audio"]["mouth"] for r in rows)
    assert np.min(np.diff(elapsed))>=0 and abs(targets-mouths).max()<1.1e-6
    assert not rows[-1]["audio"]["active"] and not mouths[-1] and elapsed[-1]==12.5
    return dict(rows=len(rows),forced_live=True,driver=z["driver"],simulated_latency_seconds=z["latency"],
        audio_end_us=z["end_us"],first_inactive_row=endframe,monotone=True,
        max_mouth_minus_curve_error=float(abs(targets-mouths).max()),zero_tail=bool(np.all(mouths[endframe:]==0)),
        active_elapsed_minus_head_ms=list(map(float,np.quantile((elapsed[active]-cursor)*1000,[0,.5,1]))))

if __name__=="__main__":
    report=dict(base=OLD_HASH,candidate=NEW_HASH,curve=sha(CURVE),audio=sha(SOURCE),
        note="Pinned GDScript functions via syntax translation, mock player advances only by measured source head increments. Seek repositions instantly in this model. daily04-06 have no measured mix age. mix01 ages are sampled after the runtime tick. No physical device assertion.",
        captures={},observed={},policy={},master=inspect_master(),controls=controls())
    for folder in ("daily04","daily05","daily06","mix01","clock01"):
        probe,hashes=load_probe(folder,NEW_HASH if folder=="clock01" else OLD_HASH)
        report["captures"][folder]=hashes
        if folder=="clock01":
            report["clock01"]=actual_clock(probe["clock_test"])
            continue
        for key in (["plain","capture"] if folder=="mix01" else ["daily"]):
            name=folder+"-"+key if key!="daily" else folder
            data=probe["mix_check"][key] if key!="daily" else probe["daily"]
            trace=data["trace"]
            report["observed"][name]=describe_trace(data)
            if key=="daily": assert trace[-1]["mix_frames"]==len(read_pcm(folder))
            policy=report["policy"][name]={}
            methods=["recorded"] if key!="daily" else ["midpoint","zero","one_block"]
            for path,label in [(OLD,"old"),(NEW,"new")]:
                policy[label]=[replay(path,trace,False,0,methods[0])]
                for method in methods:
                    for ms in [0,10,20,40,80]:
                        policy[label].append(replay(path,trace,True,ms,method))
    print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))

