"""Read already captured, approved private-desktop snapshots, never launch Godot.

Use paired normal/shut pictures at t=.9 for an eye-only test. High/low
pictures use the two forced breath poles at t=.9. An earlier snapshot can
be compared to a revised chart, so the report binds both input hashes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import numpy as np
from PIL import Image
from anchors import ROOT,OUT
from build import flat,load_catalog,save
from support import PINNED
from lens_check import VARIANTS,TRACES,line_mask
import supplemental

CAPTURES=ROOT/'临时/Wingless-FullMotion-20261219/release'
REPORTS=CAPTURES.parent/'cg'


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle,'sha256').hexdigest()


def read(path):
    with Image.open(path) as im:
        assert im.size==(1440,1080),path.name
        return np.asarray(im.convert('RGB'),dtype=np.int16)


def region(card,eye):
    """Loose bound, allowing for the breathing mesh and antialiasing."""
    w,h=card['size']
    factor=min(1440/w,1080/h)
    table=np.asarray(eye['line'])
    lo,hi=eye['lo'],eye['hi']
    t=eye['angle']
    rot=np.array([[math.cos(t),math.sin(t)],[-math.sin(t),math.cos(t)]])
    local=np.array([[x,y] for x in (lo,hi) for y in (table.min(),table.max())])
    p=local@rot*eye['factor']/eye.get('metric',[1,1])+eye['origin']
    q=(p-card['rect'][:2])/card['rect'][2:]*[w,h]*factor+[(1440-w*factor)*.5,(1080-h*factor)*.5]
    a,b=np.floor(q.min(0)-23).astype(int)
    c,d=np.ceil(q.max(0)+23).astype(int)
    return np.s_[max(0,b):min(1080,d),max(0,a):min(1440,c)]


def check_frames(folder,variant,card,probe):
    report={'files':{}}
    def pair(first,second):
        paths=[folder/(variant+'-'+s+'.png') for s in (first,second)]
        if not all(p.is_file() for p in paths):
            return None
        poses=[]
        for path,state in zip(paths,[first,second]):
            rec=probe[path.stem]
            info=rec['extra']
            assert info['id']==info['requested']=='cg:'+variant and info['ready'] and not info['error']
            assert info['size']==card['size'] and info['rect']==card['rect']
            assert info['eyes']==sum(len(a['eyes']) for a in card['people'])
            assert info['people']==len(card['people']) and not info['original']
            channels=info['channels']
            assert len(channels)==len(card['people'])
            expected={'normal':0,'half':.5,'shut':1,'high':0,'low':0}[state]
            assert all(c['closure']==expected for c in channels),path.name
            poses.append([[c[k] for k in ('arm','neck','shoulder')] for c in channels])
            assert rec['png']==digest(path),path.name
            report['files'][path.name]=rec['png']
        if first=='normal':
            assert poses[0]==poses[1]
        else:
            assert all(z==1 for c in poses[0] for z in c) and all(z==-1 for c in poses[1] for z in c)
        a,b=map(read,paths)
        return abs(a-b).max(axis=2)
    for mode,final in [('closure','shut'),('half','half')]:
        blink=pair('normal',final)
        if blink is None:
            continue
        active=blink>2
        expected=np.zeros_like(active)
        counts=[]
        for ix,actor in enumerate(card['people']):
            for e in actor['eyes']:
                box=region(card,e)
                counts.append([ix,int(active[box].sum())])
                expected[box]=True
        report[mode]=dict(changed=int(active.sum()),outside=int((active & ~expected).sum()),per_box=counts)
    move=pair('high','low')
    if move is not None:
        contacts=[]
        for x,y in PINNED.get(variant,[]):
            patch=move[y-11:y+12,x-11:x+12]
            contacts.append([x,y,int(patch.max()),int((patch>2).sum())])
        report['breath']=dict(changed=int((move>2).sum()),contacts=contacts)
        if variant in VARIANTS:
            assert card['size']==[1600,1200]
            strips={}
            for label,(radius,points) in TRACES.items():
                mask=line_mask(1440,1080,np.asarray(points)*.9,round(radius*.9))
                strips[label]=[int(mask.sum()),int(move[mask].max()),int((move[mask]>2).sum())]
            report['breath']['strips']=strips
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run')
    parser.add_argument('variants',nargs='+')
    parser.add_argument('--phase01',action='store_true',help='Use the authorized isolated library snapshot.')
    parser.add_argument('--trial',type=str,help='SHA-256 of an isolated r5 eye-only patch.')
    args=parser.parse_args()
    assert args.run.isascii() and args.run.isalnum()
    folder=CAPTURES/args.run
    assert folder.resolve().is_relative_to(CAPTURES.resolve()) and (folder/'actual.json').is_file()
    current=OUT/'index.json'
    items=json.loads(current.read_text('utf8'))['items']
    rows,review=load_catalog()
    library=supplemental.signed_library(args.phase01)
    visual=supplemental.table(supplemental.VISUAL,'key')
    probe=json.loads((folder/'probe.json').read_text('utf8'))['records']
    output=dict(run=args.run,index=digest(current),actual=digest(folder/'actual.json'),
                probe=digest(folder/'probe.json'),items={})
    if args.trial:
        assert args.phase01
        frozen=[p for p in (REPORTS/'r5').glob('trial*.json') if args.trial==digest(p)]
        assert len(frozen)==1
        target=frozen[0]
        patch=json.loads(target.read_text('utf8'))
        for key,card in patch.items():
            assert items[key]['sha256']==card['sha256'] and items[key]['size']==card['size']
        items.update(patch)
        output['trial']=digest(target)
    for variant in args.variants:
        ident='cg:'+variant
        assert ident in items and rows[ident]['eligible'] and review[ident]['decision']=='ordinary'
        assert review[ident]['evidence'] and supplemental.approved(rows[ident],visual,library)
        card=items[ident]
        assert card['sha256']==rows[ident]['sha256']
        rec=check_frames(folder,variant,card,probe)
        assert rec['files'], variant
        output['items'][ident]=rec
        print(ident,{k:v for k,v in rec.items() if k!='files'})
    payload=flat(output)+'\n'
    tag=hashlib.sha256(payload.encode('utf-8')).hexdigest()[:12]
    save(REPORTS/(args.run+'-'+tag+'-measurements.json'),payload)


if __name__=='__main__':
    assert __debug__
    main()

