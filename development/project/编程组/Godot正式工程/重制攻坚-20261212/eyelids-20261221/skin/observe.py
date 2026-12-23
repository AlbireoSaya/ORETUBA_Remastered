from chart import *
from sheet import make
from PIL import ImageOps
def load(job):
 d=U.parent/'qa'/job/'lids'
 spec=json.loads((D.parent/'qa'/(job+'.json')).read_bytes())
 if 'story' in spec and job.startswith(('scene','plot')):
  for item in spec['story'].values():
   tag=item['tag']
   k=next((r['slot']for r in J if r['row']['id']==item['picture']),-1)
   for q in sorted(d.glob(tag+'-eye??.png')):
    im=Image.open(q).convert('RGB');w=im.width//4;h=im.height//3
    assert (w*4,h*3)==im.size
    frame=[im.crop((w*x,h*y,w*(x+1),h*(y+1)))for y in range(3)for x in range(4)]
    yield k,int(q.stem[-2:])-1,frame
  return
 for r in J:
  k=r['row']['id']
  if not r.get('detail')and r['slot']!=195:continue
  if r['slot']not in [195,196,197,464,537] and r not in old:continue
  tag=spec.get('tags',{}).get(k,r['row']['label'])
  for q in sorted(d.glob(tag+'-eye??.png')):
   im=Image.open(q).convert("RGB");w=im.width//4;h=im.height//3
   assert (w*4,h*3)==im.size
   frame=[im.crop((w*x,h*y,w*(x+1),h*(y+1)))for y in range(3)for x in range(4)]
   yield r['slot'],int(q.stem[-2:])-1,frame
if __name__=="__main__":
 job=sys.argv[1]
 rows=[(f"{s}.{i}",[frame[n]for n in [0,4,9]])for s,i,frame in load(job)]
 print(len(rows))
 make(rows,job)

