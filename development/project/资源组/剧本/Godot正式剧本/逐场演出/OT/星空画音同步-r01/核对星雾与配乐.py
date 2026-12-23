from pathlib import Path
import hashlib
import json
import runpy
import statistics
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
OT = HERE.parent
d = OT.parent
def read(path):
 return json.loads(path.read_text(encoding="utf-8-sig"))
g=runpy.run_path(str(d/'OT/首章原录与重制构图-r01/analyze_ot_s01_01a_composition.py'))
ff=str(g['FFMPEG'])
def frames(p,start,count,stage):
 vf=('crop=960:720:160:0,' if stage else '')+'scale=160:120:flags=area,format=gray'
 buf=subprocess.check_output([ff,'-v','error','-ss',str(start),'-threads','2','-i',str(p),'-an','-vf',vf,'-frames:v',str(count),'-pix_fmt','gray','-f','rawvideo','pipe:1'])
 return np.frombuffer(buf,np.uint8).reshape(count,120,160)
def compare(a,b,sl):
 # 9 seconds = three entire periods, central 6 seconds permit signed lags up to 45 frames
 a=a[:,sl[0],sl[1]].astype(np.float32);b=b[:,sl[0],sl[1]].astype(np.float32)
 a-=a.mean(axis=0);b-=b.mean(axis=0)
 base=a[45:225]; norm=float(np.sum(base*base))
 scores=[]
 for k in range(-45,46):
  test=b[45+k:225+k];scores.append(float(np.sum(base*test)/np.sqrt(norm*float(np.sum(test*test)))))
 best=int(np.argmax(scores))-45
 return {'best_shift_frames':best,'best_correlation':round(max(scores),5),'at_zero':round(scores[45],5),'at_half_cycle':round(scores[0],5),'rms_original':round(float(np.sqrt((base*base).mean())),4),'rms_remake':round(float(np.sqrt((b*b).mean())),4)}
def stage_frame(p,n,remake):
 sec=max(0,n//30-1);offset=n-sec*30
 vf=f"select='not(n-{offset})',"+('crop=960:720:160:0,' if remake else '')+'scale=400:300:flags=lanczos'
 b=subprocess.check_output([ff,'-v','error','-ss',str(sec),'-threads','2','-i',str(p),'-an','-vf',vf,'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
 return np.frombuffer(b,np.uint8).reshape(300,400,3)
def peaks(a):
 return [g['peak'](a,x,y,r=4) for x,y in g['STATIC_POINTS']]
def ncc(a,b):
 a=a.astype(np.float32);b=b.astype(np.float32);a-=a.mean();b-=b.mean()
 return round(float(np.sum(a*b)/np.sqrt(np.sum(a*a)*np.sum(b*b))),6)
def diagnostic(rows, media_delta_frames, lag_frames):
 result=[]
 for z in rows:
  if not any(abs(s['delta_xy'][0])>1 or abs(s['delta_xy'][1])>2 for s in z['similar_phase_star_checks']):continue
  a=stage_frame(g['ORIG'],z['original_frame'],False);ac=peaks(a)
  assert ac==[v['original'] for v in z['similar_phase_star_checks']],z['line']
  pred=z['original_frame']-media_delta_frames+lag_frames
  center=round((z['remake_frame']-pred)/90)
  c_lo=int(np.ceil(z['remake_stable_s']*30-0.00001));c_hi=int(np.ceil(z['remake_auto_accept_s']*30))-1
  alternatives=[pred+90*(center+i) for i in range(-2,4)]
  n=min(alternatives,key=lambda f:(max(0,c_lo-f,f-c_hi),abs(z['remake_frame']-f)))
  b=stage_frame(g['CAND'],n,True);bc=peaks(b)
  lo,hi=z['remake_phase_search_inclusive_frames'];dxy=[[other['xy'][i]-orig['xy'][i] for i in (0,1)] for orig,other in zip(ac,bc,strict=True)]
  result.append({'line':z['line'],'original_frame':z['original_frame'],'predicted_remake_frame':n,'predicted_inside_analysis_window':lo<=n<=hi,'predicted_inside_stable_caption':z['remake_stable_s']<=n/30<z['remake_auto_accept_s'],'min_distance_from_search_to_predicted_phase_frames':min(abs((f-pred+45)%90-45) for f in range(lo,hi+1)),'max_abs_star_delta_xy':[max(abs(p[i]) for p in dxy) for i in (0,1)],'star_deltas':dxy,'upper_left_rgb_ncc':ncc(a[63:187,42:180],b[63:187,42:180]),'upper_right_rgb_ncc':ncc(a[63:187,220:358],b[63:187,220:358])})
 return result

def main():
 original_timeline = g["ORIG_TL"]
 remake_music = g["CAP"] / "bgm53-waveforms.json"
 pair_path = OT / "首章原录与重制构图-r02/原位双边时标.json"
 period_path = OT / "首章原录与重制构图-r02/星雾重复周期.json"
 old_periods = read(period_path)["windows"]
 assert all(x["lag_peaks_frames"][:2] == [90,180] for x in old_periods)
 a = read(original_timeline)["music"]
 b = read(remake_music)
 original_cues = [a["BGM53A_start_s"], *a["BGM53B_loop_starts"]]
 remake_cues = [b["intro"]["onset_s"], *[x["onset_s"] for x in b["loops"]]]
 anchors = [{"cue":tag,"original_s":oa,"remake_s":ob,"difference_s":round(oa-ob,6)} for tag,oa,ob in zip(["intro","loop1","loop2","loop3","loop4"], original_cues,remake_cues,strict=True)]
 delta_s = round(anchors[0]["difference_s"])
 assert max(abs(p["difference_s"]-delta_s) for p in anchors)<1/30
 windows=[]
 for start in [308,340,405,525,630,740,770]:
  a = frames(g["ORIG"],start+delta_s,270,False)
  b = frames(g["CAND"],start,270,True)
  windows.append({"original_start_s":start+delta_s, "remake_start_s":start,
                  "left":compare(a,b,(slice(25,75),slice(17,72))),
                  "right":compare(a,b,(slice(25,75),slice(88,143)))})
 shift=statistics.median([w[key]["best_shift_frames"] for w in windows for key in ("left","right")])
 assert shift==int(shift)
 result={"fps":30,"relative_to":"published video PTS; positive shift samples a later remake frame",
         "audio_anchors":anchors,"integer_second_grid_offset":delta_s,
         "routine":"9 s windows; subtract each pixel's mean; compare central 180 frames to shifts -45..45 by normalized dot product. Two independent spatial regions after resampling to 160x120. Fold the median signed lag by the measured 90-frame period near each remake caption. Prefer a prediction inside the full stable caption window, otherwise the nearest prediction. Frame selection uses no image correlation from those ten pairs.",
         "region_xywh":{"left":[17,25,55,50],"right":[88,25,55,50]},
         "windows":windows,"median_phase_shift_frames":shift,
         "ten_previous_outliers":diagnostic(read(pair_path)["rows"],delta_s*30,int(shift)),
         "input_sha256":{p.relative_to(g["ROOT"]).as_posix():g["file_sha"](p) for p in [original_timeline,remake_music,pair_path,period_path]},
         "video_sha256":{"original":g["ORIG_VIDEO_SHA"],"remake":g["CAND_VIDEO_SHA"]}}
 data=json.dumps(result,ensure_ascii=False,indent=2)+"\n"
 dest=HERE/"星雾与配乐对齐.json"
 if "--write" in sys.argv:
  with dest.open("x",encoding="utf-8",newline="\n") as out:out.write(data)
 else:
  assert read(dest)==result
 print("paired_windows",len(windows),"caption_examples",len(result["ten_previous_outliers"]),"shift_frames",shift)

if __name__ == "__main__":
 main()
