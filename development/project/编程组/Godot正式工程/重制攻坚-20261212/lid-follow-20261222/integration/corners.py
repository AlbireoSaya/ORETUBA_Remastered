"""Check fixed points of actual eye grids. Do not reconstruct screenshots."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
from PIL import Image
import numpy as np

def frame(batch,tag,eye):
 path=b.T/'qa'/batch/'lids'
 meta=b.load(path/'result.json')['samples'][tag]
 r=meta['eyes'][eye-1]
 x,y,w,h=r['box']
 img=Image.open(path/f'{tag}-eye{eye:02}.png')
 assert img.size==(w*4,h*3)
 a=np.asarray(img)[:,:,:3].astype(int).reshape(3,h,4,w,3).transpose(0,2,1,3,4).reshape(12,h,w,3)
 assert np.array_equal(a[10],a[5]) and np.array_equal(a[11],a[2])
 assert meta['open']==meta['return']
 return a,(x,y,w,h)
def colour(px):
 return ''.join('%02x'%v for v in px)
def prove(emit):
 lines=[['标签','组','入口','原批次','复拍批次','眼','范围','观察量','旧值','复拍值','两版整格睁眼逐像素相同','68%与17%往返逐像素相同']]
 for route in ('gallery','story','cs'):
  def pair(pre,post,name,use,eye):
   tag=name if route=='gallery' else f'{name}_{use}'
   (a,box),(z,after)=[frame(route+n,tag,eye) for n in (pre,post)]
   assert box==after and np.array_equal(a[0],z[0]),(tag,route)
   return a,z,box[0],box[1],[tag,b.titles[slot],route,route+pre,route+post,eye]
  slot=672
  a,z,left,top,label=pair('43','47','NAR10B',38569,1)
  x,y=1175-left,340-top
  score=lambda v:.5*(v[9,y-3,x,1]+v[9,y+3,x,1])-v[9,y,x,1]
  assert score(a)>=40 and abs(score(z))<5 and np.all(z[3:10,y,x]==[255,246,221])
  lines.append(label+['1175,340','闭相该点与上下三像素 G 平均值之差',score(a),score(z),'是','是'])
  if route=='cs':continue
  slot=211
  a,z,left,top,label=pair('34','49','ASU13B',16331,1)
  x,y=1068-left,374-top
  assert a[9,y,x,1]<105 and np.all(z[:,y,x]==z[0,y,x])
  lines.append(label+['1068,374','眉下三角闭相 RGB',colour(a[9,y,x]),colour(z[9,y,x]),'是','是'])
  slot=772
  a,z,left,top,label=pair('34','49','AI_61C',67508,2)
  x,y=1335-left,316-top
  assert a[9,y,x,0]>a[9,y,x,2] and z[9,y,x,0]<z[9,y,x,2]
  lines.append(label+['1335,316','外眼角原红棕色与同位置闭眼侧发 RGB',colour(a[9,y,x]),colour(z[9,y,x]),'是','是'])
  for slot,name,use in [(912,'KOB68',69600),(914,'KOB68B',69635),(915,'KOB68C',69642)]:
   a,z,left,top,label=pair('34','52',name,use,1)
   # The contour is antialiased and slants by two screen pixels. Compare
   # the minimum green on each of its 19 scanlines, not the bright cheek.
   def cut(v):
    edge=v[:,299-top:318-top,1260-left:1266-left,1].min(axis=2)
    return abs(edge[10]-edge[0]).max()
   assert cut(a)>50 and cut(z)==0
   lines.append(label+['1260..1265,299..317','回开68%与原脸缘每行最暗点 G 差的最大值',int(cut(a)),int(cut(z)),'是','是'])
 output=('\n'.join('\t'.join(map(str,r)) for r in lines)+'\n').encode('utf-8-sig')
 b.save(b.HERE/'r52/局部复拍比对.tsv',output,emit)
 print('rows',len(lines)-1,b.sha(output))
if __name__=='__main__':
 prove('--emit' in sys.argv)
