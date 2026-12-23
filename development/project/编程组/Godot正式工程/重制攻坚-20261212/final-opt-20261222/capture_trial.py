"""Choose the bounded encoder using the same frames from two real test takes."""
from cut import *
ORIGINALS=[
 ('poem',LAB/'并发录制/opening03/001/frames.mkv',24,240),
 ('stage',LAB/'并发录制/multitest03/001/master.mkv',3,240)]
def samples():
    index=QA/'codec/reference.json'
    if not index.exists():return ORIGINALS
    result=[]
    for name,row in json.loads(index.read_bytes()).items():
        p=QA/'codec/c01'/(name+'-veryfast-0.mkv')
        assert p.resolve(True)==p and digest(p)==row['sha256_clip']
        result.append((name,p,0,row['frames']))
    return result
def trial(name,selected=False):
    lower_priority()
    out=QA/'codec'/name
    out.mkdir(parents=True,exist_ok=False)
    final={}
    for key,src,offset,n in samples():
        inputs=['-ss',str(offset),'-threads','2','-i',src]
        raw=src.stat().st_size
        for preset,level in ([('veryfast',10)] if selected else [('veryfast',0),('veryfast',9),('veryfast',13),('superfast',11)]):
            file=out/f'{key}-{preset}-{level}.mkv'
            t=time.perf_counter()
            tool(*inputs,'-an','-frames:v',n,'-c:v','libx264rgb','-crf',str(level),'-preset',preset,'-pix_fmt','rgb24',
                 '-g','240','-bf','0','-threads','2','-fps_mode','passthrough',file)
            elapsed=time.perf_counter()-t
            info=inspect(file)
            assert int(info['streams'][0]['nb_read_packets'])==n
            report={'seconds':round(elapsed,3),'fps':round(n/elapsed,2),'mbps':round(file.stat().st_size*8*60/n/1e6,4)}
            for metric in ('psnr','ssim'):
                a=[FF,'-hide_banner','-nostdin','-filter_complex_threads','1',*inputs,'-threads','1','-i',file,
                   '-filter_complex',f'[0:v]setpts=PTS-STARTPTS,format=gbrp[a];[1:v]setpts=PTS-STARTPTS[b];[a][b]{metric}=shortest=1',
                   '-an','-frames:v',str(n),'-f','null','-']
                process=sp.run(list(map(str,a)),stdout=sp.PIPE,stderr=sp.PIPE,creationflags=NO_CONSOLE,timeout=120)
                if process.returncode:raise ValueError(process.stderr[-260:])
                tag='average:' if metric=='psnr' else 'All:'
                report[metric]=process.stderr.decode(errors='ignore').rsplit(tag,1)[1].split()[0]
            final[file.name]=report
            print(file.name,report,flush=True)
    save_json(out/'report.json',final)
if __name__=='__main__':trial(sys.argv[1],'--selected' in sys.argv)
