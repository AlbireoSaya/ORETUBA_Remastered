"""Read-only frame identity and natural-playback validation for the two approved take lengths."""
from measure import persist
from overlay import *
import numpy as np
def load_run(path,kind):
    info=read(path/'result.json')
    assert info['source_unchanged'] and not info['errors'] and info['terminal']['cleanup_ok']
    record=read(path/'probe.json')
    assert not record['errors']
    data=record['details']
    take=data['movie']['data'] if kind==39 else data['film']['trace']
    keys=(path/'frames.sha256').read_text('ascii').splitlines()
    assert len(take)==kind*60==len(keys)
    hashes=[]
    for n,line in enumerate(keys):
        h,number=line.split()
        assert len(h)==64 and int(number)==n==take[n][0]
        hashes.append(h)
    return take,hashes
def compare(reference,test,kind,prior=False):
    assert kind in [18,39]
    left=(T if prior else U)/reference
    right=U/test
    a,c=load_run(left,kind)
    b,d=load_run(right,kind)
    actual=read(right/'actual.json')
    assert '--main-pack'in actual['cmd'] and sha(NEXT)==read(right/'pack-read.json')['sha256']
    different=[n for n in range(len(a)) if c[n]!=d[n]]
    time_diff=[n for n in range(len(a)) if a[n]!=b[n]]
    source=read(left/'movie-check.json')
    assert (prior and sha(E/'全量试演.mp4')==source['sha256']) or (not prior and sha(left/'preview.mp4')==source['sha256'])
    if not prior:
        assert not time_diff,('Unexpected non-RGB change',time_diff[:12])
    return {'seconds':kind,'reference':reference,'release':test,'original_mp4':source['sha256'],'raw':sha(left/'frames.sha256'),
        'raw_final':sha(right/'frames.sha256'),'clock_differences':time_diff,'pixel_differences':different,'total':len(b),
        'same_pixels':len(b)-len(different),'pack':sha(NEXT)}
def current(short,full):
    assert (U/full/'preview.mp4').is_file()
    from clip import verify
    verify(U/short)
    a=read(U/short/'movie-check.json')
    b=read(U/full/'movie-check.json')
    fields=['metadata','source_correlations','sha256','frames','ids','raw_sha256','bytes','cuts']
    for label,info,size in [(short,a,18),(full,b,39)]:
        trace,hashes=load_run(U/label,size)
        assert info['sha256']==sha(U/label/'preview.mp4') and info['raw_sha256']==sha(U/label/'frames.sha256')
        assert info['frames']==size*60==len(hashes) and len(info['source_correlations'])==3
        assert all(z['fit']>.99 for z in info['source_correlations'])
    original,old=load_run(T/'film02',39)
    newer,new=load_run(U/full,39)
    clock_changes=[n for n in range(len(newer)) if original[n][:9]!=newer[n][:9]]
    pixel_changes=[n for n in range(len(newer))if old[n]!=new[n]]
    return {'speech':{k:a[k]for k in fields}, 'study':{k:b[k] for k in fields},
        'clock_changes_39s':clock_changes,'portrait_changes_39s':sum(n<1620 for n in pixel_changes),
        'cg_changes_39s':sum(n>=1620 for n in pixel_changes),'previous_raw':sha(T/'film02/frames.sha256')}
if __name__=='__main__':
    command=sys.argv[1]
    if command=='compare':
        reference,label,length=sys.argv[2:5]
        persist('frames-'+label,compare(reference,label,int(length)))
    elif command=='current':
        short,full=sys.argv[2:4]
        persist(short+'-'+full,current(short,full))
    else:raise ValueError(command)

