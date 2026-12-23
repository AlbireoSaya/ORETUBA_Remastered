from __future__ import annotations
import bisect, hashlib, json, math, pathlib, subprocess
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw

ROOT=pathlib.Path(r"X:\ZCode Workspace\Galgame")
OUT=ROOT/"工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OT/首章原录与重制构图-r01"
EXEC=ROOT/"工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/执行稿"
FORMAL=ROOT/"临时/Godot-build16-五源r05-整批候选-r01/windows-ot-capture-r01/formal_data"
CAP=ROOT/"临时/Godot-build16-五源r05-整批候选-r01/opening-auto-av-evidence/release-natural-auto-r01"
ORIG=ROOT/"临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/ot-jp-original/natural-r04-clean-fullframe/recordings/2026-11-28 17-55-10.mkv"
CAND=CAP/"OT首章-单键AUTO实录.mp4"
ORIG_TL=EXEC/"OT首章完整原窗口AUTO-r01/fullframe-auto-timeline.json"
CAND_GLYPHS=CAP/"chapter-viewport-glyphs.json"
VIDEO_FRAMES=CAP/"video-frames.jsonl"
RECEIPT=CAP/"receipt.json"
RUN_RESULT=CAP/"run-result.json"
ANALYSIS=CAP/"analysis-result.json"
VISUAL_PLAN=EXEC/"OT首章原作编译-r01/候选数据/presentation-visual-chapter01-v2.json"
VISUAL_MEDIA=FORMAL/"presentation-visual-chapter01-media-v2.json"
SRC=ROOT/"工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/krkr素材库/ot/pic/ot_ef05a.png"
UPSCALED=ROOT/"工程/我们没有翅膀——格雷塔迦露德与柳木原/素材超分/ef05a__cg-eff8f5e928745fff_1.png"
LIB=ROOT/"工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/游戏资源库/美术/现行/事件CG/2026-11-27-1022/ef05a__cg-eff8f5e928745fff_1.png"
OBJECT=ROOT/"临时/Godot-build16-五源r05-整批候选-r01/windows-ot-capture-r01/formal_data/media/r05/objects/0a/0a3a5bd54376c7edaec7b440323de8c6ce693f8d070bf098a461711322312069.png"
FFMPEG=pathlib.Path(r"D:\ffmpeg-master-latest-win64-lgpl\bin\ffmpeg.exe")
TIMELINE_SHA="f740e6fba3c25ea48d7dadf0d972da1a98c451f55478bc9052bd82ff9b78bf69"
ORIG_VIDEO_SHA="febea7fe81bb5fec46933667a83c649dd05955775481ed2404f36bca2a42ad6a"
CAND_VIDEO_SHA="df6b6abae761b9676521e415fb21800d4a8c654bd95fccb8afe7e228e54c687a"
POINTS=[(203,163),(158,126),(343,129),(240,63),(271,100)] # established 400x300-stage peaks, visual-review-r01
STATIC_POINTS=[(162,130),(347,131),(236,59),(276,106)] # isolated native-image star cores, excluding two haze-overlapped maxima
FPS=30
W,H=400,300
FRAME_BYTES=W*H*3
SMALL_W,SMALL_H=160,120
SMALL_FRAME_BYTES=SMALL_W*SMALL_H

def jread(p): return json.loads(p.read_text(encoding="utf-8"))
def file_sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()

def peak(frame,x,y,r=9):
    q=frame[y-r:y+r+1,x-r:x+r+1,:]
    intensity=q.min(axis=2)
    dy,dx=np.unravel_index(int(intensity.argmax()),intensity.shape)
    return {"xy":[int(x+dx-r),int(y+dy-r)],"peak_rgb_min":int(intensity[dy,dx])}

def decode_selected(path, indices, stage_crop):
    ids=sorted(set(int(x) for x in indices))
    terms="+".join(f"eq(n\\,{i})" for i in ids)
    filt=f"select='{terms}'"
    if stage_crop: filt+=",crop=960:720:160:0"
    filt+=",scale=400:300:flags=lanczos"
    cmd=[str(FFMPEG),"-hide_banner","-loglevel","error","-i",str(path),"-map","0:v:0","-an","-vf",filt,"-vsync","0","-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    frames={}
    assert p.stdout is not None
    for i in ids:
        b=p.stdout.read(FRAME_BYTES)
        if len(b)!=FRAME_BYTES:
            err=p.stderr.read().decode("utf-8","replace")
            p.kill(); raise RuntimeError(f"frame decode short {path.name} n={i}: {len(b)} bytes; {err}")
        frames[i]=np.frombuffer(b,dtype=np.uint8).reshape((H,W,3)).copy()
    p.stdout.close()
    err=p.stderr.read().decode("utf-8","replace") if p.stderr else ""
    rc=p.wait()
    if rc: raise RuntimeError(f"ffmpeg failed {rc}: {err}")
    return frames,cmd

def decode_gray_windows(path, intervals):
    merged=[]
    for a,b in sorted((int(a),int(b)) for a,b in intervals):
        if merged and a<=merged[-1][1]+1: merged[-1][1]=max(merged[-1][1],b)
        else: merged.append([a,b])
    ids=[n for a,b in merged for n in range(a,b+1)]
    terms="+".join(f"between(n\\,{a}\\,{b})" for a,b in merged)
    filt=f"select='{terms}',crop=960:720:160:0,scale={SMALL_W}:{SMALL_H}:flags=lanczos,format=gray"
    cmd=[str(FFMPEG),"-hide_banner","-loglevel","error","-i",str(path),"-map","0:v:0","-an","-vf",filt,"-vsync","0","-pix_fmt","gray","-f","rawvideo","pipe:1"]
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    frames={}; assert p.stdout is not None
    for n in ids:
        b=p.stdout.read(SMALL_FRAME_BYTES)
        if len(b)!=SMALL_FRAME_BYTES:
            err=p.stderr.read().decode("utf-8","replace")
            p.kill(); raise RuntimeError(f"window decode short {path.name} n={n}: {len(b)} bytes; {err}")
        frames[n]=np.frombuffer(b,dtype=np.uint8).reshape((SMALL_H,SMALL_W)).copy()
    p.stdout.close()
    err=p.stderr.read().decode("utf-8","replace") if p.stderr else ""
    rc=p.wait()
    if rc: raise RuntimeError(f"ffmpeg window decode failed {rc}: {err}")
    return frames,cmd,merged

def nearest_candidate_frame(rows, game_s):
    ticks=[int(r["tick_us"]) for r in rows]
    target=round(float(game_s)*1_000_000)
    j=bisect.bisect_left(ticks,target)
    cand=[max(0,min(len(rows)-1,j-1)),max(0,min(len(rows)-1,j))]
    k=min(cand,key=lambda i:abs(ticks[i]-target))
    return rows[k],abs(ticks[k]-target)/1000

def image_info(p):
    with Image.open(p) as im:
        rgba=im.convert("RGBA")
        return {"path":str(p.relative_to(ROOT)),"format":im.format,"mode":im.mode,"size":[im.width,im.height],
                "file_sha256":file_sha(p),"rgba_sha256":hashlib.sha256(rgba.tobytes()).hexdigest()}

def upscale_comparison():
    with Image.open(SRC) as a0, Image.open(OBJECT) as b0:
        a=a0.convert("RGB")
        b=b0.convert("RGB")
        bsmall=b.resize(a.size,Image.Resampling.LANCZOS)
        aa=np.asarray(a,dtype=np.float32); bb=np.asarray(bsmall,dtype=np.float32)
        d=np.abs(aa-bb); mse=float(np.mean((aa-bb)**2)); rmse=math.sqrt(mse)
        # Established bright-star loci in the prior 400x300 visual review.
        a400=np.asarray(a.resize((W,H),Image.Resampling.LANCZOS),dtype=np.uint8)
        b400=np.asarray(bsmall.resize((W,H),Image.Resampling.LANCZOS),dtype=np.uint8)
        loci=[]
        for x,y in POINTS:
            pa=peak(a400,x,y); pb=peak(b400,x,y)
            loci.append({"reference_patch_center":[x,y],"source_peak":pa,"adopted_downsample_peak":pb,
                         "delta_xy":[pb["xy"][0]-pa["xy"][0],pb["xy"][1]-pa["xy"][1]]})
        return {"native_source":image_info(SRC),"upscaler_output":image_info(UPSCALED),
                "current_asset_library_file":image_info(LIB),"actual_r05_object":image_info(OBJECT),
                "adopted_vs_source_downsampled_to_800x600":{"resampler":"Pillow Lanczos","mae_rgb":float(d.mean()),
                  "rmse_rgb":rmse,"psnr_db":float(20*math.log10(255/rmse)),
                  "mean_abs_rgb_by_channel":d.mean(axis=(0,1)).round(4).tolist(),
                  "exact_rgb_pixel_ratio":float((aa==bb).all(axis=2).mean()),"max_abs_channel_delta":float(d.max()),
                  "five_star_loci_400x300":loci}}

def main():
    original=jread(ORIG_TL)
    glyphs=jread(CAND_GLYPHS)
    video_rows=[json.loads(s) for s in VIDEO_FRAMES.read_text(encoding="utf-8").splitlines() if s.strip()]
    run=jread(RUN_RESULT); analysis=jread(ANALYSIS); receipt=jread(RECEIPT)
    if analysis["result_hashes"]["OT首章-单键AUTO实录.mp4"] != CAND_VIDEO_SHA: raise RuntimeError("remake MP4 hash differs from fixed evidence")
    plan=jread(VISUAL_PLAN); visual_scene=next(x for x in plan["scenes"] if x.get("source")=="OT" and x.get("scene")=="s01_01a.sob")
    source_actions=[a for block in visual_scene["before"] for a in block["actions"]]
    binding=jread(VISUAL_MEDIA)["assets"]["OT:PIC.LPK/ef05a.elg"]
    binding_geometry=binding["geometry"]
    o_lines=original["lines"]
    if len(o_lines)!=52 or len(glyphs)!=52: raise RuntimeError(f"coverage count {len(o_lines)} / {len(glyphs)}")
    if [x["line"] for x in o_lines]!=[x["id"] for x in glyphs]: raise RuntimeError("line IDs differ")
    paired=[]
    first_tick_us=int(run["video"]["first_tick_us"])
    def candidate_frame_at(game_s): return round((float(game_s)*1_000_000-first_tick_us)*FPS/1_000_000)
    shot_sample=next(x for x in receipt["stage_samples"] if x.get("scene")=="s01_01a.sob" and x.get("pc")==772)
    shot_end_s=float(shot_sample["ms"])/1000+2.0
    for a,b in zip(o_lines,glyphs):
        sample_s=b["pixel_stable_s"] if b["pixel_stable_s"] is not None else b["label_full_sample_s"]
        sample_basis="pixel_stable_s" if b["pixel_stable_s"] is not None else "label_full_sample_s_fallback_no_pixel_template"
        start_s=float(sample_s)+0.15
        if a["line"]=="line-13": start_s=max(start_s,shot_end_s+0.15)
        end_s=min(float(b["accepted_sample_s"])-0.20,start_s+2.8)
        if end_s<start_s: end_s=start_s
        start_n=max(0,candidate_frame_at(start_s)); end_n=max(start_n,candidate_frame_at(end_s))
        o_n=round(float(a["first_settled_text_pattern_s"])*FPS)
        paired.append({"line":a["line"],"orig_frame":o_n,"orig_stable_s":a["first_settled_text_pattern_s"],
                       "candidate_frame":None,"candidate_sample_game_s":sample_s,"candidate_sample_basis":sample_basis,
                       "candidate_window_game_s":[round(start_s,6),round(end_s,6)],"candidate_window_frames":[start_n,end_n],
                       "orig_source_pc":a["source_call_pc"]})
    orig_frames,orig_cmd=decode_selected(ORIG,[p["orig_frame"] for p in paired],False)
    window_frames,window_cmd,merged_windows=decode_gray_windows(CAND,[p["candidate_window_frames"] for p in paired])
    for p in paired:
        orig_small=np.asarray(Image.fromarray(orig_frames[p["orig_frame"]]).resize((SMALL_W,SMALL_H),Image.Resampling.LANCZOS).convert("L"),dtype=np.float32)
        ref=orig_small[10:80,12:148]
        ref0=ref-ref.mean(); ref_norm=float(np.sqrt((ref0*ref0).sum()))
        best=(-2.0,None,None)
        for n in range(p["candidate_window_frames"][0],p["candidate_window_frames"][1]+1):
            cand=window_frames[n][10:80,12:148].astype(np.float32)
            c0=cand-cand.mean(); c_norm=float(np.sqrt((c0*c0).sum()))
            ncc=float((ref0*c0).sum()/(ref_norm*c_norm)) if ref_norm and c_norm else -1.0
            if ncc>best[0]: best=(ncc,n,float(np.abs(ref-cand).mean()))
        if best[1] is None: raise RuntimeError(f"no candidate frame in stable window: {p['line']}")
        p["candidate_frame_map_error_ms"]=None
        p["candidate_frame"]=int(best[1]); p["candidate_video_tick_us"]=int(first_tick_us+round(best[1]*1_000_000/FPS))
        p["phase_match"]={"score":"normalized grayscale cross-correlation on stage ROI x=12..147,y=10..79 after 160x120 normalization",
            "ncc":round(best[0],6),"roi_mae_gray":round(best[2],3),"search_frames":p["candidate_window_frames"][1]-p["candidate_window_frames"][0]+1}
    cand_frames,cand_cmd=decode_selected(CAND,[p["candidate_frame"] for p in paired],True)
    rows=[]
    for p in paired:
        a=orig_frames[p["orig_frame"]]; b=cand_frames[p["candidate_frame"]]
        landmarks=[]
        for x,y in POINTS:
            oa=peak(a,x,y); cb=peak(b,x,y)
            dx=cb["xy"][0]-oa["xy"][0]; dy=cb["xy"][1]-oa["xy"][1]
            landmarks.append({"patch_center":[x,y],"original":oa,"remake":cb,"delta_xy":[dx,dy]})
        static_landmarks=[]
        for x,y in STATIC_POINTS:
            oa=peak(a,x,y,r=4); cb=peak(b,x,y,r=4)
            dx=cb["xy"][0]-oa["xy"][0]; dy=cb["xy"][1]-oa["xy"][1]
            static_landmarks.append({"native_star_core_xy":[x,y],"window_radius_px":4,"original":oa,"remake":cb,"delta_xy":[dx,dy]})
        dx=[q["delta_xy"][0] for q in landmarks]; dy=[q["delta_xy"][1] for q in landmarks]
        roi_a=a[25:200,30:370].astype(np.int16); roi_b=b[25:200,30:370].astype(np.int16)
        sdx_line=[q["delta_xy"][0] for q in static_landmarks]; sdy_line=[q["delta_xy"][1] for q in static_landmarks]
        rows.append({**p,"landmarks":landmarks,"static_landmarks":static_landmarks,
                     "haze_sensitive_peak_max_abs_dx":max(abs(x) for x in dx),
                     "haze_sensitive_peak_max_abs_dy":max(abs(y) for y in dy),
                     "static_star_max_abs_dx":max(abs(x) for x in sdx_line),"static_star_max_abs_dy":max(abs(y) for y in sdy_line),
                     "static_star_median_abs_dx":float(np.median(np.abs(sdx_line))),
                     "static_star_median_abs_dy":float(np.median(np.abs(sdy_line))),
                     "upper_stage_patch_rgb_mae":round(float(np.abs(roi_a-roi_b).mean()),3)})
    all_dxy=[q["delta_xy"] for row in rows for q in row["landmarks"]]
    dx=[q[0] for q in all_dxy]; dy=[q[1] for q in all_dxy]
    peaks=[q["original"]["peak_rgb_min"] for row in rows for q in row["landmarks"]]
    cpeaks=[q["remake"]["peak_rgb_min"] for row in rows for q in row["landmarks"]]
    static_dxy=[q["delta_xy"] for row in rows for q in row["static_landmarks"]]
    sdx=[q[0] for q in static_dxy]; sdy=[q[1] for q in static_dxy]
    # Contact sheet: four fixed stable sentence samples; no video copies.
    chosen=["line-13","line-35","line-85","line-115"]
    sheet=Image.new("RGB",(800,len(chosen)*324),(4,7,18)); draw=ImageDraw.Draw(sheet)
    selected={}
    for i,line in enumerate(chosen):
        row=next(x for x in rows if x["line"]==line)
        a=orig_frames[row["orig_frame"]]; b=cand_frames[row["candidate_frame"]]
        sheet.paste(Image.fromarray(a),(0,i*324+24)); sheet.paste(Image.fromarray(b),(400,i*324+24))
        draw.text((4,i*324+4),f"{line} original t={row['orig_stable_s']:.3f}s",fill="white")
        draw.text((404,i*324+4),f"{line} remake tick={row['candidate_video_tick_us']/1e6:.3f}s",fill="white")
        selected[line]={"original_frame":row["orig_frame"],"candidate_frame":row["candidate_frame"],"phase_ncc":row["phase_match"]["ncc"]}
    sheet_path=OUT/"stable-sentence-samples.png"; sheet.save(sheet_path,optimize=True)
    # Source-controlled one-shot image and scene-end state from the actual receipt.
    scene=[x for x in receipt["stage_samples"] if x.get("scene")=="s01_01a.sob"]
    ef_samples=[x for x in scene if (x.get("background") or {}).get("main","").endswith("0a3a5bd54376c7edaec7b440323de8c6ce693f8d070bf098a461711322312069.png")]
    entry_sample=next(x for x in scene if x.get("pc")==772 and (x.get("background") or {}).get("main")==binding["files"]["main"])
    compiled_actions=[{"id":a["id"],"source_pc":a["origin"]["site"]["offset"],"op":a["args"].get("op"),
        "asset_key":a["args"].get("asset_key"),"duration_ms":a["args"].get("duration_ms"),"clear":a["args"].get("clear"),
        "color":a["args"].get("color")} for a in source_actions]
    result={
      "schema":"ot-s01-01a-composition-review-r01",
      "fixed_evidence":{
       "original_video":{"path":str(ORIG.relative_to(ROOT)),"sha256":ORIG_VIDEO_SHA,"dimensions":[800,600],"fps":30},
       "original_timeline":{"path":str(ORIG_TL.relative_to(ROOT)),"sha256":TIMELINE_SHA,"lines":len(o_lines)},
       "remake_video":{"path":str(CAND.relative_to(ROOT)),"sha256":analysis["result_hashes"]["OT首章-单键AUTO实录.mp4"],
          "expected_sha256":CAND_VIDEO_SHA,"dimensions":[1280,720],"fps":run["video"]["fps"],"duration_s":run["video"]["final_tick_us"]/1e6-run["video"]["first_tick_us"]/1e6,
          "encoded_frames":analysis["package"] and run["video"]["encoded"]},
       "remake_movie_game_clock":{"first_tick_us":run["video"]["first_tick_us"],"final_tick_us":run["video"]["final_tick_us"],
          "received":run["video"]["received"],"encoded":run["video"]["encoded"],"filled_from_prior":run["video"]["filled_from_prior"]},
       "remake_release":{"exe_sha256":analysis["package"]["Wingless.exe"]["sha256"],"pck_sha256":analysis["package"]["Wingless.pck"]["sha256"]}},
      "coverage":{"original_sentence_anchors":len(o_lines),"remake_sentence_anchors":len(glyphs),
          "paired_stable_frames":len(rows),"same_order":True,"candidate_frames_phase_searched_within_each_line_hold":True,
          "line_stable_windows":len(rows),"candidate_movie_frame_count_searched":sum(x["phase_match"]["search_frames"] for x in rows)},
      "composition":{"compiler_scene_source":str(VISUAL_PLAN.relative_to(ROOT)),"compiler_scene_sha256":visual_scene["scene_sha256"],
          "entry_action":{"source_pc":source_actions[0]["origin"]["site"]["offset"],"anchor":"line-13","asset_key":source_actions[0]["args"].get("asset_key"),
              "source_gate":source_actions[0]["args"].get("source_gate"),"duration_ms":source_actions[0]["args"].get("duration_ms")},
          "selected_visual_actions":compiled_actions,
          "separate_character_asset_actions_after_entry":sum(1 for a in source_actions[1:] if a["args"].get("asset_key")),
          "effect":"one blue starfield background for all 52 dialogue anchors; no separate character portrait/figure layer in this source segment",
          "actual_r05_receipt_stage_samples_with_same_asset":len(ef_samples),
          "actual_r05_receipt_asset_path":entry_sample["background"]["main"],
          "asset_binding":{"asset_key":binding["asset_key"],"native_size":binding_geometry["native_size"],
              "native_origin":binding_geometry["native_origin"],"raster_size":binding_geometry["raster_size"],
              "texture_scale":binding_geometry["texture_scale"],"native_bindings":binding_geometry["native_bindings"]},
          "actual_stage_rect_from_receipt":entry_sample["rect"],
          "raster_to_view_scale":[entry_sample["rect"][2]/binding_geometry["raster_size"][0],entry_sample["rect"][3]/binding_geometry["raster_size"][1]],
          "native_to_view_effective_scale":[entry_sample["rect"][2]/binding_geometry["native_size"][0],entry_sample["rect"][3]/binding_geometry["native_size"][1]],
          "original_aspect_preserved":entry_sample["rect"][2]/entry_sample["rect"][3]==binding_geometry["native_size"][0]/binding_geometry["native_size"][1]},
      "asset_provenance_and_pixels":upscale_comparison(),
      "feature_check":{"normalized_stage_size":[400,300],"landmark_reference_centers":POINTS,
          "prior_method":"legacy five bright-pixel peaks in 19x19 windows retained as diagnostics; two overlap variable nebula glow",
          "static_star_geometry_method":"four source-derived isolated star cores; brightest pixel within 9x9 around each core, after matching same-line background phase",
          "static_landmark_check":{"reference_xy":STATIC_POINTS,"sample_count":len(static_dxy),
             "max_abs_dx":max(abs(x) for x in sdx),"max_abs_dy":max(abs(y) for y in sdy),
             "median_abs_dx":float(np.median(np.abs(sdx))),"median_abs_dy":float(np.median(np.abs(sdy))),
             "mean_signed_dx":float(np.mean(sdx)),"mean_signed_dy":float(np.mean(sdy))},
          "haze_sensitive_bright_peak_diagnostics_260":{"max_abs_dx":max(abs(x) for x in dx),"max_abs_dy":max(abs(y) for y in dy),
             "median_abs_dx":float(np.median(np.abs(dx))),"median_abs_dy":float(np.median(np.abs(dy))),
             "mean_signed_dx":float(np.mean(dx)),"mean_signed_dy":float(np.mean(dy)),
             "original_peak_min_rgb_range":[min(peaks),max(peaks)],"remake_peak_min_rgb_range":[min(cpeaks),max(cpeaks)]},
          "per_line":rows},
      "visual_samples":{"contact_sheet":str(sheet_path.relative_to(OUT)),"lines":selected,
          "note":"contact sheet contains normalized stage only, original left and remake right"},
      "decoder":{"ffmpeg":str(FFMPEG),"original_frame_decode_args":orig_cmd,"candidate_window_decode_args":window_cmd,
          "candidate_final_frame_decode_args":cand_cmd,"merged_candidate_frame_windows":merged_windows,
          "method":"search only each line hold interval for the closest stable haze phase; decode selected frames to memory; no video copies or changed source files"},
      "scope":{"candidate_video_hash_reused_from_analysis_receipt":True,"user_install_or_save_data_modified":False,
          "other_writer_files_modified":False}
    }
    out=OUT/"composition-metrics.json"
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"coverage":result["coverage"],"geometry":result["composition"],
        "feature":result["feature_check"]["static_landmark_check"],
        "phase_sensitive_peaks":result["feature_check"]["haze_sensitive_bright_peak_diagnostics_260"],
        "asset":result["asset_provenance_and_pixels"],"metrics":str(out.relative_to(OUT)),
        "contact_sheet":str(sheet_path.relative_to(OUT))},ensure_ascii=False,indent=2))
if __name__=="__main__": main()
