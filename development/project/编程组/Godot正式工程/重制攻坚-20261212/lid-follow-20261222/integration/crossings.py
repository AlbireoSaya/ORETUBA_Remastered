"""Measure foreground intersections in the actually captured game frames.
Keep source batches explicit. A changed sample is not a visual pass."""
import re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
from corners import colour,frame
import numpy as np

cases=[
 (534,'HIY24B',28545,1,'45','52',503,385,'原眉跨发处'),
 (613,'KOB27',59341,2,'34','57',1137,448,'右侧发尖交接'),
 (618,'MIS51',6638,2,'47','57',995,214,'右侧发与原睫尾'),
 (652,'NAR01',29833,1,'45','57',771,449,'两束头发间隙'),
 (653,'NAR01A',29837,1,'45','57',771,449,'两束头发间隙'),
 (676,'NAR13',41973,1,'52','57',915,450,'左侧发梢'),
 (1094,'MIS79',85349,3,'43','55',1361,245,'右侧细长发束'),
 (1111,'ASU55',None,2,'45','55',1333,417,'左上残角')
]
def inspect(ver,emit):
 assert re.fullmatch('r[0-9]{2}',ver)
 signed=b.load(b.HERE/ver/'delta.json')['signatures']
 rows=[['槽位','标题','眼','采样位置','屏幕 x','屏幕 y','实拍来源','对照版本','采样点属性','样本','0%','8%','17%','32%','50%','68%','80%','89%','95%','100%','回68%','回17%','同值往返整格最大差','回零整格摘要相同']]
 for s,name,use,eye,old,new,x,y,label in cases:
  assert b.load(b.HERE/('r'+new)/'delta.json')['signatures'][str(s)]==signed[str(s)],s
  for route in ('gallery','story') if use else ('gallery',):
   tag=f'{name}_{use}' if route=='story' else name
   opened=None
   for when,t in [('改前',old),('改后',new)]:
    a,(bx,by,w,h)=frame(route+t,tag,eye)
    assert bx<=x<bx+w and by<=y<by+h
    if opened is None:opened=a[0]
    assert np.array_equal(opened,a[0]),(s,tag)
    seq=a[:,y-by,x-bx]
    if when=='改后':
     if s in (534,1094):assert np.array_equal(seq[9],seq[0])
     if s in (652,653):assert seq[2,1]>145 and seq[4,1]>145
     if s==1111:assert seq[9,1]>133
     if s==618:assert seq[2,2]>seq[2,0]
    diff=max(abs(a[10]-a[5]).max(),abs(a[11]-a[2]).max())
    rows.append([s,b.titles[s],eye,label,x,y,route+t,when,'RGB',tag]+[colour(p) for p in seq]+[int(diff),'是'])
 raw=('\n'.join('\t'.join(map(str,row))for row in rows)+'\n').encode('utf-8-sig')
 print('rows',len(rows)-1,b.sha(raw))
 if emit:b.save(b.HERE/ver/'发梢与眉角复拍.tsv',raw,True)
if __name__=='__main__':inspect(sys.argv[1],'--emit' in sys.argv)

