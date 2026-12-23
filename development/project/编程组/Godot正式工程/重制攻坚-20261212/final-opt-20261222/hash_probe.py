"""Benchmark real post-processing I/O using an existing, verified local test take."""
from cut import rgb_range,raw_video_hash,video_trim
from host import seat
from paths import *
import time
from take_evidence import load

def check(folder):
    assert folder.resolve(True)==folder and folder.is_relative_to(LAB/'并发录制')
    src=folder/'master.mkv'
    meta=load(folder/'master.json')
    assert digest(src)==meta['sha256']
    n=meta['frames']
    assert n>50
    times=[]
    def timed(f,*args):
        t=time.perf_counter()
        value=f(*args)
        times.append(round(time.perf_counter()-t,3))
        return value
    with seat():
        full,span=timed(rgb_range,src,180,n,0,n-13)
        assert meta['rgb24_sha256']==full
        assert span==timed(raw_video_hash,src,180,video_trim(0,n-13))
        whole,selected=timed(rgb_range,src,180,n,9,n-20)
        assert whole==full and selected==timed(raw_video_hash,src,180,video_trim(9,n-20))
    print(dict(frames=n,seconds=times,hash=whole))
if __name__=='__main__':check(LAB/'并发录制'/sys.argv[1]/sys.argv[2])
