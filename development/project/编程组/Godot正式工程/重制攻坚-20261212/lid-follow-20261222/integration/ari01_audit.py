"""Use R58's actual ARI01 source, and keep the two remaining light
edge pixels in the report along with the original dark fork and hair."""
from pathlib import Path
import sys,csv
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
from corners import frame,colour
import numpy as np

def audit(emit):
 paths=b.T/'qa'
 old=[r for r in list(csv.reader((paths/'seams58.tsv').open(encoding='utf-8-sig'),delimiter='\t'))[1:] if int(r[2])==185]
 assert len(old)==6 and {r[9]for r in old}=={'gallery40','story40','cs40'}
 assert all(r[25]==b.load(b.HERE/'r58/delta.json')['signatures']['185'] and b.sha(Path(r[10]).read_bytes())==r[24] for r in old)
 rows=[['槽位','标题','旧实拍','本次实拍','样本','第一眼变动位置数','范围左','范围上','范围右','范围下','第一眼睁相最大差','第二眼全部最大差','位置','窗口x','窗口y','原闭相RGB','本版闭相RGB','本版 G 0','8','17','32','50','68','80','89','95','100','回68','回17']]
 for route in ('gallery','story','cs'):
  tag='ARI01' if route=='gallery' else 'ARI01_39491'
  mb,nb=route+'40',route+'59'
  a,box=frame(mb,tag,1)
  z,after=frame(nb,tag,1)
  other=abs(frame(mb,tag,2)[0]-frame(nb,tag,2)[0]).max()
  first=abs(a[0]-z[0]).max()
  assert box==after and first==other==0
  x,y,w,h=box
  delta=abs(a-z).max(axis=(0,3))
  dy,dx=np.nonzero(delta)
  rect=(dx.min()+x,dy.min()+y,dx.max()+x,dy.max()+y)
  assert rect[0]>=602 and rect[1]>=409 and rect[2]<=638 and rect[3]<=420
  for i,j,note in [(602,420,'发尖'),(608,416,'两笔相交'),(611,415,'深色旧线'),(616,413,'分叉上端'),(630,414,'分叉下端'),(625,411,'细点一'),(626,411,'细点二')]:
   u,v=i-x,j-y
   seq=z[:,v,u,1]
   if note=='发尖':assert np.array_equal(z[:,v,u,:],a[:,v,u,:])
   elif note=='深色旧线':assert a[9,v,u,1]<60 and seq[0]<seq[1]<seq[2] and min(seq[2:])>=148
   rows.append([185,b.titles[185],mb,nb,tag,len(dy),*rect,first,other,note,i,j,colour(a[9,v,u]),colour(z[9,v,u]),*seq])
 data=('\n'.join('\t'.join(map(str,row)) for row in rows)+'\n').encode('utf-8-sig')
 print(len(rows)-1,b.sha(data))
 if emit:b.save(b.HERE/'r59/其他2分叉复拍.tsv',data,True)
if __name__=='__main__':audit('--emit'in sys.argv)
