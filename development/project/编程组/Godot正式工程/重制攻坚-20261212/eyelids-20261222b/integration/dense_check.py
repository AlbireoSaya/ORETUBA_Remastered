"""Compare extra fixed closing positions to control and to the common 13-position session."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import assemble as a
import checkpoints as c

STEPS=['open','p14','p17','p20','p23','p26','p29','p32','p35','half','closed','r17','return']
POSITION=[0,.14,.17,.20,.23,.26,.29,.32,.35,.50,1,.17,0]
COMMON=[s for s in STEPS if s in c.STEPS]


def collect(version,labels):
    if version=='blink05':
        pack,receipt=b.PIN,None
    else:
        _,_,receipt,pack=c.chain(version)[0]
    records={}
    jobs={}
    for label in labels:
        path=c.QA/label
        run=b.load(path/'run.json')
        assert run['kind']=='gallery' and run['pack']==pack and run['delta']==receipt
        assert c.digest(c.QA/'spec'/(label+'.json'))==run['witness'] and c.digest(path/'probe.gd')==run['probe']
        controls=c.digest(path/'complete.json')
        shots=c.PREV.samples(path,controls,pack)
        jobs[label]=controls
        for tag,s in shots.items():
            key=s['id']
            assert key not in records and s['source']==b.gallery[key]['image']['sha256']
            assert s['phases_expected']==[list(x)for x in zip(STEPS,POSITION,strict=True)]
            assert s['open']==s['return'] and s['p17']==s['r17']
            for eye in s['eyes']:
                assert len(eye['sha'])==12 and eye['sha'][2]==eye['sha'][11]
            records[key]=(tag,s)
    return records,jobs


def check(version,labels,emit):
    subset,raw=collect(version,labels)
    ref,pins=collect('blink05',['dense00','dense00x'])
    main,_=c.candidate_shots('gallery',version)
    normal=c.historical('gallery')
    summary={}
    for key,(tag,current) in subset.items():
        oldtag,old=ref[key]
        assert oldtag==tag
        k=c.equiv('gallery',key)
        baseline=normal[k][0][4]
        standard=main[k][0][4]
        c.compatible(old,current)
        for clip,default in [(old,baseline),(current,standard)]:
            assert all(clip[name]==default[name] for name in COMMON)
            for x,y in zip(clip['eyes'],default['eyes'],strict=True):
                assert x['box']==y['box']
                assert all(x['sha'][STEPS.index(name)]==y['sha'][c.STEPS.index(name)] for name in COMMON if name!='return')
        assert old['open']==current['open']
        slot=c.PREV.RECORDS['gallery'][key]['slot']
        changed=[name for name in STEPS if old[name]!=current[name]]
        per_eye=[[STEPS[i] for i,(x,y) in enumerate(zip(u['sha'],v['sha'],strict=True)) if x!=y]
                 for u,v in zip(old['eyes'],current['eyes'],strict=True)]
        summary[slot]=dict(tag=tag,changed=changed,changed_per_eye=per_eye)
    result=dict(pack=c.chain(version)[0][3],base=b.PIN,receipts=pins|raw,phases=STEPS,positions=POSITION,
                same_as_regular=COMMON,compared=summary)
    b.save(c.QROOT/(version+'-加密定相.json'),b.pack(result),emit)
    print('Extra phases',version,len(summary),'common full-frame checks',len(COMMON)*2*len(summary),b.sha(b.pack(result)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',type=a.release)
    parser.add_argument('labels',nargs='+')
    parser.add_argument('--emit',action='store_true')
    check(**vars(parser.parse_args()))
