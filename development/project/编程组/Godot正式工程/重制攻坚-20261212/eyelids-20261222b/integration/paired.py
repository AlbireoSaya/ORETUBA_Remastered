"""Read existing RGBA evidence for the 17 registered original closed-eye pairings."""
import argparse
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import assemble as a
import checkpoints as c
import inventory as inv
import packcheck


def samples(path,eye):
    w,h=eye['box'][2:]
    with Image.open(path) as image:
        assert image.mode=='RGBA' and image.size==(4*w,3*h)
        raw=image.tobytes()
    cells=[]
    for idx,digest in enumerate(eye['sha']):
        x0=(idx%4)*w
        y0=(idx//4)*h
        start=(y0*4*w+x0)*4
        cell=b''.join(raw[i:i+4*w] for i in range(start,start+16*w*h,16*w))
        assert len(cell)==4*w*h and b.sha(cell)==digest
        cells.append(cell)
    assert len(cells)==12
    return cells


def changed(before,after,width):
    offsets=[i for i,(x,y)in enumerate(zip(before,after,strict=True)) if x!=y]
    assert not any(i%4==3 for i in offsets)
    points={(i//4%width,i//4//width) for i in offsets}
    if not points:
        return dict(pixels=0)
    x,y=zip(*points)
    return dict(pixels=len(points),bounds_inclusive=[min(x),min(y),max(x),max(y)],
                max_channel=max(abs(before[i]-after[i])for i in offsets))


def run(version,emit=False):
    snap=b.load(c.QROOT/(version+'-包内核对.json'))
    assert snap['pack']==c.chain(version)[0][3] and snap['donor_sha']==packcheck.DONOR
    assert snap['donors_checked']==17
    status={}
    plots={}
    for kind,dest in [('gallery',status),('story',plots)]:
        table=c.count(kind,version,True)[0]
        for key,view in table.items():
            program=view.get('program',view['ref_program'])
            if program!='paired':
                continue
            slot=view['slot']
            assert view['ref_program']=='paired'
            if 'closed'in view.get('changed',[]):
                assert slot==967 and kind=='gallery' and view['changed_eyes']==[2]
            if 'job'in view:
                assert 'open'not in view['changed'] and 'return'not in view['changed']
            dest[key if kind=='story'else slot]=dict(slot=slot,baseline=view['ref_job'],current=view.get('job'),
                    changed=view.get('changed',[]),eyes=view.get('changed_eyes',[]))
    assert len(status)==17
    original={k for k,v in b.cards.items() if 'paired'in v}
    assert {inv.G[s]['card'] for s in status}==original
    assert list(s for s,d in status.items() if 'closed'in d['changed'])==[967]
    key=inv.G[967]['picture_id']
    k=c.equiv('gallery',key)
    base=c.select(c.base_shots('gallery',{k})[0][k],key)
    after=c.select(c.candidate_shots('gallery',version)[0][k],key)
    row,=[v for v in inv.tsv(c.QA/'baseline.tsv') if v['slot']=='967' and v['kind']=='gallery']
    assert base[1:4]==(row['job'],row['key'],row['tag']) and base[3]==after[3]
    raw=[Path(row['folder'])/(base[3]+'-eye02.png'),c.QA/after[1]/'lids'/(after[3]+'-eye02.png')]
    first,last=(samples(path,frame[4]['eyes'][1])for path,frame in zip(raw,(base,after),strict=True))
    box=base[4]['eyes'][1]['box']
    assert box==after[4]['eyes'][1]['box']
    phases={c.STEPS[i]:changed(x,y,box[2])for i,(x,y)in enumerate(zip(first,last,strict=True))}
    assert [s for s,k in phases.items() if k['pixels']]==status[967]['changed']
    record=dict(version=version,pack=snap['pack'],donors_sha=snap['donor_sha'],gallery=status,story=plots,
                slot967_eye2=dict(raw=[c.digest(f)for f in raw],box=box,phases=phases))
    b.save(c.QROOT/(version+'-原画闭眼差分.json'),b.pack(record),emit)
    print('Paired',len(status),'gallery,',len(plots),'plot calls, 967 eye 2',phases['closed'],b.sha(b.pack(record)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',type=a.release)
    parser.add_argument('--emit',action='store_true')
    run(**vars(parser.parse_args()))
