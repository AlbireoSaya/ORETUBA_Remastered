"""Optional frame-exact chapter previews from a verified local RGB/PCM take."""
from cut import *
from take_evidence import load,regular
import argparse

def safe_label(s):
    s=re.sub('[^a-zA-Z0-9._-]+','-',str(s)).strip(' ._-')
    return s[:72] or 'segment'

def write_clip(master,path,start,end,total):
    # Seek video to an integral second before the cut. Trim in decoded frame
    # units. Decode audio separately from sample zero (Matroska rounds packet
    # timestamps to ms, so a time-only seek can shift the first PCM sample).
    assert 0<=start<end<=total
    second=max(0,start//60-1)
    shift=second*60
    n=end-start
    timeout=max(360,math.ceil(n/60)*10+math.ceil(total/60))
    assert path.resolve()==path and not path.exists() and path.suffix=='.mp4'
    target=path.with_suffix('.part.mp4')
    assert not target.exists()
    vf=video_trim(start-shift,end-shift)+',scale=iw:ih:in_range=full:out_range=limited:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p'
    af=f'atrim=start_sample={start*800}:end_sample={end*800},asetpts=N/SR/TB'
    tool('-ss',second,'-threads','2','-i',master,'-vn','-i',master,
         '-map','0:v:0','-map','1:a:0','-map_chapters','-1','-map_metadata','-1',
         '-vf',vf,'-c:v','libx264','-threads','3','-preset','veryfast','-crf','14',
         '-pix_fmt','yuv420p','-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709','-color_range','tv',
         '-fps_mode','passthrough','-af',af,'-c:a','aac','-b:a','256k','-movflags','+faststart',target,timeout=timeout)
    info=check_file(target,n,timeout,True)
    info['relative_frames']=[start,end]
    info['file']=path.name
    target.rename(path)
    return info

def emit(folder,info,output):
    assert (folder.resolve(strict=True)==folder and folder.is_relative_to(LAB/'并发录制')
        and output.is_relative_to(LAB) and not output.is_relative_to(GAME) and output.resolve()==output)
    master=regular(folder/'master.mkv',folder)
    assert info.get('closed') and digest(master)==info['capture_sha256']==info['media']['sha256']
    assert info['terminal']['all_ages'] and info['terminal']['code']==0
    n=info['media']['frames']
    assert info['terminal']['end']-info['terminal']['start']==n
    assert digest(folder/'timeline.jsonl')==info['timeline_sha256'] and digest(folder/'job.json')==info['job_sha256']
    report={'master':info['capture_sha256'],'frames':n,'fps':60,'segments':[]}
    output.mkdir(exist_ok=False,parents=True)
    with SLOTS,watch_stop(folder):
        for index,part in enumerate(info['segments']):
            if (folder.parent/'STOP').exists() or (folder/'STOP').exists():
                raise InterruptedError('Stopped before chapter encoding')
            assert shutil.disk_usage(output).free>2*2**30
            target=output/f'{index+1:03}-{safe_label(part["id"])}.mp4'
            row=write_clip(master,target,part['start_frame'],part['end_frame_exclusive'],n)
            report['segments'].append({'id':part['id'],'kind':part['kind'],**row})
            print('Chapter',target.name,row['frames'],flush=True)
    save_json(output/'chapters.json',report)
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    args=p.parse_args()
    folder=args.folder.absolute()
    assert folder.is_relative_to(LAB/'并发录制') and folder.resolve(strict=True)==folder
    emit(folder,load(regular(folder/'receipt.json',folder)),folder/'chapters')
if __name__=='__main__':main()
