"""Fixed-point regression checks against both rendered routes, not a visual score."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
from PIL import Image
tags={
 652:['NAR01','NAR01_29833',1,[(702,455),(706,447),(712,441),(713,418)]],
 653:['NAR01A','NAR01A_29837',1,[(702,455),(706,447),(712,441),(713,418)]],
 654:['NAR02','NAR02_31162',2,[(1176,484),(1178,484)]],
 658:['NAR04','NAR04_34761',2,[(847,290)]]}
def main():
 rows=[['槽','眼','入口','屏X','屏Y','原睁','36半','36全闭','40半','40全闭','36图','40图']]
 for slot,(gallery,story,i,points) in tags.items():
  for role,name in [('gallery',gallery),('story',story)]:
   get={}
   for rev in ['36','40']:
    base=b.T/'qa'/(role+rev)/'lids'
    sample=b.load(base/'result.json')['samples'][name]
    x0,y0,w,h=sample['eyes'][i-1]['box']
    path=base/f'{name}-eye{i:02}.png'
    raw=Image.open(path).convert('RGB')
    for x,y in points:
     get[rev,x,y]=[[raw.getpixel((x-x0+w*(k%4),y-y0+h*(k//4)))for k in [0,4,9]],b.sha(path.read_bytes())]
   for x,y in points:
    before,old=get['36',x,y];after,new=get['40',x,y]
    assert before[0]==after[0]
    if (x,y)==(713,418):
     assert len(set(before+after))==1
    else:
     assert all(after[k][1]-before[k][1]>=50 for k in [1,2])
    rows.append([slot,i,name,x,y,*['#%02x%02x%02x'%v for v in before+after[1:]],old,new])
 data=b.tsv(rows)
 print(len(rows)-1,b.sha(data))
 b.save(b.HERE/'r40/鸣旧线及两处孤点比对.tsv',data,'--emit' in sys.argv)
if __name__=='__main__':main()
