"""Track the two original crease strokes painted across NAR16's front locks.
Their dark-on-dark changes must be kept separate from the outer face, where
all original RGBs are unchanged. The reference screen masks stay identical
to those published for r24 and r26. Compare directly to all 30 real poses.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
from edge_audit import ranges,read,stills,phases
import numpy as np

def grid(label,i):
    site=b.T/'qa'/label/'lids'
    report=b.load(site/'result.json')
    assert report['ok'] and not report['errors']
    [(tag,sample)]=report['samples'].items()
    x,y,w,h=sample['eyes'][i]['box']
    path=site/f'{tag}-eye{i+1:02}.png'
    raw=read(path)
    assert raw.shape==(5*h,6*w,3)
    t=raw.reshape(5,h,6,w,3).transpose(0,2,1,3,4).reshape(30,h,w,3)
    assert np.array_equal(t[1:15],t[29:15:-1])
    return x,y,w,h,t,dict(pin=report['pin'],file=str(path),sheet=b.sha(path.read_bytes()),report=b.sha((site/'result.json').read_bytes()))

def test(version,emit):
    rows=[['实拍','眼','保护区','相位','闭合百分比','像素','较睁眼变色','较r26变色','原暗发变亮肌肤','原暗发变色后R最大值','最大通道差','原越界点RGB']]
    evidence={}
    for role in ('face','plotface'):
        label=role+version
        for i in (0,1):
            x,y,w,h,seq,info=grid(label,i)
            x0,y0,w0,h0,old,origin=grid(role+'26',i)
            assert (x,y,w,h)==(x0,y0,w0,h0)
            assert np.array_equal(seq[0],old[0])
            evidence[label+str(i+1)]=[info,origin]
            # Verify the crop against the 100% window and both return paths.
            site=b.T/'qa'/label/'lids/full'
            for stem,j in stills.items():
                path=site/f'NAR16-{stem}.png'
                frame=read(path)
                assert frame.shape==(1080,1920,3)
                assert np.array_equal(frame[y:y+h,x:x+w],seq[j])
                info[stem]=b.sha(path.read_bytes())
            Y,X=np.mgrid[y:y+h,x:x+w]
            for region,mask in ranges(i,X,Y).items():
                n=mask.sum()
                assert n>0
                q=seq[:,mask,:]
                diff=np.abs(q-q[0])
                changed=(diff>0).any(-1)
                against=(q!=old[:,mask,:]).any(-1)
                dark=q[0,:,0]<=127
                spill=(q[:,:,0]>172)&(q[:,:,1]>133)&dark
                for j,pos in enumerate(phases):
                    pixels=q[j,changed[j]&dark,0]
                    rows.append([label,i+1,region,j,pos,int(n),int(changed[j].sum()),int(against[j].sum()),
                        int(spill[j].sum()),int(pixels.max(initial=0)),int(diff[j].max()),b.join(q[j,0]) if n==1 else ''])
                print(label,region,int(changed.any(0).sum()),int(against.any(0).sum()),int(spill.sum()),int(diff.max()))
                if emit:
                    if '额侧' in region:
                        # Keep the original outer face, all warm antialiasing
                        # and every pixel beyond the two crossed strands.
                        assert not spill.any() and (q[:,dark,0]<=127).all()
                        assert not changed[:,X[mask]<518].any()
                        assert not ((q[:,:,0]>q[0,:,0]) & (q[:,:,0]>132)).any()
                    else:
                        assert not changed.any() and not against.any()
    if emit:
        dest=b.HERE/('r'+version)
        tab=b.tsv(rows)
        b.save(dest/'鸣17前发及外缘.tsv',tab,True)
        b.save(dest/'鸣17实拍比对.json',b.pack(dict(files=evidence,table=b.sha(tab))),True)

if __name__=='__main__':
    test(sys.argv[1].removeprefix('r'),'--emit' in sys.argv)

