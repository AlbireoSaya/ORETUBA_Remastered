"""Compare the photographed early transition against the immutable r33 worklist."""
import sys,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
import numpy as np
from PIL import Image

def unpack(p,w,h):
 im=np.asarray(Image.open(p))[...,:3]
 nh,nw=im.shape[0]//h,im.shape[1]//w
 assert (nh,nw) in [(3,4),(5,6)]
 return im.reshape((nh,h,nw,w,3)).transpose(0,2,1,3,4).reshape((nh*nw,h,w,3))
def audit(emit):
 qa=b.T/'qa'
 index=qa/'seams33.tsv'
 rows=[['槽','标题','眼','渠道','配置','原样本','样本','实际变化的格序','8%变色像素','8%峰值','全闭峰值','闭开同相最大差','复开终点摘要不一致','新实拍摘要']]
 data={n:b.load(qa/(n+'34')/'lids/result.json')for n in ('gallery','story','dense','plot')}
 for r in list(csv.reader(index.open(encoding='utf-8-sig'),delimiter='\t'))[1:]:
  if r[7]!='paired':continue
  s,i,role,tag=int(r[2]),int(r[4]),r[6],r[5]
  batch=r[9][:-2] if s==627 else role
  old=Path(r[10]);new=qa/(batch+'34')/'lids'/old.name
  assert data[batch]['ok'] and b.sha(old.read_bytes())==r[24]
  sample=data[batch]['samples'][tag]
  part=sample['eyes'][i-1]
  assert part['box']==list(map(int,r[12:16]))
  x,y,w,h=part['box']
  ref=unpack(old,w,h); now=unpack(new,w,h)
  diff=np.abs(now.astype(np.int16)-ref)
  hit=np.flatnonzero(np.max(diff,axis=(1,2,3)))
  hi=diff.max(axis=(1,2,3))
  peak=lambda j,k:int(np.abs(now[j].astype(np.int16)-now[k]).max())
  count=int(np.any(diff[1],axis=-1).sum())
  reverse=max(peak(j,30-j) for j in range(1,15)) if s==627 else max(peak(5,10),peak(2,11))
  closed=15 if s==627 else 9
  if emit:assert hi[0]==hi[closed]==reverse==0 and (s==1073 or set(hit)<=({1,29} if s==627 else {1})) and sample['open']==sample['return']
  rows.append([s,r[3],i,role,r[8],r[9],batch+'34',','.join(str(j+1) for j in hit),count,int(hi[1]),int(hi[closed]),reverse,int(sample['open']!=sample['return']),b.sha(new.read_bytes())])
 assert len(rows)==91
 print('47+43 eyes, 24 paired cards. Delta profiles (phase positions and number of eyes):')
 from collections import Counter
 print(Counter(r[7] for r in rows[1:]))
 print('Reopen delta, closed delta, exact return mismatch',max(r[11] for r in rows[1:]),max(r[10] for r in rows[1:]),sum(r[12] for r in rows[1:]))
 print('spot',[(r[0:4],r[7:13])for r in rows[1:]if r[0] in [627,1073]])
 if emit:b.save(b.HERE/'r34/配对过渡逐眼.tsv',b.tsv(rows),True)
if __name__=='__main__':
 audit('--emit' in sys.argv)
