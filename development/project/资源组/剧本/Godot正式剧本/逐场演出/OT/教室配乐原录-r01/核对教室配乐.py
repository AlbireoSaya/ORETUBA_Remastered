from pathlib import Path
import sqlite3, json, hashlib, subprocess
import numpy as np


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def audio(path):
    cmd = ["ffmpeg", "-nostdin","-v","error","-i",str(path),"-map","0:a:0","-ac","1","-ar",str(rate),"-f","f32le","pipe:1"]
    return np.frombuffer(subprocess.check_output(cmd), dtype="<f4")

def measure(template, start, end):
    # Match several disjoint excerpts independently, back-projecting each to file time zero.
    windows = []
    short = len(template) < 2*rate
    duration = 0.24 if short else 0.65
    for offset in ([0.12,0.42,0.72,1.02,1.32] if short else [0.125,1.0,2.0,3.0,4.0,5.0,6.0,7.0]):
        i = round(offset * rate)
        y = template[i:i+round(duration*rate)].astype(float)
        if len(y) < round(duration*rate) or np.linalg.norm(y)<0.002: continue
        lo = max(0, round(start*rate)+i)
        hi = min(len(mix),round(end*rate)+i+len(y))
        x = mix[lo:hi].astype(float)
        y -= y.mean()
        energy = np.r_[0,np.cumsum(x*x)]
        sums = np.r_[0,np.cumsum(x)]
        norm = np.maximum(energy[len(y):]-energy[:-len(y)]-(sums[len(y):]-sums[:-len(y)])**2/len(y),1e-12)
        fft_size = 1 << (len(x)+len(y)-2).bit_length()
        dot = np.fft.irfft(np.fft.rfft(x,fft_size)*np.fft.rfft(y[::-1],fft_size),fft_size)[len(y)-1:len(x)]
        score = dot / np.sqrt(norm*np.dot(y,y))
        best = int(score.argmax())
        windows.append({"offset_s":offset,"zero_s":(lo+best-i)/rate,"r":round(float(score[best]),5)})
    groups = [[b for b in windows if abs(a["zero_s"]-b["zero_s"])<=0.003 and b["r"]>=0.25] for a in windows]
    group = max(groups, key=lambda g:(len(g),sum(b["r"] for b in g)), default=[])
    return {"windows":windows,"agreement":len(group),"zero_s":float(np.median([b["zero_s"] for b in group])) if len(group)>=2 else None}

root = Path.cwd()
ot = root/"工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OT"
media = ot.parents[3]/"游戏资源库/五源定稿候选/统一取件-r09"
db = sqlite3.connect((media/"catalog.sqlite3").as_uri()+"?mode=ro&immutable=1",uri=True)
meta = read(ot/"教室原版音效对照-r04/timeline.json")["input"]
axis = read(root/meta["dialogue_context_axis"])
scene_path = next((ot/"各场").glob("*01_02a*.json"))
scene = read(scene_path)
clock = {row["original"]["line"]:row["caption"]["common_clock_s"] for row in axis["rows"]}
rate = 8000
movie = root/meta["recording"]
def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
assert sha(movie)==meta["recording_sha256"]
mix = audio(movie)
report = {"scene":scene["scene"],"scene_file_sha256":sha(scene_path),"movie":meta["recording"],"movie_sha256":meta["recording_sha256"],"rate":rate,"events":[]}
for call in scene["calls"]:
    perf = call.get("performance",{})
    if not perf.get("operation","").startswith("bgm."): continue
    row = {"pc":call["pc"],"previous_line":call["previous_line_by_address"],"operation":perf}
    report["events"].append(row)
    if perf["args"].get("request")!="play": continue
    center = clock[row["previous_line"]]
    for use in sorted((u for u in scene["asset_uses"] if u["site"]==call["pc"] and u["role"] in ("bgm_intro","bgm_loop")), key=lambda u:u["role"]):
        part = use["role"]
        rel, digest, original = db.execute("""SELECT m.relative_path,m.byte_sha256,a.raw_sha256 FROM asset_call c JOIN asset_alias a ON c.source=a.source AND c.asset_key=a.asset_key JOIN asset_part p ON p.canonical_id=c.canonical_id AND p.part='main' JOIN media_object m ON m.object_id=p.object_id WHERE c.source='OT' AND c.use_id=?""",(use["use_id"],)).fetchone()
        assert sha(media/rel)==digest==original
        source = audio(media/rel)
        if part=="bgm_loop" and row["bgm_intro"]["match"]["zero_s"] is not None:
            center = row["bgm_intro"]["match"]["zero_s"] + row["bgm_intro"]["duration_s"]
            half_range = 4
        else:
            half_range = 25
        match = measure(source,center-half_range,center+half_range)
        row[part]={"file":use["name"],"use_id":use["use_id"],"sha256":digest,"duration_s":len(source)/rate,"search_s":[center-half_range,center+half_range],"match":match}

# A very short intro can resemble the repeating rhythm of its own B section.
# Keep the wide scan and a separate search constrained by independently measured B.
for row in report["events"]:
    if "bgm_intro" not in row: continue
    intro, loop = row["bgm_intro"], row["bgm_loop"]
    if intro["match"]["zero_s"] is None and loop["match"]["zero_s"] is not None:
        predicted = loop["match"]["zero_s"]-intro["duration_s"]
        key = intro["sha256"]
        reference = audio(media/f"objects/{key[:2]}/{key}.ogg")
        intro["loop_conditioned_search_s"] = [predicted-1,predicted+1]
        intro["loop_conditioned_match"] = measure(reference, predicted-1,predicted+1)
    following = next(item for item in report["events"] if item["pc"]>row["pc"] and item["operation"]["operation"]=="bgm.request")
    if following["operation"]["args"]["request"]=="stop":
        # Subtitle observation bounds are used to nominate loop starts only.
        bound = clock[following["previous_line"]]
    else:
        bound = following["bgm_intro"]["match"]["zero_s"] or clock[following["previous_line"]]
    repeats=[]
    origin=loop["match"]["zero_s"]
    key=loop["sha256"]
    if origin is not None and origin+loop["duration_s"]<bound:
        reference=audio(media/f"objects/{key[:2]}/{key}.ogg")
        cycle=1
        while origin+cycle*loop["duration_s"]<bound:
            estimate=origin+cycle*loop["duration_s"]
            repeats.append({"cycle_after_first":cycle,"predicted_s":estimate,"match":measure(reference,estimate-1.5,estimate+1.5)})
            cycle+=1
    loop["subsequent_cycles_before_next_request_anchor"]=repeats
    row["next_request_pc"] = following["pc"]

import sys
target=Path(__file__).resolve().parent/"教室配乐原录.json"
if "--write" in sys.argv:
    with target.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False)
        f.write("\n")
else:
    assert report==read(target)
print("verified",len(report["events"]),sha(target))
