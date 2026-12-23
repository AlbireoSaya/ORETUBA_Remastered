"""Check the fork between two foreground locks and the warm halo at the
original upper lash. Model phase and final display are compared separately."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
from corners import frame,colour
import numpy as np

def inspect(emit):
 head=['槽位','名称','实拍程序','标签','前序实拍','本次实拍','采样点x','采样点y','变动左','变动上','变动右','变动下','变化位置数','首格与前序最大差','第二眼全格与前序最大差','旧闭眼RGB','新闭眼RGB','新闭眼上偏3px的G','新闭眼下偏3px的G']
 rows=[head+['G'+v for v in '0 8 17 32 50 68 80 89 95 100 回68 回17'.split()]]
 for route in ('gallery','story','cs'):
  for name,use,k in [('MIS51',6638,618),('ASU61',61135,779)]:
   if route=='cs' and k!=618:continue
   tag=name if route=='gallery' else f'{name}_{use}'
   prev,now=route+'57',route+'58'
   a,box=frame(prev,tag,1)
   z,after=frame(now,tag,1)
   other=abs(frame(prev,tag,2)[0]-frame(now,tag,2)[0]).max()
   first=abs(a[0]-z[0]).max()
   assert box==after and first==other==0
   x,y,w,h=box
   delta=abs(a-z).max(axis=(0,3))
   dy,dx=np.nonzero(delta)
   rect=(dx.min()+x,dy.min()+y,dx.max()+x,dy.max()+y)
   if k==618:
    assert rect==(649,300,669,306)
    i,j=(656,303) if route=='gallery' else (664,302)
   else:
    assert min(dx)+x>=696 and max(dx)+x<=721 and min(dy)+y>=407 and max(dy)+y<=424
    i,j=709,420
   u,v=i-x,j-y
   seq=z[:,v,u,1]
   assert (seq[2:]==seq[9]).all() and abs(seq[9]-np.mean(z[9,[v-3,v+3],u,1]))<8
   if k==618:
    assert seq[0]<seq[1]<seq[2] and (a[:,v,u,:]==a[0,v,u,:]).all()
   else:
    assert a[9,v,u,1]+50<seq[9]
   fx=b.load(b.T/'qa'/now/'lids/result.json')['samples'][tag]['shader']
   rows.append([k,b.titles[k],fx,tag,prev,now,i,j,*rect,len(dy),first,other,colour(a[9,v,u]),colour(z[9,v,u]),z[9,v-3,u,1],z[9,v+3,u,1],*seq])
 data=('\n'.join('\t'.join(map(str,row)) for row in rows)+'\n').encode('utf-8-sig')
 print('Comparisons',len(rows)-1,b.sha(data))
 if emit:b.save(b.HERE/'r58/原副线与睫尾复拍.tsv',data,True)
if __name__=='__main__':inspect('--emit' in sys.argv)
