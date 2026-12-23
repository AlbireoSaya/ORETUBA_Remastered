"""Verify clock02 on its original artifacts, without starting the engine."""
import json
import numpy as np
from replay import NEW_HASH, P, R, PCM, RATE, db, load_probe, read, read_pcm, sha

if not __debug__:
    raise RuntimeError("Use Python without optimization.")
d,captures=load_probe("clock02",NEW_HASH)
z=d["clock_controls"]
marks=z["marks"]
trace=z["trace"]
get=lambda key:trace[marks[key]]
audio=lambda key:get(key)["audio"]
segment=lambda name,end:trace[marks[name]:marks[end]]
assert z["driver"]=="Dummy" and z["latency"]==.020 and z["live"] and not z["dropped"]
assert sha(R/"clock02/master.f32")==z["sha256"]
pcm=read_pcm("clock02")
assert len(pcm)==trace[-1]["mix_frames"]
assert all(r["paused"] and not r["audio"]["playing"] and r["audio"]["elapsed"]==audio("pause")["elapsed"]
           for r in segment("pause","step"))
assert get("step")["paused"] and not audio("step")["playing"]
assert abs(audio("step")["elapsed"]-audio("held")["elapsed"]-1/60)<1e-12
assert audio("step")["elapsed"]==audio("resume")["elapsed"] and audio("resume")["playing"]
assert not get("resume")["paused"] and not audio("mute")["enabled"] and audio("unmute")["playing"]
assert all(not row["audio"]["playing"] and not row["mouth"] for row in segment("mute","unmute"))
assert audio("replay")["elapsed"]==get("replay")["t"]==0 and audio("replay")["playing"]
assert get("input")["wait"]==.15 and get("input")["id"]!=get("input")["shown"]
assert all(i["audio"]["playing"] and i["audio"]["voice_id"]=="ASU1159" for i in segment("resume","mute"))
assert min(np.diff([i["audio"]["elapsed"] for i in segment("resume","mute")]))>=0
pose=segment("input","mute")
when=next(i for i,r in enumerate(pose) if r["shown"]==get("input")["id"])
edges=[pose[i]["t"]-pose[0]["t"] for i in [when-1,when]]
assert edges[0]<.15<=edges[1]
line=segment("auto","new_character")
assert all(row["auto"] and row["audio"]["voice_id"]=="ASU1159" and row["id"]==row["shown"]=="portrait:asu_g13x" for row in line)
assert all(row["audio"]["playing"] for row in line)
assert min(np.diff([row["audio"]["elapsed"] for row in line]))>=0
assert audio("new_character")["voice_id"]=="BAN1002" and audio("new_character")["elapsed"]==0.
assert get("new_character")["shown"]=="portrait:ban01" and get("playing_next")["mouth"]>0
out={"captures":captures,"candidate":NEW_HASH,"driver":z["driver"],"live_override":z["live"],"latency":z["latency"],
     "frames":len(trace),"pause_s":audio("pause")["elapsed"],"step_s":audio("step")["elapsed"],
     "resume_s":audio("resume")["elapsed"],"switch_edges_s":edges,"mouth_errors":{},"tails":{}}
for actor in ("asu","ban"):
    curve=np.asarray(read(P/("project/motion/voices/"+actor+".json")),np.float32)
    group=[x for x in trace if x["audio"]["character_id"]==actor]
    assert all(r["audio"]["mouth"]==r["mouth"] for r in group)
    error=max(abs(float(np.interp(i["audio"]["elapsed"]*100,np.arange(len(curve)),curve))-i["mouth"]) for i in group)
    assert error<1.1e-6
    out["mouth_errors"][actor]=dict(frames=len(group),max_error=error)
for start,finish in (("pause","held"),("mute","unmute")):
    data=pcm[get(start)["mix_frames"]:get(finish)["mix_frames"]]
    tail=int(np.flatnonzero((data!=0).any(axis=1))[-1]+1)
    out["tails"][start]=dict(last_plus_one=tail,nonzero_duration_ms=tail*1000/RATE,zero_frames_rest=len(data)-tail)
    assert tail<=512 and len(data)-tail>=11000
a=get("full_line")["mix_frames"]; b=get("new_character")["mix_frames"]
# Search a voiced portion, then compare every PCM frame against both channels.
expected=np.rint(PCM*32768).astype("<i2")
actual=np.rint(pcm[a:b]*32767).astype("<i2")
start=actual[:,0].tobytes().find(expected[33400:47400].tobytes())
assert start>=0 and start%2==0
lag=start//2-33400
assert lag>=0 and len(actual)>=lag+len(expected)
bad=np.flatnonzero((actual[lag:lag+len(expected)]!=expected[:,None]).any(axis=1))
first,last=np.flatnonzero(expected!=0)[[0,-1]]
assert bad[-1]<512<first and not np.any(actual[lag+len(expected):])
assert np.array_equal(actual[lag+first:lag+last+1],np.repeat(expected[first:last+1,None],2,axis=1))
out["automatic"]={"source":get("full_line")["id"],"next":get("new_character")["id"],
    "old_voice":audio("full_line")["voice_id"],"new_voice":audio("new_character")["voice_id"],
    "action_wall_s":(get("new_character")["us"]-get("full_line")["us"])/1e6,
    "mix_frames_before_change":b-a,"fixed_offset":lag,"src_frames":len(expected),
    "diffs_within_intro_silence":len(bad),"first_last_nonzero":[int(first),int(last)],"mismatches_in_spoken_portion":0,
    "max_initial512_dbfs":db(abs(pcm[a:a+512]).max()),"new_voice_open":get("playing_next")["mouth"]}
print(json.dumps(out,indent=2))

