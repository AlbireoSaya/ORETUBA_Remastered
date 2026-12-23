"""Audit NAR16 from the captured on-screen pixels, with no emulated rendering.
Coordinates are screen-space hand observations on the two 1920x1080 originals.
Run with python -B -I -X utf8 edge_audit.py r24 --emit.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
import numpy as np
from PIL import Image
phases=[0,8,17,25,30,35,40,45,50,55,60,65,70,75,85,100]
phases+=phases[-2:0:-1]
stills={'open':0,'p08':1,'p17':2,'p25':3,'p35':5,'half':8,'p70':12,'closed':15,'r50':22,'return':0}
def read(path):
    with Image.open(path) as image:
        return np.asarray(image)[...,:3].astype(np.int16)
def ranges(i,x,y):
    def side(knots):
        r,e=zip(*knots)
        return (y>=r[0])&(y<=r[-1])&(x<=np.interp(y,r,e))
    if i==0:
        return {'额侧第一束':side([(358,506),(367,514),(374,523),(379,527),(381,528),(384,527),(387,525),(389,524)]),
                '额侧第二束':side([(390,514),(393,519),(396,523),(399,524),(405,524),(406,524)]),
                '穿过下眼角的鬓发':side([(407,512),(411,515),(415,519),(419,523),(422,525),(425,528),(429,531),(434,536),(439,542),(445,553),(449,561),(451,567),(453,576),(455,580)]),
                '原越界点':(x==521)&(y==422)}
    return {'另一侧鬓发':(y>=263)&(y<=352)&(x>=np.interp(y,[263,273,282,290,301,310,319,331,352],[736,738,741,742,744,746,748,751,753]))}
def run(number,emit):
    rows=[['合版','实拍','眼','范围','相位','闭合百分比','区域像素','变化像素','最大通道绝对差','最大增亮','原位RGB','实拍RGB']]
    meta={}
    for ver in ['19',number]:
        for mode in ['face','plotface']:
            name=mode+ver
            root=b.T/'qa'/name/'lids'
            a=b.load(root/'result.json')
            assert a['ok'] and not a['errors']
            assert len(a['samples'])==1
            key,q=next(iter(a['samples'].items()))
            assert key in ['NAR16','NAR16_43645'] and len(q['eyes'])==2
            assert q['geometry']==[239.71864318847656,0.,1440.562744140625,1080.,800.,600.]
            meta[name]=dict(id=key,pin=a['pin'],result=b.sha((root/'result.json').read_bytes()),images={})
            for i,eye in enumerate(q['eyes']):
                f=root/f'{key}-eye{i+1:02}.png'
                meta[name]['images'][f.name]=b.sha(f.read_bytes())
                x,y,w,h=eye['box']
                pixels=read(f)
                assert pixels.shape==(5*h,6*w,3)
                t=pixels.reshape(5,h,6,w,3).transpose(0,2,1,3,4).reshape(30,h,w,3)
                assert np.array_equal(t[1:15],t[29:15:-1])
                for stem,idx in stills.items():
                    full=root/'full'/f'NAR16-{stem}.png'
                    snap=read(full)
                    assert snap.shape==(1080,1920,3)
                    assert np.array_equal(snap[y:y+h,x:x+w],t[idx]),(name,stem)
                    meta[name]['images'][full.name]=b.sha(full.read_bytes())
                Y,X=np.mgrid[y:y+h,x:x+w]
                for region,keep in ranges(i,X,Y).items():
                    assert keep.any()
                    part=t[:,keep,:]
                    diff=part-part[0]
                    changed=(diff!=0).any(axis=2)
                    unique=int(changed.any(axis=0).sum())
                    maximum=int(np.abs(diff).max())
                    print(name,i+1,region,len(part[0]),unique,maximum)
                    for j,degree in enumerate(phases):
                        rgb=[b.join(part[k,0]) for k in [0,j]] if len(part[0])==1 else ['','']
                        rows.append(['r'+ver,name,i+1,region,j,degree,len(part[0]),int(changed[j].sum()),int(np.abs(diff[j]).max()),int(diff[j].max()),*rgb])
    table=b.tsv(rows)
    if emit:
        assert all(row[7]==0 for row in rows[1:] if row[0]=='r'+number)
        assert all(row[7]>0 for row in rows[1:] if row[0]=='r19' and row[4]==15 and row[3]=='原越界点')
        b.save(b.HERE/('r'+number)/'鸣17逐相位.tsv',table,True)
        b.save(b.HERE/('r'+number)/'鸣17证据.json',b.pack(dict(files=meta,table=b.sha(table))),True)
if __name__=='__main__':
    run(sys.argv[1].removeprefix('r'),'--emit' in sys.argv)
