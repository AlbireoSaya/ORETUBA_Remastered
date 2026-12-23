"""Audit the movie masters and actor/credit correspondence without exporting frames or audio."""
from pathlib import Path
import json, hashlib, subprocess, numpy as np
WORK=Path(__file__).resolve().parent
P=WORK.parents[3]
ROOT=P.parents[1]
T=ROOT/'临时/翼重制攻坚-20261212/finale'
DATA=ROOT/'成品/我们没有翅膀_Godot试玩/formal_data'
def digest(path, algo='sha256'):
    with path.open('rb') as h:return hashlib.file_digest(h,algo).hexdigest()
def probe(path):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,duration,nb_frames,start_time','-of','json',str(path)]))['streams']
def samples(path):
    data=subprocess.check_output(['ffmpeg','-v','error','-threads','1','-i',str(path),'-map','0:a:0','-ac','1','-ar','8000','-f','f32le','-'])
    return np.frombuffer(data,dtype=np.float32).astype('float64')
def compare(a,b):
    n=1<<(a.size+b.size).bit_length()
    r=np.fft.irfft(np.fft.rfft(b,n)*np.fft.rfft(a,n).conj(),n)
    lag=int(r.argmax())
    if lag>n//2:lag-=n
    a,b=a[max(0,-lag):],b[max(0,lag):]
    end=min(a.size,b.size)
    return dict(lag_seconds=lag/8000,overlap_seconds=end/8000,correlation=float(np.corrcoef(a[:end],b[:end])[0,1]),windows=[float(np.corrcoef(a[k:k+120000],b[k:k+120000])[0,1]) for k in range(0,end-120000,120000)])
def small_frame(path,t):
    return np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-threads','2','-ss',str(t),'-i',str(path),'-frames:v','1','-vf','scale=96:54,format=gray','-f','rawvideo','-']),np.uint8)
def main():
    origin=P/'资源组/片尾/_src/psv_ed/ed_hiyoko.mpg'
    preview=origin.with_suffix('.mp4')
    master=P/'编程组/视频超分_1080p60_H264_交付/03_ED与PSV_960x544/ed_hiyoko.mp4'
    assert digest(origin,'md5')=='b6c5616fe63cf408ae9521896dae3843'
    report={'hiyoko':{str(f.relative_to(P)):{'bytes':f.stat().st_size,'sha256':digest(f),'streams':probe(f)} for f in (origin,preview,master)}}
    a=samples(origin)
    for fn,key in [(master,'master'),(preview,'preview')]:
        r=report[key]=compare(a,samples(fn))
        assert r['overlap_seconds']>224.5 and r['correlation']>.9,r
    report['image_correlations']={str(t):float(np.corrcoef(small_frame(preview,t),small_frame(master,t))[0,1]) for t in [11.23,48.21,112.4,185.0,213.57]}
    # The cut near 48.21 s is interpolated across the 30/60 Hz boundary.
    # Check both sides separately and retain that value as a diagnostic.
    report['adjacent_frames']={str(t):float(np.corrcoef(small_frame(preview,t),small_frame(master,t))[0,1]) for t in [47.7,48.8]}
    assert min(v for k,v in report['image_correlations'].items() if k!='48.21')>.95
    assert min(report['adjacent_frames'].values())>.95
    final=Path('X:/超分视频/最终版')
    movies=json.loads((DATA/'oped-resources.json').read_text('utf8'))['movies']
    for movie in movies:
        if 'ED_' not in movie['asset_key']: continue
        name=Path(movie['asset_key']).stem
        path=next(final.glob(name+'_*.mp4'))
        report[name]=digest(DATA/movie['file_relative_path'])
        assert report[name]==movie['sha256']==digest(path)
    assert len([a for a in report if a.startswith('ED_')])==6
    (T/'media-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(report['image_correlations'],report['master'])
if __name__=='__main__':main()

