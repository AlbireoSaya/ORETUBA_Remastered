"""Use retained 240-frame samples only. No raw clip is stored."""
from cut import *
from host import seat
from collections import defaultdict
from statistics import median
import psutil
from concurrent.futures import ThreadPoolExecutor
CAPS=(0,256*1024,1024*1024,4096*1024)

def run(tag):
    assert re.fullmatch('[a-z0-9_-]+',tag)
    results=[]
    inputs=[QA/'codec/c01'/(name+'-veryfast-0.mkv') for name in ('stage','poem')]
    checks={}
    def test(path,start,end,capacity):
        before=time.perf_counter()
        whole,clip=rgb_range(path,85,240,start,end,capacity)
        elapsed=time.perf_counter()-before
        key=path.stem.split('-')[0]
        assert whole==checks[key] and clip==checks[f'{key}_{start}_{end}']
        return dict(example=key,capacity=capacity,start=start,end=end,seconds=elapsed)
    with seat():
        for path in inputs:
            v=inspect(path)['streams'][0]
            assert (int(v['nb_read_packets']),v['width'],v['height'])==(240,1440,1080)
            key=path.stem.split('-')[0]
            checks[key]=raw_video_hash(path,100)
            for start,end in ((0,211),(11,200)):
                checks[f'{key}_{start}_{end}']=raw_video_hash(path,100,video_trim(start,end))
        me=psutil.Process()
        before=me.num_handles()
        for r in range(2):
            for path in inputs:
                start,end=((0,211),(11,200))[r]
                for capacity in CAPS if r==0 else reversed(CAPS):
                    result=test(path,start,end,capacity)
                    print(result['example'],capacity,round(result['seconds'],3),flush=True)
                    results.append(result)
        # The end cuts are different and both decoder pipes are live at once.
        pairs={}
        for cap in (0,1024*1024,4096*1024):
            start=time.perf_counter()
            with ThreadPoolExecutor(2) as pool:
                futures=[pool.submit(test,p,a,b,cap) for p,(a,b)in zip(inputs,[(0,211),(11,200)])]
                for f in futures:f.result()
            pairs[cap]=time.perf_counter()-start
        for n in (239,241):
            try:rgb_range(inputs[0],50,n,0,n,1024*1024)
            except (ValueError,EOFError):pass
            else:raise AssertionError('Incorrect frame count accepted')
        delta=me.num_handles()-before
        assert delta<5,delta
    summary={cap:median(r['seconds'] for r in results if r['capacity']==cap)for cap in CAPS}
    save_json(QA/'codec'/(tag+'.json'),{'proof':checks,'samples':results,'median':summary,'pairs':pairs,'handle_change':delta})
    print('Compared',summary,'pairs',pairs,'handles',delta)
if __name__=='__main__':run(sys.argv[1])
