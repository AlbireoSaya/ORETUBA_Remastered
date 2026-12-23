"""Read original SE.AWB codec loop metadata through the existing CRI codec.
No audio decode/materialization or original game launch; no guessed `l` name.
"""
from pathlib import Path
import argparse,hashlib,json,os,sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[7]
U=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/统一运行底座/adapters/otv'
sys.path.insert(0,str(ROOT/'工具/pylibs'))
import cricodecs

def build(home):
    home=Path(home);usage=json.loads((home/'se-usage-r01.json').read_text('utf-8'))
    ids=sorted({int(r['parameters']['SE']) for r in usage['sites'] if r['type']=='SePlay'})
    archive=ROOT/'工程/我们没有翅膀PSV/解密/PCSG00299/media/SE.AWB'
    old=os.getcwd()
    try:
        # Match the mature AudioArchive: this native codec accepts the
        # relative ASCII path while Python owns the Unicode working path.
        os.chdir(archive.parent);bank=cricodecs.cpk.load(archive.name)
    finally:os.chdir(old)
    rows=[]
    for sid in ids:
        data=bank.file_bytes(sid)
        if data[:2]==b'\x80\x00':
            sound=cricodecs.adx.Adx.load_bytes(data)
            loops=[{'type':x.type,'start_sample':x.start_sample,'end_sample':x.end_sample} for x in sound.loops]
            count=sound.header.sample_count;rate=sound.header.sample_rate;channels=sound.header.channels;has_loops=sound.has_loops;codec='ADX'
            full=bool(has_loops and len(loops)==1 and loops[0]['type']==1 and loops[0]['start_sample']==0 and loops[0]['end_sample']==count-1)
        elif data[:4]==b'HCA\0':
            header=cricodecs.hca.Hca.load_bytes(data).header()
            count=header.sample_count() if callable(header.sample_count) else header.sample_count
            rate=header.fmt.sample_rate;channels=header.fmt.channel_count;has_loops=header.loop.enabled;codec='HCA';full=False
            loops=[] if not has_loops else [{'start_frame':header.loop.start_frame,'end_frame':header.loop.end_frame,'start_delay':header.loop.start_delay,'end_padding':header.loop.end_padding}]
        else:raise ValueError('Source SE codec outside proven ADX/HCA subset:'+str(sid))
        mode='full_stream' if full else 'one_shot' if not has_loops else 'unsupported_segment_loop'
        rows.append({'id':sid,'archive_index':sid,'codec':codec,'source_bytes':len(data),'source_sha256':hashlib.sha256(data).hexdigest(),
          'sample_rate':rate,'sample_count':count,'channels':channels,'has_loops':has_loops,'loops':loops,'target_mode':mode})
    table=['// Exact original ADX metadata, no filename/name inference.','var OTV_SE_LOOP_PROFILES = %[']
    for i,r in enumerate(rows):
        table.append(json.dumps(str(r['id']))+' => %['+'mode:'+json.dumps(r['target_mode'])+',samples:'+str(r['sample_count'])+',rate:'+str(r['sample_rate'])+']'+(',' if i+1<len(rows) else ''))
    table.append('];');(U/'data/otv_se_loop_profiles.tjs').write_text('\n'.join(table)+'\n','utf-8')
    out={'schema':'s2905-se-loop-metadata/1','source_archive':{'path':str(archive),'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest()},
      'decoder':{'pyd':str(ROOT/'工具/pylibs/cricodecs/__init__.cp314-win_amd64.pyd'),'sha256':hashlib.sha256((ROOT/'工具/pylibs/cricodecs/__init__.cp314-win_amd64.pyd').read_bytes()).hexdigest()},
      'used_SE_resources':len(rows),'full_stream_loops':sum(r['target_mode']=='full_stream' for r in rows),'one_shots':sum(r['target_mode']=='one_shot' for r in rows),'unsupported_segment_loops':sum(r['target_mode']=='unsupported_segment_loop' for r in rows),
      'entries':rows,'limits':['Original ADX header facts only, not CRI runtime loop observation','OGG transcoding/sample-edge/audio fidelity not newly certified','segmented loops are typed-blocked, never replaced with full-stream looping']}
    (home/'se-loop-metadata-r01.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n','utf-8')
    print(json.dumps({k:out[k] for k in ['used_SE_resources','full_stream_loops','one_shots','unsupported_segment_loops']}))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);build(ap.parse_args().out)
