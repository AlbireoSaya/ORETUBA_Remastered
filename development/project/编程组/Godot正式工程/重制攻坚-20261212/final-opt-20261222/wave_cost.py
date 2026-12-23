"""Estimate room for reversible music compression at identical sample precision."""
from paths import *
from compression import zstd
from sound_test import transform
import subprocess, time

def survey(label):
    lower_priority()
    tables=json.loads((QA/'waves.json').read_bytes())
    rows=[]
    start=time.monotonic()
    for k,row in sorted(tables.items(),key=lambda item:-item[1][0]):
        if row[5]!=16 or row[0]<256*1024:continue
        source=SRC/k
        header=source.open('rb').read(44)
        ch=header[22]
        n=(row[0]-44)//(2*ch)
        # Three short windows from the body, not the often silent intro.
        frames=min(n//6,48000*3)
        pieces=[]
        with source.open('rb')as f:
            for p in [1,3,5]:
                f.seek(44+(n-frames)*p//6*2*ch)
                pieces.append(f.read(frames*ch*2))
        raw=b''.join(pieces)
        measurements={}
        for order in [0,1,2,3,4]:
            for mid in [0,1] if ch==2 else [0]:
                packet=transform(header+raw,mid,order,'b')
                measurements[str(order)+str(mid)]=len(zstd.compress(packet,level=7))
        if len(rows)<18:
            cmd=[shutil.which('ffmpeg'),'-hide_banner','-nostdin','-loglevel','error','-f','s16le','-ar',str(row[4]),'-ac',str(ch),'-i','pipe:0','-compression_level','8','-threads','1','-map_metadata','-1','-f','flac','pipe:1']
            flac=subprocess.run(cmd,input=raw,capture_output=True,check=True,creationflags=subprocess.CREATE_NO_WINDOW).stdout
            assert flac[:4]==b'fLaC'
            measurements['flac']=len(flac)
        rows.append([k,row[1],len(raw),measurements])
    saving=sum((1-min(n for name,n in samples.items()if name!='flac')/samples['20'])*weight for _,weight,_,samples in rows)
    flac=sum((1-samples['flac']/samples['20'])*weight for _,weight,_,samples in rows if 'flac'in samples)
    data={'total_surveyed':len(rows),'seconds':time.monotonic()-start,'adapting':int(saving),'flac18':int(flac),'files':rows}
    save_json(QA/(label+'.json'),data)
    print({k:v for k,v in data.items() if k!='files'})
if __name__=='__main__':survey(sys.argv[1])
