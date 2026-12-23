"""Retain selected full-resolution client frames and their evidence pointers via same-volume links."""
from evidence import *
def collect(frames,release,tag):
    mapping=[]
    for who,mid,peak in [('hiy07c',198,95),('ban01',247,414),('bok01',54,107)]:
        for phase in ['art','end','rest','peak']:
            mapping.append(('faces',who+'-panel-'+phase))
        for n in [mid,peak]:
            mapping.extend([('song',who+'-panel-%04d'%n),('song',who+'-panel-%04d-zero'%n)])
    mapping.extend([('loop','listen-'+state) for state in ('ended','playing','looping','muted')])
    mapping.extend([('classic',shot)for shot in ('lid-mis74a','lid-mis76','speech-0561','speech-1020')])
    mapping.extend([('arms',shot) for shot in ('arm-open','arm-full','arm-step8','arm-step9')])
    assert len(mapping)==len(set(mapping))==36
    folder=M/'实机画面'/tag
    assert folder.resolve()==folder and folder.is_relative_to(M)
    result={}
    info={}
    measured={}
    if PACKAGE_GROUP=='build04':
        from patch04 import approved
        from cohort import connect,origin
        from suite import SCREENS
        renew=approved()['retested']
        assert frames=={k:renew.get(label,label) for k,label in SCREENS.items()}
        pack=read(U/'build04/staged.json')
        assert pack['pack']==release and pack['tag']=='build04'
        mapping04=connect(pack)
        for channel,label in frames.items():
            measured[label]=origin(label,pack,mapping04)['pack']
            if label in renew.values():assert measured[label]==release
    for channel,label in frames.items():
        d=U/label
        assert read(d/'pack-read.json')['sha256']==measured.get(label,release) and '--main-pack' in read(d/'actual.json')['cmd']
        info[channel]=read(d/'probe.json')['records']
    for channel,key in mapping:
        d=U/frames[channel]
        record=info[channel][key]
        f=d/(key+'.png')
        assert f.resolve()==f and f.parent==d and sha(f)==record['png']
        result[f.name]={'batch':frames[channel],'record':key,'sha256':record['png'],'bytes':f.stat().st_size}
        if measured:
            result[f.name].update(captured_pack=measured[frames[channel]],target_pack=release)
    folder.mkdir(exist_ok=True,parents=True)
    for filename,entry in result.items():
        target=folder/filename
        src=U/entry['batch']/filename
        if not target.exists():os.link(src,target)
        assert target.resolve()==target and target.samefile(src) and sha(target)==entry['sha256']
    return {'root':folder.relative_to(S).as_posix(),'pack':release,'images':result}

