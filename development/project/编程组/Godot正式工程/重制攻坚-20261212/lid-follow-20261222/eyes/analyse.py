"""Read-only measurements on the actual 12-position sheets.

This is an alarm for review, not a substitute for checking actual light,
compositing order or persistent hair. Corresponding skin on either side
of a dark narrow line must be visible at both the open and the closed
positions to count as evidence of a stationary remnant.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from traces import *
import argparse,re
def is_card(key):
    return key in active and key in keys
def available(patterns,all_slots=False):
    rows={}
    folders=[T/'qa'/dir/'lids' for dir in patterns]
    for folder in folders:
        if not (folder/'result.json').is_file():continue
        for tag,m in receipt(folder).items():
            k=m.get('name','')
            if not is_card(k):continue
            if not all_slots and active[k] not in base['owners']['g2']:continue
            for i in range(1,len(m['eyes'])+1):
                path=folder/f'{tag}-eye{i:02d}.png'
                assert path.is_file(),path
                rows[k,i,tag]=(folder,tag,i)
    return rows
def running(a):
    span=np.where(np.diff(np.r_[False,a,False]))[0]
    return max(span[1::2]-span[::2],default=0)
def detect(s,z,hires=116):
    x=grid(hires)*s.w+s.lo
    px=s.px
    w=s.weight
    y=np.interp(x,s.X,z[0,:,0])
    visible=np.interp(x,s.X,z[3,:,3])>.12
    if s.slot==1143:
        s.base+=np.array([1.3442,-7.9394])
    if s.slot==984:
        s.base+=np.array([.6793,18.52818])
    step=np.arange(-max(.6*w,3.*px),max(.73*w,3.7*px),px*.58)
    yy=step[:,None]+y[None,:]
    xx=x[None,:]
    reach=max(.25*w,2.35*px)
    def chroma(phase):
        mid=s.rgb(xx,yy,phase);a=s.rgb(xx,yy-reach,phase);b=s.rgb(xx,yy+reach,phase)
        delta=np.minimum(a-mid,b-mid)
        skin=unit((mid[:,:,0]-115)/45)*unit((np.minimum(a[:,:,0],b[:,:,0])-136)/42)
        skin*=unit((mid[:,:,0]-mid[:,:,2]+11)/17)
        grad=unit((78.-np.abs(a[:,:,1]-b[:,:,1]))/61.)
        return np.nan_to_num(np.maximum(0.,delta[:,:,1])*skin*grad)
    p0=chroma(0);p4=chroma(4);p9=chroma(9)
    stationary=np.minimum(np.minimum(p0,p4),p9).max(0)
    matching=np.minimum(p4,p9).max(0)
    all_bad=(stationary>14)
    possible=(matching>14)
    idx=np.where(possible)[0]
    if len(idx):
        l=np.argmax(matching);oldx,oldy=s.forward(x[l],y[l])
        pos=f'{oldx:.0f},{oldy:.0f}'
    else:pos='-'
    report={'slot':s.slot,'card':s.card_id,'i':s.i,'tag':s.tag,'shader':s.program,'run':s.folder.parent.name,
            'possible':int(np.count_nonzero(possible)),'likely':int(np.count_nonzero(all_bad)),
            'maxima':round(float(stationary.max()),2),'largest':int(running(possible)),'centre':pos,'pressure':round(float(z[3,:,3].max()),3)}
    if report['pressure']>0:
        median=unit(z[0,:,2]).mean();report['old_coverage']=round(float(median),3)
    else:report['old_coverage']=0.
    rgb=s.frames.astype(float)
    assert np.array_equal(rgb[2],rgb[11]) and np.array_equal(rgb[5],rgb[10]),(s.path,'reopening mismatch')
    report['early']=int(np.any(abs(rgb[1]-rgb[0])>12,axis=-1).sum())
    report['swept']=int(np.any(abs(rgb[9]-rgb[0])>12,axis=-1).sum())
    return report
def scan(paths,revision='r09',all_slots=False):
    g=read(G/revision/'guides.json')
    result=[]
    for (k,i,tag),r in available(paths,all_slots).items():
        s=Shot(*r)
        z=np.array(g[k]).reshape(-1,4,65,4)[i-1]
        result.append(detect(s,z))
    return sorted(result,key=lambda q:-(q['likely']+.65*q['possible']+q['largest']))
def summary(result,unique=True,limit=50):
    seen=set()
    for q in result:
        key=q['card'],q['i']
        if unique and key in seen:continue
        seen.add(key);print(q['slot'],q['i'],q['tag'],q['run'],q['likely'],q['possible'],q['largest'],q['centre'])
        if len(seen)>=limit:break
def dump(name,result):
    buf=OUT/name
    if buf.exists():raise FileExistsError(buf)
    with buf.open('x',encoding='utf-8-sig',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(result[0]),delimiter='\t');w.writeheader();w.writerows(result)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('revision');parser.add_argument('runs',nargs='+')
    parser.add_argument('--all',action='store_true');parser.add_argument('--dump')
    a=parser.parse_args()
    items=scan(a.runs,a.revision,a.all)
    if a.dump:dump(a.dump,items)
    print(len(items),'measurements',len(set((q['card'],q['i']) for q in items)),'eyes')
    summary(items)
