"""Compare original OTV recording pictures with the opening of each retail movie."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Galgame.md").is_file())
MEDIA = ROOT / "工程/我们没有翅膀PSV/解密/PCSG00299/media"
CAPTURE = ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/otv-firstboot"
sys.path.insert(0, str(ROOT / "工具/pylibs"))
from cricodecs import cpk


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def source_scripts():
    cwd = Path.cwd()
    try:
        os.chdir(MEDIA)
        archive = cpk.load("SCRIPT.cpk")
        scripts = {e.filename:archive.file_bytes(e.toc_index) for e in archive.file_infos()
                   if e.filename in ("adv.txt","S01_01","S01_01A")}
        cg = cpk.load("CG.cpk")
        image = next(e for e in cg.file_infos() if e.id == 546)
        art = dict(id=image.id, filename=image.filename,
                   sha256=hashlib.sha256(cg.file_bytes(image.toc_index)).hexdigest())
    finally:
        os.chdir(cwd)
    def task_rows(name, numbers):
        text = scripts[name].decode("cp932")
        out = {}
        for match in re.finditer(r"(?m)^\s*\[Task(\d+)\]\s*\{([^}]*)\}",text):
            if int(match[1]) in numbers:
                out[match[1]] = {m[1]:m[2].split("//")[0].strip() for m in
                    re.finditer(r"(?m)^\s*:([A-Za-z]\w*)[ \t]+([^\r\n]+)",match[2])}
        return out
    adv = scripts["adv.txt"].decode("cp932")
    entry = re.search(r"\[StartScene0\]\s*\{([^}]+)\}",adv)
    main = re.search(r'(?m)^\s*:SceneName\s+"([^"]+)"',entry[1])[1]
    movies = {int(k):v for k,v in re.findall(r'(?m)^\s*:Movie(\d+)\s+"([^"]+\.usm)"',adv)}
    assert main=="S01_01" and [movies[i] for i in (0,10,1)]==["OP00.usm","Poem.usm","OP01.usm"]
    return dict(start_scene=main, member_sha256={k:hashlib.sha256(v).hexdigest() for k,v in scripts.items()},
                movies={i:movies[i] for i in (0,10,1)}, first_texture=art,
                prologue_tasks=task_rows(main, {100,180,190,200,270,280,290}),
                first_body_tasks=task_rows("S01_01A", {180,190,200,210,220,230}))


SOURCE_FPS = 10


def sample(path, start, duration, fps=2):
    cmd = ["ffmpeg","-nostdin","-v","error","-threads","2","-ss",str(start),"-i",str(path),
           "-t",str(duration),"-map","0:v:0","-an","-vf",f"fps={fps},scale=32:18:flags=area,format=rgb24",
           "-f","rawvideo","pipe:1"]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    if proc.stderr.strip():
        raise RuntimeError(proc.stderr.decode("utf8","replace")[:300])
    return np.frombuffer(proc.stdout,np.uint8).reshape(-1,18*32*3).astype(np.float32)


def matches(frames, refs, start):
    films = list(refs)
    best_times, errors = [], []
    for name in films:
        src = refs[name]
        squared = (frames**2).mean(1)[:,None] + (src**2).mean(1) - 2*(frames@src.T)/src.shape[1]
        idx = squared.argmin(1)
        best_times.append(idx)
        errors.append(np.sqrt(np.maximum(0,squared[np.arange(len(idx)),idx])))
    errors = np.array(errors)
    runs = []
    for k,film in enumerate(films):
        other_error = np.min(np.delete(errors,k,axis=0),axis=0)
        mask = (frames.std(1)>20) & (errors[k]<13) & (other_error-errors[k]>10)
        # A repeated still or isolated similar frame cannot establish movie playback.
        groups = []
        for i in np.flatnonzero(mask):
            p = int(best_times[k][i])
            if not groups or i-groups[-1][-1][0]>12 or p<groups[-1][-1][1]-2*SOURCE_FPS or p-groups[-1][-1][1]>10*SOURCE_FPS:
                groups.append([])
            groups[-1].append((int(i),p))
        for hits in groups:
            if len(hits)<6 or hits[-1][1]-hits[0][1]<4*SOURCE_FPS:
                continue
            first = refs[film][hits[0][1]]
            if not any(np.sqrt(((refs[film][p]-first)**2).mean())>5 for _,p in hits):
                continue
            anchors = []
            for j in sorted({0,len(hits)//2,len(hits)-1}):
                i,p=hits[j]
                anchors.append(dict(clip_s=start+i/2,film_s=p/SOURCE_FPS,rmse=round(float(errors[k,i]),2),
                                    next_movie_rmse=round(float(other_error[i]),2)))
            runs.append(dict(film=film, hits=len(hits),anchors=anchors))
    return sorted(runs,key=lambda g:g["anchors"][0]["clip_s"])


def transcode_control(path):
    # An independent lossy encoding and a different sampling offset exercise the detector.
    data = subprocess.check_output(["ffmpeg","-nostdin","-v","error","-threads","2","-i",str(path),
        "-ss","30.1","-t","10","-map","0:v:0","-an","-vf","fps=5,scale=480:272",
        "-c:v","mjpeg","-q:v","10","-threads","2","-f","matroska","pipe:1"])
    raw = subprocess.run(["ffmpeg","-v","error","-i","pipe:0","-vf",
        "fps=2,scale=32:18:flags=area,format=rgb24","-f","rawvideo","pipe:1"],
        input=data,capture_output=True,check=True).stdout
    return np.frombuffer(raw,np.uint8).reshape(-1,18*32*3).astype(np.float32)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip",type=Path,help="check one recording; default checks the three fixed 4257 recordings")
    parser.add_argument("--start",type=float,default=0)
    parser.add_argument("--seconds",type=float,default=600)
    parser.add_argument("--self-check",action="store_true",help="check independent encodings of three known source films")
    args=parser.parse_args()
    if args.start<0 or args.seconds<=0:
        parser.error("invalid recording time")
    story=source_scripts()
    refs, files = {}, {}
    for film in story["movies"].values():
        path=MEDIA/"data"/film
        refs[film]=sample(path,0,90,SOURCE_FPS)
        files[film]=dict(bytes=path.stat().st_size,sha256=digest(path),sample_fps=SOURCE_FPS,
                         reference_duration_s=90,reference_frames=len(refs[film]))
    if args.self_check:
        cases = {film:matches(transcode_control(MEDIA/"data"/film),refs,0) for film in refs}
        for film, found in cases.items():
            if {m["film"] for m in found} != {film}:
                raise RuntimeError(f"Control for {film} returned {found}")
        print(json.dumps(dict(kind="offline positive controls",source_start_s=30.1,length_s=10,
                              encoding="MJPEG 480x272 5fps",cases=cases),ensure_ascii=False,indent=2))
        return
    clips = [args.clip] if args.clip else [CAPTURE/"recordings"/(name+".mkv") for name in
        ("2026-11-28 16-03-05","2026-11-28 16-09-37","2026-11-28 19-16-35")]
    observations=[]
    for clip in clips:
        frames=sample(clip,args.start,args.seconds)
        observations.append(dict(clip=clip.name,start=args.start,frames=len(frames),matches=matches(frames,refs,args.start)))
    print(json.dumps(dict(story=story,source_movies=files,observations=observations),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
